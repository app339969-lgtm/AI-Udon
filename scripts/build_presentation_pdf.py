"""Generate standalone 10-slide 16:9 presentation PDF from pre-aggregated dashboard JSON."""

from __future__ import annotations

import base64
import html
import json
import os
import socket
import struct
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "public" / "data"
OUTPUT_PDF = ROOT_DIR / "Skill59_Presentation_Slides.pdf"
EDGE_EXE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")

PALETTE = ["#2563eb", "#0ea5e9", "#6366f1", "#10b981", "#f59e0b", "#0891b2"]


def fmt_num(val: float | int) -> str:
    """Format integer or float with thousands separators."""
    if isinstance(val, int) or (isinstance(val, float) and val.is_integer()):
        return f"{int(val):,}"
    return f"{val:,.2f}"


def fmt_gb(num_bytes: int) -> str:
    """Format byte size as GB with 2 decimals."""
    return f"{num_bytes / 1_000_000_000:.2f} GB"


def esc(text: Any) -> str:
    """HTML-escape any value cleanly."""
    return html.escape(str(text), quote=True)


def load_data() -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """Load overview.json and referenced dataset JSON files."""
    overview = json.loads((DATA_DIR / "overview.json").read_text(encoding="utf-8"))
    details: dict[str, dict[str, Any]] = {}
    for code in ("P01", "P04", "P08", "P13", "P16", "P20"):
        details[code] = json.loads((DATA_DIR / "datasets" / f"{code}.json").read_text(encoding="utf-8"))
    return overview, details


def make_chart_option(chart_cfg: dict[str, Any], *, short_labels: bool = False) -> dict[str, Any]:
    """Convert dashboard chart config into a print-ready ECharts SVG option."""
    ctype = chart_cfg.get("type", "bar")
    categories = [str(c) for c in chart_cfg.get("categories", [])]
    series_in = chart_cfg.get("series", [])

    base_text = {"fontFamily": "'Sarabun', 'Noto Sans Thai', sans-serif", "color": "#1e293b", "fontSize": 11}
    grid = {"left": 56, "right": 24, "top": 40, "bottom": 34, "containLabel": True}

    if ctype == "horizontalBar":
        grid["left"] = 12
        grid["right"] = 48
        opt_series = [
            {
                "name": s.get("name", ""),
                "type": "bar",
                "data": s.get("data", []),
                "barMaxWidth": 22,
                "itemStyle": {"color": PALETTE[idx % len(PALETTE)], "borderRadius": [0, 4, 4, 0]},
                "label": {
                    "show": True,
                    "position": "right",
                    "fontSize": 10,
                    "color": "#0f172a",
                    "formatter": "{@score}" if False else None,
                },
            }
            for idx, s in enumerate(series_in)
        ]
        for s in opt_series:
            s["label"].pop("formatter", None)
        return {
            "animation": False,
            "color": PALETTE,
            "textStyle": base_text,
            "grid": grid,
            "xAxis": {"type": "value", "splitLine": {"lineStyle": {"color": "#e2e8f0"}}, "axisLabel": {"fontSize": 10}},
            "yAxis": {"type": "category", "data": categories, "axisLabel": {"fontSize": 10.5, "width": 200, "overflow": "truncate"}},
            "series": opt_series,
        }

    is_line = ctype == "line"
    opt_series = []
    for idx, s in enumerate(series_in):
        entry: dict[str, Any] = {
            "name": s.get("name", ""),
            "type": "line" if is_line else "bar",
            "data": s.get("data", []),
            "itemStyle": {"color": PALETTE[idx % len(PALETTE)]},
        }
        if is_line:
            entry["smooth"] = False
            entry["symbolSize"] = 6
            entry["lineStyle"] = {"width": 2.6}
            entry["areaStyle"] = {"opacity": 0.10}
            entry["label"] = {
                "show": idx == 0,
                "position": "top",
                "distance": 5,
                "fontSize": 9,
                "color": "#1e40af",
                "backgroundColor": "rgba(255,255,255,0.88)",
                "padding": [1, 3],
                "borderRadius": 2,
            }
            entry["labelLayout"] = {"hideOverlap": True}
        else:
            entry["barMaxWidth"] = 30
            entry["itemStyle"]["borderRadius"] = [4, 4, 0, 0]
            entry["label"] = {"show": True, "position": "top", "fontSize": 10, "color": "#0f172a"}
        opt_series.append(entry)

    rotate = 18 if (len(categories) >= 6 or short_labels) else 0
    return {
        "animation": False,
        "color": PALETTE,
        "textStyle": base_text,
        "legend": {"show": len(opt_series) > 1, "top": 4, "textStyle": {"fontSize": 10.5}},
        "grid": grid,
        "xAxis": {
            "type": "category",
            "data": categories,
            "axisLabel": {"fontSize": 10, "interval": 0, "rotate": rotate},
        },
        "yAxis": {"type": "value", "splitLine": {"lineStyle": {"color": "#e2e8f0"}}, "axisLabel": {"fontSize": 10}},
        "series": opt_series,
    }


def build_slides_html(overview: dict[str, Any], details: dict[str, dict[str, Any]]) -> str:
    """Assemble the complete 10-slide HTML document ready for Edge PDF printing."""
    t = overview["totals"]
    cutoff = overview.get("data_cutoff", "2026-12-23 13:10 ICT")
    pdf_updated = overview.get("pdf_updated", "20 ธันวาคม 2569")
    top6 = sorted(overview["datasets"], key=lambda d: d["rows"], reverse=True)[:6]
    top6_rev = list(reversed(top6))

    p01 = details["P01"]
    p04 = details["P04"]
    p08 = details["P08"]
    p13 = details["P13"]
    p16 = details["P16"]
    p20 = details["P20"]

    p15_rows = next((d["rows"] for d in overview["datasets"] if d["code"] == "P15"), 0)

    short_names = {
        "P04": "P04 · CFPB Complaints",
        "P19": "P19 · Wikimedia Pageviews",
        "P06": "P06 · FAOSTAT Crops",
        "P03": "P03 · USDA Branded Foods",
        "P15": "P15 · London Smart Meter",
        "P02": "P02 · UK Price Paid",
    }

    chart_specs: dict[str, dict[str, Any]] = {
        "chart_slide_3": make_chart_option(
            {
                "type": "bar",
                "categories": ["Trim", "NA→\"\"", "?→\"\"", "ถอด ' (P06)", "ISO Dates", "Float Fix"],
                "series": [
                    {
                        "name": "เซลล์ที่ปรับมาตรฐาน",
                        "data": [
                            t["cells_trimmed"],
                            t["na_normalized"],
                            t["qmarks_normalized"],
                            t["apostrophes_stripped"],
                            t["dates_converted"],
                            t["floats_formatted"],
                        ],
                    }
                ],
            },
            short_labels=True,
        ),
        "chart_slide_4": make_chart_option(
            {
                "type": "horizontalBar",
                "categories": [short_names.get(d["code"], f"{d['code']} · {d['name'][:18]}") for d in top6_rev],
                "series": [{"name": "จำนวนแถว", "data": [d["rows"] for d in top6_rev]}],
            }
        ),
        "chart_slide_5": make_chart_option(p04["charts"][0], short_labels=True),
        "chart_slide_6": make_chart_option(p08["charts"][1], short_labels=True),
        "chart_slide_7": make_chart_option(p13.get("stratified_chart") or p13["charts"][0]),
        "chart_slide_8": make_chart_option(p20.get("stratified_chart") or p20["charts"][0]),
    }

    def slide_shell(num: int, kicker: str, title: str, body_html: str) -> str:
        return f"""
        <section class="slide">
          <header class="slide-header">
            <div class="slide-kicker-row">
              <span class="kicker-pill">สไลด์ {num} / 10</span>
              <span class="kicker-sub">{esc(kicker)}</span>
            </div>
            <h1 class="slide-title">{esc(title)}</h1>
          </header>
          <main class="slide-body">
            {body_html}
          </main>
          <footer class="slide-footer">
            <span>รายการที่ 59 · ทักษะการวิเคราะห์ข้อมูล ระดับ ปวช. | ดัชนีชุดข้อมูล P01–P20 ({esc(pdf_updated)})</span>
            <span>ข้อมูล ณ {esc(cutoff)} · คงเรคอร์ดครบ 100% ({fmt_num(t['rows_out'])} แถว) | หน้า {num} / 10</span>
          </footer>
        </section>
        """

    slides = [
        # Slide 1
        slide_shell(
            1,
            "Title & Goal · ขอบเขตและเป้าหมายโครงการ",
            "ระบบวิเคราะห์และสำรวจคุณภาพชุดข้อมูล P01–P20 แบบไม่สูญหายแม้แต่แถวเดียว",
            f"""
            <div class="kpi-strip">
              <div class="kpi-box accent"><div class="kpi-num">{t['datasets']} ชุด</div><div class="kpi-lbl">ครอบคลุม P01–P20 (6 โดเมน)</div></div>
              <div class="kpi-box"><div class="kpi-num">{fmt_num(t['rows_out'])}</div><div class="kpi-lbl">แถวข้อมูลครบถ้วน 100% (Diff = 0)</div></div>
              <div class="kpi-box"><div class="kpi-num">{fmt_num(t['cols'])} คอลัมน์</div><div class="kpi-lbl">พร้อม Data Dictionary ทุกฟิลด์</div></div>
              <div class="kpi-box"><div class="kpi-num">{fmt_gb(t['output_bytes'])}</div><div class="kpi-lbl">ข้อมูลหลังคลีน (เฉลี่ยสมบูรณ์ {t['avg_completeness_pct']}%)</div></div>
            </div>
            <div class="two-col equal">
              <div class="card">
                <h3>ปัญหาและเป้าหมายหลัก (Problem & Goal)</h3>
                <ul>
                  <li>ชุดข้อมูลฝึกซ้อม 20 ชุดมีขนาดรวม <strong>{fmt_gb(t['input_bytes'])}</strong> และมีปัญหาเชิงโครงสร้างหลายรูปแบบ (ไม่มี Header, ชื่อคอลัมน์ซ้ำ, รหัสปนเครื่องหมาย <code>'</code>, วันที่ Excel Serial)</li>
                  <li><strong>เป้าหมายข้อที่ 1:</strong> คลีนข้อมูลทั้ง 20 ชุดแบบ Streaming ให้มีมาตรฐานเดียวกันโดย <strong>ห้ามทำข้อมูลตกหล่นแม้แต่รายการเดียว</strong></li>
                  <li><strong>เป้าหมายข้อที่ 2:</strong> สร้างเว็บแดชบอร์ดออนไลน์ที่โหลดไว ตรวจสอบตัวเลขย้อนกลับได้ และแยกสไลด์นำเสนอเป็นเอกสารทางการฉบับนี้</li>
                </ul>
              </div>
              <div class="card soft">
                <h3>ขอบเขตข้อมูลและสถาปัตยกรรม (Scope & Architecture)</h3>
                <ul>
                  <li><strong>อ้างอิงโจทย์:</strong> ดัชนีชุดข้อมูลฉบับปรับปรุง {esc(pdf_updated)} (รายการ 59 ระดับ ปวช.)</li>
                  <li><strong>Pipeline:</strong> <code>clean_datasets.py</code> + <code>build_dashboard_data.py</code> ประมวลผลครบ 100% ของแถว (ไม่สุ่มตัวอย่างเมื่อคำนวณสถิติ)</li>
                  <li><strong>เว็บแดชบอร์ด:</strong> Static Edge บน Vercel + แผนสำรองออฟไลน์ (<code>run_local.bat</code>)</li>
                  <li><strong>วันตัดยอดข้อมูล:</strong> {esc(cutoff)}</li>
                </ul>
              </div>
            </div>
            """,
        ),
        # Slide 2
        slide_shell(
            2,
            "Data Profiling & Quality Gate · การตรวจสุขภาพข้อมูลดิบ 4 มิติ",
            "การตรวจสุขภาพข้อมูลดิบพบความผิดปกติ 8 จุด และค่าเฉพาะที่ห้ามแปลงโดยพลการ",
            """
            <div class="two-col equal">
              <div class="card">
                <h3>ปัญหาโครงสร้างและรูปแบบในไฟล์ดิบ (Raw Issues)</h3>
                <table class="mini-table">
                  <thead><tr><th>ชุดข้อมูล</th><th>ปัญหาที่พบ</th><th>การแก้ไขอย่างปลอดภัย</th></tr></thead>
                  <tbody>
                    <tr><td><strong>P02</strong></td><td>ไฟล์ CSV ไม่มีแถว Header</td><td>แทรกชื่อคอลัมน์ 16 ฟิลด์ รักษาแถวแรก £320,000</td></tr>
                    <tr><td><strong>P05</strong></td><td>คอลัมน์ <code>TIME_PERIOD</code> ชื่อซ้ำ 2 จุด</td><td>เปลี่ยนเป็น <code>TIME_PERIOD_YEAR</code></td></tr>
                    <tr><td><strong>P01</strong></td><td>วันที่แบบ Excel Serial + Float Noise</td><td>แปลง ISO-8601 และปัดเศษทศนิยม UnitPrice</td></tr>
                    <tr><td><strong>P06</strong></td><td>มีเครื่องหมาย <code>'</code> นำหน้ารหัส M49/CPC</td><td>ถอด <code>'</code> ออกโดยคงเลข 0 นำหน้าครบ</td></tr>
                    <tr><td><strong>P13, P20</strong></td><td>แทนค่าว่างด้วย <code>NA</code> และ <code>?</code></td><td>ปรับเป็นค่าว่างมาตรฐาน <code>""</code> (ไม่เติม 0)</td></tr>
                  </tbody>
                </table>
              </div>
              <div class="card soft">
                <h3>หลักคุ้มกันข้อมูล: ค่าที่ห้ามแปลงเป็น Missing (Safeguards)</h3>
                <ul>
                  <li><strong>P11 Road Safety:</strong> ค่ารหัส <code>-1</code> คือรหัส “ไม่ระบุ/ไม่ได้บันทึก” ตามมาตรฐานกรมขนส่งอังกฤษ (STATS19) จึงคงไว้เป็นหมวดหมู่จริง</li>
                  <li><strong>P17 NYC Street Trees:</strong> ค่า <code>None</code> ในคอลัมน์ <code>guards</code> / <code>steward</code> หมายถึง “ไม่มีเครื่องป้องกัน” ไม่ใช่ค่าว่าง</li>
                  <li><strong>P19 Wikimedia Pageviews:</strong> ชื่อบทความ <code>NA</code>, <code>NaN</code>, <code>null</code> เป็นบทความจริง ห้ามปล่อยให้ตัวอ่าน CSV ตีความเป็น NaN</li>
                  <li><strong>P20 Census-Income:</strong> ใช้โครงสร้าง 42 คอลัมน์ตรงตาม PDF ดัชนี (UCI Census-Income KDD) ต่างจาก README เก่า</li>
                </ul>
              </div>
            </div>
            """,
        ),
        # Slide 3
        slide_shell(
            3,
            "Method & Lossless Cleaning Pipeline · กระบวนการคลีนและพิสูจน์ผล",
            "คลีนข้อมูลแบบ Streaming สำเร็จ 20/20 ไฟล์ คงจำนวนแถว 38,771,228 แถวเท่าเดิม 100%",
            f"""
            <div class="two-col chart-split">
              <div class="card">
                <h3>สรุปการปรับมาตรฐานเชิงปริมาณ (Before → After)</h3>
                <ul class="compact-list">
                  <li><strong>ถอด <code>'</code> หน้าโค้ด (P06):</strong> <strong>{fmt_num(t['apostrophes_stripped'])}</strong> เซลล์</li>
                  <li><strong>แปลง <code>?</code> และ <code>NA</code> → <code>""</code>:</strong> <strong>{fmt_num(t['qmarks_normalized'] + t['na_normalized'])}</strong> เซลล์</li>
                  <li><strong>แปลงวันที่ ISO-8601 (P01):</strong> <strong>{fmt_num(t['dates_converted'])}</strong> แถว</li>
                  <li><strong>ตัดช่องว่างหัว-ท้าย (Trim):</strong> <strong>{fmt_num(t['cells_trimmed'])}</strong> เซลล์</li>
                  <li><strong>แก้ Float Noise (P01):</strong> <strong>{fmt_num(t['floats_formatted'])}</strong> เซลล์</li>
                  <li><strong>ตรวจจำนวนแถว:</strong> นำเข้า {fmt_num(t['rows_in'])} = ส่งออก {fmt_num(t['rows_out'])} (<code>malformed_rows = 0</code>)</li>
                </ul>
                <div class="note-pill">ไม่เติมค่าว่างด้วย 0 และไม่ลบทิ้งแถวซ้ำหรือ Outliers อัตโนมัติ เพื่อคงความถูกต้องทางสถิติ</div>
              </div>
              <div class="card chart-card">
                <div class="chart-head">จำนวนเซลล์ที่ปรับมาตรฐานแยกตามประเภท (ชุดข้อมูล P01–P20)</div>
                <div id="chart_slide_3" class="chart-box"></div>
              </div>
            </div>
            """,
        ),
        # Slide 4
        slide_shell(
            4,
            "Portfolio Scale & Web Architecture · สถาปัตยกรรมรองรับข้อมูลขนาดใหญ่",
            "ย่อผลวิเคราะห์ข้อมูล 7.97 GB เป็น JSON ประสิทธิภาพสูง โหลดเว็บ < 1 วินาที",
            f"""
            <div class="two-col chart-split">
              <div class="card">
                <h3>ความท้าทายและแนวทางวิศวกรรมข้อมูล</h3>
                <ul>
                  <li><strong>3 ชุดใหญ่สุด:</strong> {top6[0]['code']} ({fmt_num(top6[0]['rows'])} แถว), {top6[1]['code']} ({fmt_num(top6[1]['rows'])} แถว), {top6[2]['code']} ({fmt_num(top6[2]['rows'])} แถว)</li>
                  <li>การโหลด CSV ขนาด 6.07 GB บนเบราว์เซอร์โดยตรงทำให้หน่วยความจำเต็มและหน้าเว็บค้าง</li>
                  <li><strong>ทางแก้:</strong> คำนวณสถิติ (Mean/Median/IQR/P95/Correlation) ครบ 100% ของแถวล่วงหน้าในไฟล์ JSON เฉพาะรายชุด แล้วใช้ Lazy-load บนเว็บ</li>
                </ul>
                <div class="note-pill">ผ่านเกณฑ์ 3.5.6: Initial Load ≤ 3 วิ และตัวกรองตอบสนอง ≤ 1 วิ พร้อมปุ่มวัดผลสด 3 รอบบนเว็บ</div>
              </div>
              <div class="card chart-card">
                <div class="chart-head">Top 6 ชุดข้อมูลที่มีจำนวนแถวสูงสุดใน P01–P20 (หน่วย: แถว)</div>
                <div id="chart_slide_4" class="chart-box"></div>
              </div>
            </div>
            """,
        ),
        # Slide 5
        slide_shell(
            5,
            "Findings 1 · โดเมนการเงิน (P04) และการค้าออนไลน์ (P01)",
            "ข้อร้องเรียน Credit Reporting (P04) โตแตะ 7.31 ล้าน/ปี ขณะที่ค้าปลีก P01 พีค พ.ย.",
            f"""
            <div class="two-col chart-split">
              <div class="card">
                <h3>P04 · CFPB Consumer Complaints ({fmt_num(p04['rows'])} เรื่อง)</h3>
                <ul class="compact-list">
                  <li>{esc(p04['insights'][0])}</li>
                  <li>{esc(p04['insights'][1])}</li>
                </ul>
                <h3 style="margin-top:0.14in;">P01 · UCI Online Retail ({fmt_num(p01['rows'])} รายการ)</h3>
                <ul class="compact-list">
                  <li>{esc(p01['insights'][0])}</li>
                  <li>{esc(p01['insights'][1])}</li>
                </ul>
                <div class="note-pill">ข้อจำกัด P01: มีรายการคืนสินค้า ~1.96% และไม่มี CustomerID 24.93% (ต้องแยกก่อนคำนวณ ARPU)</div>
              </div>
              <div class="card chart-card">
                <div class="chart-head">{esc(p04['charts'][0]['title'])}</div>
                <div id="chart_slide_5" class="chart-box"></div>
              </div>
            </div>
            """,
        ),
        # Slide 6
        slide_shell(
            6,
            "Findings 2 · โดเมนการคมนาคมและปฏิบัติการเมือง (P08)",
            "ดีเลย์ขาออกถ่ายทอดสู่ขาเข้าเกือบสมบูรณ์ (r = 0.963) โดยมี LateAircraft เป็นตัวเร่งหลัก",
            f"""
            <div class="two-col chart-split">
              <div class="card">
                <h3>P08 · BTS Airline On-Time Performance ({fmt_num(p08['rows'])} เที่ยวบิน)</h3>
                <ul>
                  <li>{esc(p08['insights'][0])}</li>
                  <li>{esc(p08['insights'][1])}</li>
                  <li><strong>ข้อแนะนำปฏิบัติการ:</strong> {esc(p08['recommendations'][0])}</li>
                </ul>
                <div class="note-pill">เสริม P07 & P09: NYC 311 พีคคำร้อง HEAT/HOT WATER ฤดูหนาว (ปิดงาน >99%) และ Taxi พีคช่วงเย็น-ค่ำ</div>
              </div>
              <div class="card chart-card">
                <div class="chart-head">{esc(p08['charts'][1]['title'])}</div>
                <div id="chart_slide_6" class="chart-box"></div>
              </div>
            </div>
            """,
        ),
        # Slide 7
        slide_shell(
            7,
            "Findings 3 · โดเมนสิ่งแวดล้อมและพลังงาน (P13 & P15)",
            "PM2.5 ปักกิ่งพุ่งวิกฤตช่วงฤดูหนาว (P95 = 242 µg/m³) และเขตเมืองสูงกว่าชานเมืองชัด",
            f"""
            <div class="two-col chart-split">
              <div class="card">
                <h3>P13 · Beijing Multi-Site Air Quality ({fmt_num(p13['rows'])} ชม. · 12 สถานี)</h3>
                <ul>
                  <li>{esc(p13['insights'][0])}</li>
                  <li>{esc(p13['insights'][1])}</li>
                  <li><strong>ข้อแนะนำ:</strong> {esc(p13['recommendations'][0])}</li>
                </ul>
                <div class="note-pill">P15 Smart Meter ({fmt_num(p15_rows)} แถว): โหลดไฟฟ้า 29 ครัวเรือนพีค ธ.ค.–ม.ค. ตามความต้องการทำความร้อน</div>
              </div>
              <div class="card chart-card">
                <div class="chart-head">{esc((p13.get('stratified_chart') or p13['charts'][0])['title'])}</div>
                <div id="chart_slide_7" class="chart-box"></div>
              </div>
            </div>
            """,
        ),
        # Slide 8
        slide_shell(
            8,
            "Findings 4 · การกระจายตัวเบ้ขวาและ Class Imbalance (P16 & P20)",
            "ข้อมูลประชากรและนิเวศวิทยาไม่สมดุลคลาสสูง — ต้องใช้ Median, IQR และ Weighting",
            f"""
            <div class="two-col chart-split">
              <div class="card">
                <h3>P20 · Census-Income (KDD) ({fmt_num(p20['rows'])} คน)</h3>
                <ul class="compact-list">
                  <li>{esc(p20['insights'][0])}</li>
                  <li>{esc(p20['insights'][1])}</li>
                </ul>
                <h3 style="margin-top:0.14in;">P16 · UCI Covertype ({fmt_num(p16['rows'])} แปลง)</h3>
                <ul class="compact-list">
                  <li>{esc(p16['insights'][0])}</li>
                  <li>{esc(p16['insights'][1])}</li>
                </ul>
                <div class="note-pill">แนวทางโมเดล: ใช้ <code>instance_weight</code> (P20) และ Class Weighting (P16) แทนความแม่นยำรวม</div>
              </div>
              <div class="card chart-card">
                <div class="chart-head">{esc((p20.get('stratified_chart') or p20['charts'][0])['title'])}</div>
                <div id="chart_slide_8" class="chart-box"></div>
              </div>
            </div>
            """,
        ),
        # Slide 9
        slide_shell(
            9,
            "System Usability & Verification · ความพร้อมใช้งานตามเกณฑ์ 3.5.4 – 3.5.6",
            "เว็บแดชบอร์ดออกแบบตามหลัก Overview → Detail พร้อมทดสอบประสิทธิภาพและแผนสำรอง",
            """
            <div class="three-col">
              <div class="card">
                <h3>1. ความสะดวกและความปลอดภัย</h3>
                <ul>
                  <li>Login Gateway (<code>judge / skill59</code>) แยกบทบาทกรรมการและนักวิเคราะห์</li>
                  <li>Breadcrumb นำทางกลับหน้าหลักได้ในคลิกเดียว พร้อม Dark/Light Mode</li>
                  <li>จัดการ Empty State พร้อมปุ่มรีเซ็ตตัวกรองทันทีเมื่อค้นหาไม่พบ</li>
                  <li>Drawer ทดสอบประสิทธิภาพ 3 รอบและดูตัวอย่างสถานะระบบสด</li>
                </ul>
              </div>
              <div class="card">
                <h3>2. ความโปร่งใสและส่งออก</h3>
                <ul>
                  <li><strong>20-Dataset Audit Table:</strong> แสดงแถว In/Out, % สมบูรณ์, Duplicates, Outliers และ FK Pass Rate</li>
                  <li><strong>Export พร้อมใช้:</strong> ดาวน์โหลด Sample CSV (50 แถว) และ Data Dictionary CSV ทุกชุด</li>
                  <li><strong>Print Report:</strong> สั่งพิมพ์รายงานหน้าเว็บเป็น PDF ได้ทุกหน้า</li>
                </ul>
              </div>
              <div class="card soft">
                <h3>3. การเผยแพร่และแผนสำรอง</h3>
                <ul>
                  <li><strong>Primary (Cloud):</strong> Auto-deploy บน Vercel จาก GitHub <code>main</code></li>
                  <li><strong>Offline Fail-safe:</strong> ไฟล์ <code>run_local.bat</code> / <code>run_local.ps1</code> เปิดพอร์ต 8080 ใช้งานออฟไลน์ 100%</li>
                  <li><strong>สไลด์แยกฉบับ PDF:</strong> แยกออกจากเว็บตามมาตรฐานนำเสนอ ลดความซับซ้อน UI หน้าเว็บ</li>
                </ul>
              </div>
            </div>
            """,
        ),
        # Slide 10
        slide_shell(
            10,
            "Actionable Recommendations & Q&A · แผนปฏิบัติการและข้อจำกัดที่ควรคำนึง",
            "แผนปฏิบัติการ 3 ระยะ พร้อมผู้รับผิดชอบ ตัวชี้วัด และความพร้อมตอบคำถามกรรมการ",
            f"""
            <div class="card" style="margin-bottom:0.16in;">
              <h3>ข้อเสนอแนะเชิงปฏิบัติการตามกรอบเวลาและเจ้าของงาน</h3>
              <table class="mini-table roadmap">
                <thead>
                  <tr><th>กรอบเวลา</th><th>เจ้าของงาน (Owner)</th><th>แนวทางดำเนินการ (Action)</th><th>ตัวชี้วัด / เกณฑ์เป้าหมาย</th></tr>
                </thead>
                <tbody>
                  <tr>
                    <td><strong>ระยะสั้น</strong><br>(1–2 สัปดาห์)</td>
                    <td>ทีมวิศวกรรมข้อมูล</td>
                    <td>นำ Pipeline แบบ Streaming + Data Dictionary จาก <code>P01–P20</code> เป็นมาตรฐาน Pre-processing องค์กร</td>
                    <td>อัตราสูญหาย = <strong>0 แถว</strong>, malformed_rows = 0</td>
                  </tr>
                  <tr>
                    <td><strong>ระยะกลาง</strong><br>(1–3 เดือน)</td>
                    <td>ฝ่ายปฏิบัติการ & บริการ</td>
                    <td>ตั้งระบบแจ้งเตือนเกณฑ์ P95 สำหรับ SLA ข้อร้องเรียน P04, ดีเลย์ hub P08 และค่าฝุ่นฤดูหนาว P13</td>
                    <td>ลดความล่าช้าสะสม <code>LateAircraftDelay</code> และ PM2.5 แจ้งเตือนล่วงหน้า 24 ชม.</td>
                  </tr>
                  <tr>
                    <td><strong>ระยะยาว</strong><br>(3–6 เดือน)</td>
                    <td>ทีม Data Science</td>
                    <td>พัฒนาโมเดลทำนายดีเลย์ (P08) และจำแนกกลุ่มรายได้/ชนิดป่า (P20, P16) ด้วย Weighted Class</td>
                    <td>ใช้ <code>instance_weight</code> / F1-Score แทน Accuracy ทั่วไป</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <div class="qa-bar">
              <strong>ความพร้อมตอบคำถาม (Q&A Ready):</strong>
              ตัวเลขทุกหน้าตรงกับ <code>data_cleaned/</code> ({fmt_num(t['rows_out'])} แถว) · ทดสอบ DOM และกราฟ 20/20 ชุดผ่านเบราว์เซอร์จริงแล้ว · พร้อมสาธิตสดบนหน้าแดชบอร์ด
            </div>
            """,
        ),
    ]

    charts_json = json.dumps(chart_specs, ensure_ascii=False)
    slides_html = "\n".join(slides)
    return f"""<!DOCTYPE html>
<html lang="th">
<head>
  <meta charset="UTF-8" />
  <title>เอกสารนำเสนอ รายการที่ 59 — ทักษะการวิเคราะห์ข้อมูล (ระดับ ปวช.)</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Thai:wght@400;500;600;700&family=Sarabun:wght@400;500;600;700&display=swap" rel="stylesheet" />
  <script src="https://cdn.jsdelivr.net/npm/echarts@5/dist/echarts.min.js"></script>
  <style>
    @page {{
      size: 13.333in 7.5in;
      margin: 0;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body {{
      font-family: 'Sarabun', 'Noto Sans Thai', 'Segoe UI', sans-serif;
      color: #0f172a;
      background: #e2e8f0;
      -webkit-print-color-adjust: exact;
      print-color-adjust: exact;
    }}
    .slide {{
      width: 13.333in;
      height: 7.5in;
      background: #ffffff;
      border-top: 8px solid #2563eb;
      padding: 0.34in 0.48in 0.26in;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      overflow: hidden;
      page-break-after: always;
      break-after: page;
    }}
    .slide:last-child {{ page-break-after: auto; break-after: auto; }}
    .slide-header {{ border-bottom: 1.5px solid #dbe4f0; padding-bottom: 0.12in; margin-bottom: 0.16in; }}
    .slide-kicker-row {{ display: flex; align-items: center; gap: 0.12in; margin-bottom: 0.06in; }}
    .kicker-pill {{
      background: linear-gradient(135deg, #2563eb, #4f46e5); color: #ffffff; font-size: 10.5pt; font-weight: 700;
      padding: 2px 10px; border-radius: 6px;
    }}
    .kicker-sub {{ font-size: 11pt; font-weight: 600; color: #0284c7; }}
    .slide-title {{ font-size: 20.5pt; font-weight: 700; color: #0f172a; line-height: 1.24; }}
    .slide-body {{ flex: 1; display: flex; flex-direction: column; justify-content: center; overflow: hidden; }}
    .slide-footer {{
      border-top: 1px solid #e2e8f0; padding-top: 0.08in; margin-top: 0.12in;
      display: flex; justify-content: space-between; font-size: 9.5pt; color: #475569;
    }}
    .kpi-strip {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 0.16in; margin-bottom: 0.20in; }}
    .kpi-box {{
      background: #f8fafc; border: 1px solid #dbe4f0; border-left: 5px solid #2563eb;
      border-radius: 10px; padding: 0.14in 0.16in;
    }}
    .kpi-box.accent {{ background: #eff6ff; border-color: #bfdbfe; }}
    .kpi-num {{ font-size: 20pt; font-weight: 700; color: #1d4ed8; line-height: 1.15; }}
    .kpi-lbl {{ font-size: 10pt; color: #334155; margin-top: 4px; font-weight: 500; }}
    .two-col {{ display: grid; gap: 0.22in; height: 100%; align-items: stretch; }}
    .two-col.equal {{ grid-template-columns: 1fr 1fr; }}
    .two-col.chart-split {{ grid-template-columns: 0.95fr 1.15fr; }}
    .three-col {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.18in; height: 100%; }}
    .card {{
      background: #ffffff; border: 1px solid #dbe4f0; border-radius: 12px;
      padding: 0.18in 0.20in; display: flex; flex-direction: column;
    }}
    .card.soft {{ background: #f8fafc; border-color: #dbe4f0; }}
    .card h3 {{ font-size: 13.5pt; font-weight: 700; color: #1e3a8a; margin-bottom: 0.10in; border-left: 4px solid #2563eb; padding-left: 8px; }}
    .card ul {{ padding-left: 0.22in; font-size: 11.5pt; line-height: 1.48; color: #1e293b; }}
    .card ul li {{ margin-bottom: 0.08in; }}
    .card ul.compact-list {{ font-size: 11pt; line-height: 1.42; }}
    .card ul.compact-list li {{ margin-bottom: 0.06in; }}
    code {{
      font-family: Consolas, monospace; font-size: 10pt; background: #eff6ff;
      padding: 1px 5px; border-radius: 4px; color: #1d4ed8; border: 1px solid #dbeafe;
    }}
    .note-pill {{
      margin-top: auto; background: #eff6ff; border: 1px solid #bfdbfe; border-left: 4px solid #2563eb;
      border-radius: 8px; padding: 0.09in 0.12in; font-size: 10.5pt; color: #1e3a8a; font-weight: 500;
    }}
    .chart-card {{ padding: 0.14in 0.16in; background: #ffffff; }}
    .chart-head {{ font-size: 11.5pt; font-weight: 700; color: #0f172a; margin-bottom: 0.06in; text-align: center; }}
    .chart-box {{ width: 100%; flex: 1; min-height: 4.15in; }}
    .mini-table {{ width: 100%; border-collapse: collapse; font-size: 10.5pt; }}
    .mini-table th {{ background: #0f172a; color: #ffffff; text-align: left; padding: 7px 9px; font-weight: 600; }}
    .mini-table td {{ padding: 7px 9px; border-bottom: 1px solid #e2e8f0; vertical-align: top; line-height: 1.38; }}
    .mini-table tr:nth-child(even) td {{ background: #f8fafc; }}
    .mini-table.roadmap td {{ padding: 10px 10px; font-size: 11pt; }}
    .qa-bar {{
      background: #eff6ff; border: 1px solid #bfdbfe; border-left: 5px solid #2563eb;
      border-radius: 10px; padding: 0.12in 0.16in; font-size: 11pt; color: #1e3a8a;
    }}
    @media print {{
      body {{ background: #ffffff; }}
      .slide {{ margin: 0; box-shadow: none; }}
    }}
  </style>
</head>
<body>
{slides_html}
<script>
  const CHART_SPECS = {charts_json};
  function fmtVal(v) {{
    const n = Number(v);
    if (!Number.isFinite(n)) return String(v);
    if (Math.abs(n) >= 1e6) return (n / 1e6).toFixed(2).replace(/\\.00$/, "") + "M";
    if (Math.abs(n) >= 1e4) return (n / 1e3).toFixed(1).replace(/\\.0$/, "") + "K";
    if (Number.isInteger(n)) return n.toLocaleString("en-US");
    return n.toFixed(1);
  }}
  window.__CHARTS_RENDERED__ = false;
  window.addEventListener("load", async () => {{
    try {{
      await document.fonts.ready;
    }} catch (_) {{}}
    let rendered = 0;
    for (const [id, option] of Object.entries(CHART_SPECS)) {{
      if (option.xAxis && option.xAxis.type === "value") {{
        option.xAxis.axisLabel = {{ ...(option.xAxis.axisLabel || {{}}), formatter: (v) => fmtVal(v) }};
      }}
      if (option.yAxis && option.yAxis.type === "value") {{
        option.yAxis.axisLabel = {{ ...(option.yAxis.axisLabel || {{}}), formatter: (v) => fmtVal(v) }};
      }}
      for (const s of (option.series || [])) {{
        if (s.label && s.label.show) {{
          s.label.formatter = (p) => fmtVal(p.value);
        }}
      }}
      const el = document.getElementById(id);
      if (el && typeof echarts !== "undefined") {{
        const inst = echarts.init(el, null, {{ renderer: "svg" }});
        inst.setOption(option);
        rendered += 1;
      }}
    }}
    window.__RENDERED_COUNT__ = rendered;
    window.__CHARTS_RENDERED__ = true;
  }});
</script>
</body>
</html>
"""


def _ws_handshake(ws_url: str) -> socket.socket:
    host_port, path = ws_url.replace("ws://", "").split("/", 1)
    host, port = host_port.split(":")
    sock = socket.create_connection((host, int(port)), timeout=20)
    key = base64.b64encode(os.urandom(16)).decode()
    req = (
        f"GET /{path} HTTP/1.1\r\n"
        f"Host: {host_port}\r\n"
        f"Upgrade: websocket\r\n"
        f"Connection: Upgrade\r\n"
        f"Sec-WebSocket-Key: {key}\r\n"
        f"Sec-WebSocket-Version: 13\r\n\r\n"
    )
    sock.sendall(req.encode())
    buf = b""
    while b"\r\n\r\n" not in buf:
        buf += sock.recv(4096)
    return sock


def _send_ws(sock: socket.socket, text: str) -> None:
    data = text.encode("utf-8")
    mask = os.urandom(4)
    hdr = bytearray([0x81])
    n = len(data)
    if n < 126:
        hdr.append(0x80 | n)
    elif n < 65536:
        hdr.append(0x80 | 126)
        hdr.extend(struct.pack("!H", n))
    else:
        hdr.append(0x80 | 127)
        hdr.extend(struct.pack("!Q", n))
    hdr.extend(mask)
    sock.sendall(bytes(hdr) + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))


def _recv_exact(sock: socket.socket, n: int) -> bytes:
    out = bytearray()
    while len(out) < n:
        chunk = sock.recv(n - len(out))
        if not chunk:
            raise RuntimeError("WebSocket closed")
        out.extend(chunk)
    return bytes(out)


def _recv_ws(sock: socket.socket) -> str:
    while True:
        b1, b2 = _recv_exact(sock, 2)
        opcode, length = b1 & 0x0F, b2 & 0x7F
        if length == 126:
            length = struct.unpack("!H", _recv_exact(sock, 2))[0]
        elif length == 127:
            length = struct.unpack("!Q", _recv_exact(sock, 8))[0]
        payload = _recv_exact(sock, length)
        if opcode == 0x8:
            raise RuntimeError("WebSocket closed frame")
        if opcode == 0x9:
            continue
        return payload.decode("utf-8")


def print_html_to_pdf(html_path: Path, pdf_path: Path) -> int:
    """Render HTML via headless Microsoft Edge CDP Page.printToPDF."""
    if not EDGE_EXE.exists():
        raise FileNotFoundError(f"Edge not found at {EDGE_EXE}")
    port = 9231
    profile_dir = tempfile.mkdtemp(prefix="edge_pdf_")
    file_url = html_path.resolve().as_uri()
    proc = subprocess.Popen(
        [
            str(EDGE_EXE),
            "--headless=new",
            "--disable-gpu",
            f"--remote-debugging-port={port}",
            f"--user-data-dir={profile_dir}",
            file_url,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        ws_url = None
        for _ in range(40):
            try:
                targets = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=1).read())
                for tgt in targets:
                    if tgt.get("type") == "page":
                        ws_url = tgt["webSocketDebuggerUrl"]
                        break
                if ws_url:
                    break
            except Exception:
                time.sleep(0.25)
        if not ws_url:
            raise RuntimeError("Timed out waiting for Edge CDP")

        sock = _ws_handshake(ws_url)
        msg_id = 0

        def cdp(method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
            nonlocal msg_id
            msg_id += 1
            cid = msg_id
            _send_ws(sock, json.dumps({"id": cid, "method": method, "params": params or {}}))
            while True:
                raw = json.loads(_recv_ws(sock))
                if raw.get("id") == cid:
                    if "error" in raw:
                        raise RuntimeError(f"CDP error in {method}: {raw['error']}")
                    return raw.get("result", {})

        cdp("Runtime.enable")
        rendered_count = 0
        for _ in range(40):
            res = cdp(
                "Runtime.evaluate",
                {
                    "expression": "({ready: !!window.__CHARTS_RENDERED__, count: window.__RENDERED_COUNT__ || 0})",
                    "returnByValue": True,
                },
            )
            val = res.get("result", {}).get("value", {})
            if val.get("ready"):
                rendered_count = int(val.get("count", 0))
                break
            time.sleep(0.25)

        if rendered_count != 6:
            raise RuntimeError(f"Expected 6 SVG charts rendered, got {rendered_count}")

        time.sleep(0.4)
        pdf_res = cdp(
            "Page.printToPDF",
            {
                "printBackground": True,
                "preferCSSPageSize": True,
                "marginTop": 0,
                "marginBottom": 0,
                "marginLeft": 0,
                "marginRight": 0,
            },
        )
        pdf_bytes = base64.b64decode(pdf_res["data"])
        pdf_path.write_bytes(pdf_bytes)
        sock.close()
        return rendered_count
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except Exception:
            proc.kill()


def main() -> None:
    overview, details = load_data()
    html_text = build_slides_html(overview, details)
    tmp_html = Path(tempfile.gettempdir()) / "skill59_presentation_slides.html"
    tmp_html.write_text(html_text, encoding="utf-8")
    charts_ok = print_html_to_pdf(tmp_html, OUTPUT_PDF)
    print(f"PDF_GENERATED: {OUTPUT_PDF} ({OUTPUT_PDF.stat().st_size:,} bytes, {charts_ok} SVG charts)")


if __name__ == "__main__":
    main()
