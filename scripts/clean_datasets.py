"""Lossless cleaning and verification pipeline for AI-Udon datasets (P01-P20).

Reads raw files from C:\\Ai udon\\data (P01.xlsx and P02.csv-P20.csv) and writes
standardized UTF-8 CSV files to C:\\Ai udon\\data_cleaned (P01.csv-P20.csv)
without dropping or fabricating any data rows, and without imputing missing
values to zero.
"""

from __future__ import annotations

import argparse
import csv
import datetime
import json
import os
import sys
import time
import zipfile
import xml.etree.ElementTree as ET
from concurrent.futures import ProcessPoolExecutor, as_completed

csv.field_size_limit(min(sys.maxsize, 2**31 - 1))

DEFAULT_INPUT_DIR = r"C:\Ai udon\data"
DEFAULT_OUTPUT_DIR = r"C:\Ai udon\data_cleaned"

NA_TOKENS = {"NA", "N/A", "NaN", "nan", "null", "NULL"}

P02_HEADERS = [
    "transaction_id",
    "price",
    "date_of_transfer",
    "postcode",
    "property_type",
    "old_new",
    "duration",
    "paon",
    "saon",
    "street",
    "locality",
    "town_city",
    "district",
    "county",
    "ppd_category_type",
    "record_status",
]

P06_CODE_COLS = {"Area Code (M49)", "Item Code (CPC)"}
EXCEL_EPOCH = datetime.datetime(1899, 12, 30)
IO_BUFFER_BYTES = 4 * 1024 * 1024


def excel_serial_to_iso(raw: str) -> str:
    """Convert an Excel 1900-system serial date float into YYYY-MM-DD HH:MM:SS."""
    seconds = round(float(raw) * 86400.0)
    dt = EXCEL_EPOCH + datetime.timedelta(seconds=seconds)
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def clean_float_artifact(raw: str) -> str:
    """Format IEEE-754 float noise (e.g. 2.5499999999999998 -> 2.55) cleanly."""
    val = round(float(raw), 6)
    if val == 0.0:
        return "0"
    formatted = f"{val:.6f}".rstrip("0").rstrip(".")
    return "0" if formatted == "-0" else formatted


def col_ref_to_idx(ref: str) -> int:
    """Convert an Excel cell reference such as 'H12' to a 0-based column index."""
    idx = 0
    for ch in ref:
        if "A" <= ch <= "Z":
            idx = idx * 26 + (ord(ch) - ord("A") + 1)
        else:
            break
    return idx - 1


def clean_cell(
    val: str,
    *,
    preserve_na_tokens: bool = False,
    strip_apostrophe: bool = False,
    convert_qmark: bool = False,
    stats: dict[str, int],
) -> str:
    """Normalize a single cell value while recording exact transformation counts."""
    trimmed = val.strip()
    if trimmed != val:
        stats["cells_trimmed"] += 1

    if strip_apostrophe and trimmed.startswith("'"):
        trimmed = trimmed[1:]
        stats["apostrophes_stripped"] += 1

    if not preserve_na_tokens and trimmed in NA_TOKENS:
        stats["na_tokens_normalized"] += 1
        return ""

    if convert_qmark and trimmed == "?":
        stats["qmarks_normalized"] += 1
        return ""

    return trimmed


def clean_xlsx_p01(in_path: str, out_path: str) -> dict:
    """Stream-clean P01.xlsx into UTF-8 P01.csv with ISO dates and clean floats."""
    t0 = time.time()
    stats = {
        "cells_trimmed": 0,
        "na_tokens_normalized": 0,
        "qmarks_normalized": 0,
        "apostrophes_stripped": 0,
        "dates_converted": 0,
        "floats_formatted": 0,
    }

    rows_in = 0
    headers: list[str] = []

    with zipfile.ZipFile(in_path, "r") as z:
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in z.namelist():
            with z.open("xl/sharedStrings.xml") as ss_fp:
                for _, elem in ET.iterparse(ss_fp, events=("end",)):
                    if elem.tag.endswith("}si") or elem.tag == "si":
                        parts = [
                            t.text or ""
                            for t in elem.iter()
                            if t.tag.endswith("}t") or t.tag == "t"
                        ]
                        shared_strings.append("".join(parts))
                        elem.clear()

        with (
            z.open("xl/worksheets/sheet1.xml") as sh_fp,
            open(out_path, "w", encoding="utf-8", newline="", buffering=IO_BUFFER_BYTES) as out_fp,
        ):
            writer = csv.writer(out_fp, lineterminator="\n")
            header_written = False
            date_col = -1
            price_col = -1

            for _, elem in ET.iterparse(sh_fp, events=("end",)):
                if not (elem.tag.endswith("}row") or elem.tag == "row"):
                    continue

                row_vals: dict[int, str] = {}
                max_idx = -1
                for c in elem:
                    if not (c.tag.endswith("}c") or c.tag == "c"):
                        continue
                    ref = c.attrib.get("r", "")
                    c_idx = col_ref_to_idx(ref) if ref else (max_idx + 1)
                    if c_idx > max_idx:
                        max_idx = c_idx
                    ctype = c.attrib.get("t", "")
                    val = ""
                    if ctype == "inlineStr":
                        parts = [
                            t.text or ""
                            for t in c.iter()
                            if t.tag.endswith("}t") or t.tag == "t"
                        ]
                        val = "".join(parts)
                    else:
                        v_elem = next(
                            (ch for ch in c if ch.tag.endswith("}v") or ch.tag == "v"),
                            None,
                        )
                        if v_elem is not None and v_elem.text is not None:
                            raw = v_elem.text
                            if ctype == "s":
                                val = shared_strings[int(raw)]
                            elif ctype == "b":
                                val = "TRUE" if raw == "1" else "FALSE"
                            else:
                                val = raw
                    row_vals[c_idx] = val

                if not header_written:
                    ncols = max_idx + 1
                    headers = [row_vals.get(i, f"col_{i+1}").strip() for i in range(ncols)]
                    date_col = headers.index("InvoiceDate")
                    price_col = headers.index("UnitPrice")
                    writer.writerow(headers)
                    header_written = True
                else:
                    rows_in += 1
                    out_row: list[str] = []
                    for i in range(len(headers)):
                        v = clean_cell(row_vals.get(i, ""), stats=stats)
                        if i == date_col and v:
                            v = excel_serial_to_iso(v)
                            stats["dates_converted"] += 1
                        elif i == price_col and v:
                            formatted = clean_float_artifact(v)
                            if formatted != v:
                                stats["floats_formatted"] += 1
                            v = formatted
                        out_row.append(v)
                    writer.writerow(out_row)

                elem.clear()

    return {
        "input_file": os.path.basename(in_path),
        "output_file": os.path.basename(out_path),
        "input_bytes": os.path.getsize(in_path),
        "output_bytes": os.path.getsize(out_path),
        "encoding_in": "xlsx-xml",
        "encoding_out": "utf-8",
        "rows_in": rows_in,
        "cols_in": len(headers),
        "headers": headers,
        "header_added": False,
        "header_renamed": False,
        "stats": stats,
        "clean_sec": round(time.time() - t0, 2),
    }


def normalize_headers(raw_headers: list[str], filename: str) -> tuple[list[str], bool]:
    """Clean header names and disambiguate known duplicate headers (P05.csv)."""
    cleaned = [h.strip() for h in raw_headers]
    renamed = False
    if filename == "P05.csv" and len(cleaned) >= 17 and cleaned[16] == "TIME_PERIOD":
        cleaned[16] = "TIME_PERIOD_LABEL"
        renamed = True
    return cleaned, renamed


def clean_csv_file(in_path: str, out_path: str) -> dict:
    """Stream-clean one CSV file into UTF-8 CSV without dropping any rows."""
    t0 = time.time()
    filename = os.path.basename(in_path)
    is_p02 = filename == "P02.csv"
    is_p06 = filename == "P06.csv"
    is_p19 = filename == "P19.csv"
    is_p20 = filename == "P20.csv"

    stats = {
        "cells_trimmed": 0,
        "na_tokens_normalized": 0,
        "qmarks_normalized": 0,
        "apostrophes_stripped": 0,
        "dates_converted": 0,
        "floats_formatted": 0,
    }

    rows_in = 0
    headers: list[str] = []
    header_renamed = False
    encoding_in = "utf-8-sig"

    with (
        open(in_path, "r", encoding=encoding_in, newline="", buffering=IO_BUFFER_BYTES) as in_fp,
        open(out_path, "w", encoding="utf-8", newline="", buffering=IO_BUFFER_BYTES) as out_fp,
    ):
        reader = csv.reader(in_fp)
        writer = csv.writer(out_fp, lineterminator="\n")

        first_row = next(reader, None)
        if first_row is None:
            raise ValueError(f"{filename} is unexpectedly empty")

        if is_p02:
            headers = list(P02_HEADERS)
            writer.writerow(headers)
            # First line of P02.csv is data row #1
            rows_in = 1
            writer.writerow([clean_cell(v, stats=stats) for v in first_row])
        else:
            headers, header_renamed = normalize_headers(first_row, filename)
            writer.writerow(headers)

        ncols = len(headers)
        apostrophe_cols = (
            {i for i, h in enumerate(headers) if h in P06_CODE_COLS} if is_p06 else set()
        )
        p19_title_col = headers.index("page_title") if is_p19 else -1

        for row in reader:
            rows_in += 1
            if len(row) < ncols:
                row = row + [""] * (ncols - len(row))
            out_row = [
                clean_cell(
                    row[i],
                    preserve_na_tokens=(is_p19 and i == p19_title_col),
                    strip_apostrophe=(i in apostrophe_cols),
                    convert_qmark=is_p20,
                    stats=stats,
                )
                for i in range(ncols)
            ]
            writer.writerow(out_row)

    return {
        "input_file": filename,
        "output_file": os.path.basename(out_path),
        "input_bytes": os.path.getsize(in_path),
        "output_bytes": os.path.getsize(out_path),
        "encoding_in": encoding_in,
        "encoding_out": "utf-8",
        "rows_in": rows_in,
        "cols_in": ncols,
        "headers": headers,
        "header_added": is_p02,
        "header_renamed": header_renamed,
        "stats": stats,
        "clean_sec": round(time.time() - t0, 2),
    }


def verify_cleaned_csv(audit: dict, out_path: str) -> dict:
    """Re-stream the cleaned CSV and verify zero lost rows, zero malformed rows, and invariants."""
    t0 = time.time()
    out_name = audit["output_file"]
    rows_out = 0
    malformed_rows = 0
    qmark_remaining = 0
    apostrophe_remaining = 0
    bad_iso_dates = 0

    with open(out_path, "r", encoding="utf-8", newline="", buffering=IO_BUFFER_BYTES) as fp:
        reader = csv.reader(fp)
        headers = next(reader, None)
        if headers is None:
            raise AssertionError(f"{out_name}: missing header row")

        ncols = len(headers)
        if ncols != audit["cols_in"]:
            raise AssertionError(f"{out_name}: col count {ncols} != {audit['cols_in']}")
        if any(h == "" for h in headers):
            raise AssertionError(f"{out_name}: empty header name detected")
        if len(set(headers)) != ncols:
            raise AssertionError(f"{out_name}: duplicate header names detected: {headers}")

        date_idx = headers.index("InvoiceDate") if out_name == "P01.csv" else -1
        p06_indices = (
            [headers.index(c) for c in P06_CODE_COLS] if out_name == "P06.csv" else []
        )
        check_qmark = out_name == "P20.csv"

        for row in reader:
            rows_out += 1
            if len(row) != ncols:
                malformed_rows += 1
            if date_idx >= 0 and len(row[date_idx]) != 19:
                bad_iso_dates += 1
            for idx in p06_indices:
                if row[idx].startswith("'"):
                    apostrophe_remaining += 1
            if check_qmark and "?" in row:
                qmark_remaining += 1

    if rows_out != audit["rows_in"]:
        raise AssertionError(f"{out_name}: row loss! in={audit['rows_in']} out={rows_out}")
    if malformed_rows != 0:
        raise AssertionError(f"{out_name}: malformed_rows={malformed_rows}")
    if bad_iso_dates != 0:
        raise AssertionError(f"{out_name}: bad_iso_dates={bad_iso_dates}")
    if apostrophe_remaining != 0:
        raise AssertionError(f"{out_name}: apostrophe_remaining={apostrophe_remaining}")
    if qmark_remaining != 0:
        raise AssertionError(f"{out_name}: qmark_remaining={qmark_remaining}")

    return {
        "rows_out": rows_out,
        "cols_out": ncols,
        "malformed_rows": malformed_rows,
        "verified": True,
        "verify_sec": round(time.time() - t0, 2),
    }


def process_one(filename: str, input_dir: str, output_dir: str) -> dict:
    """Clean and verify a single dataset file end-to-end."""
    in_path = os.path.join(input_dir, filename)
    out_name = "P01.csv" if filename.lower().endswith(".xlsx") else filename
    out_path = os.path.join(output_dir, out_name)

    if filename.lower().endswith(".xlsx"):
        audit = clean_xlsx_p01(in_path, out_path)
    else:
        audit = clean_csv_file(in_path, out_path)

    verify = verify_cleaned_csv(audit, out_path)
    audit.update(verify)
    return audit


def main() -> None:
    parser = argparse.ArgumentParser(description="Losslessly clean AI-Udon datasets P01-P20.")
    parser.add_argument("--input-dir", default=DEFAULT_INPUT_DIR)
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT_DIR)
    parser.add_argument(
        "--audit-json",
        default=os.path.join(DEFAULT_OUTPUT_DIR, "_cleaning_audit.json"),
    )
    args = parser.parse_args()

    os.makedirs(args.output_dir, exist_ok=True)
    files = sorted(os.listdir(args.input_dir))
    # Largest files first so multiprocess scheduling minimizes tail latency
    files_by_size = sorted(
        files,
        key=lambda f: os.path.getsize(os.path.join(args.input_dir, f)),
        reverse=True,
    )

    t_start = time.time()
    results: dict[str, dict] = {}
    max_workers = min(6, os.cpu_count() or 4)
    with ProcessPoolExecutor(max_workers=max_workers) as pool:
        fut_map = {
            pool.submit(process_one, f, args.input_dir, args.output_dir): f
            for f in files_by_size
        }
        for fut in as_completed(fut_map):
            res = fut.result()
            results[res["output_file"]] = res
            print(
                f"[PASS] {res['input_file']} -> {res['output_file']}: "
                f"{res['rows_in']:,} -> {res['rows_out']:,} rows "
                f"(clean={res['clean_sec']}s, verify={res['verify_sec']}s)",
                flush=True,
            )

    ordered = [results[k] for k in sorted(results.keys())]
    os.makedirs(os.path.dirname(os.path.abspath(args.audit_json)), exist_ok=True)
    with open(args.audit_json, "w", encoding="utf-8") as fp:
        json.dump(ordered, fp, ensure_ascii=False, indent=2)

    total_in = sum(r["rows_in"] for r in ordered)
    total_out = sum(r["rows_out"] for r in ordered)
    print(
        f"ALL CLEANED & VERIFIED in {time.time() - t_start:.2f}s | "
        f"rows_in={total_in:,} == rows_out={total_out:,} | audit={args.audit_json}",
        flush=True,
    )


if __name__ == "__main__":
    main()
