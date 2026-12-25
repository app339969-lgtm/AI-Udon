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
            "ภาพรวมและเป้าหมาย · Why & What",
            "สรุปโครงการ: คลีนข้อมูล 20 ชุดให้สมบูรณ์ 100% พร้อมเว็บแดชบอร์ดวิเคราะห์",
            f"""
            <div class="kpi-strip">
              <div class="kpi-box accent"><div class="kpi-num">{t['datasets']} ชุด</div><div class="kpi-lbl">ครบทุกชุด P01–P20 (6 หมวด)</div></div>
              <div class="kpi-box"><div class="kpi-num">{fmt_num(t['rows_out'])}</div><div class="kpi-lbl">จำนวนแถวครบ 100% (ไม่ตกหล่น)</div></div>
              <div class="kpi-box"><div class="kpi-num">{fmt_num(t['cols'])} ช่อง</div><div class="kpi-lbl">มีคำอธิบายครบทุกคอลัมน์</div></div>
              <div class="kpi-box"><div class="kpi-num">{fmt_gb(t['output_bytes'])}</div><div class="kpi-lbl">ข้อมูลหลังคลีน (สมบูรณ์ {t['avg_completeness_pct']}%)</div></div>
            </div>
            <div class="two-col equal">
              <div class="card">
                <h3>1. ปัญหาที่เจอ และเป้าหมายของงานนี้</h3>
                <ul>
                  <li><strong>ปัญหา:</strong> ข้อมูลดิบทั้ง 20 ชุดมีขนาดใหญ่เกือบ 8 GB ({fmt_gb(t['input_bytes'])}) และมีจุดผิดรูปหลายแบบ เช่น ไม่มีหัวตาราง วันที่ผิดรูป และรหัสติดเครื่องหมายเกิน</li>
                  <li><strong>เป้าหมายข้อ 1:</strong> ทำความสะอาดข้อมูลให้ได้มาตรฐานเดียวกัน โดย <strong>ห้ามทำข้อมูลหายแม้แต่แถวเดียว</strong></li>
                  <li><strong>เป้าหมายข้อ 2:</strong> สร้างเว็บแดชบอร์ดที่เปิดดูง่าย โหลดเร็ว และตรวจสอบตัวเลขย้อนกลับได้ทุกจุด</li>
                </ul>
                <div class="note-pill"><strong>จุดเล่าสำคัญ:</strong> เราไม่ได้แค่ทำเว็บสวย แต่คุมคุณภาพตั้งแต่ไฟล์ดิบครบทั้ง 38.77 ล้านแถว</div>
              </div>
              <div class="card soft">
                <h3>2. ขอบเขตข้อมูล และจุดเด่นของระบบ</h3>
                <ul>
                  <li><strong>อ้างอิงโจทย์จริง:</strong> ครบ P01–P20 ตามดัชนีฉบับปรับปรุง {esc(pdf_updated)}</li>
                  <li><strong>น่าเชื่อถือ 100%:</strong> คำนวณค่าสถิติและกราฟจาก <strong>ทุกแถวที่มีอยู่จริง</strong> ไม่ได้สุ่มตัวอย่างมาบางส่วน</li>
                  <li><strong>พร้อมใช้งาน 2 ทาง:</strong> เปิดออนไลน์บน Vercel (<code>ai-udon.vercel.app</code>) และเปิดออฟไลน์ได้ด้วย <code>run_local.bat</code></li>
                </ul>
                <div class="note-pill"><strong>วันตัดยอดข้อมูล:</strong> {esc(cutoff)} (อัปเดตตรงกับไฟล์ในเครื่อง)</div>
              </div>
            </div>
            """,
        ),
        # Slide 2
        slide_shell(
            2,
            "ตรวจสุขภาพข้อมูลดิบ · ปัญหาที่แก้ vs ค่าจริงที่ห้ามแก้ผิด",
            "พบจุดที่ต้องซ่อม 5 รูปแบบ และค่าเฉพาะ 4 จุดที่ “ห้ามลบหรือแปลงเป็นค่าว่าง”",
            """
            <div class="two-col equal">
              <div class="card">
                <h3>จุดที่พังในไฟล์ดิบ → วิธีซ่อมให้สะอาด</h3>
                <table class="mini-table">
                  <thead><tr><th>ชุด</th><th>ปัญหาที่เจอ</th><th>วิธีแก้ไข</th></tr></thead>
                  <tbody>
                    <tr><td><strong>P02</strong></td><td>ไม่มีแถวหัวตาราง</td><td>เติมหัวตาราง 16 ช่อง (รักษาแถวแรก £320,000)</td></tr>
                    <tr><td><strong>P05</strong></td><td>ชื่อคอลัมน์ <code>TIME_PERIOD</code> ซ้ำ</td><td>เปลี่ยนช่องที่ 2 เป็น <code>TIME_PERIOD_YEAR</code></td></tr>
                    <tr><td><strong>P01</strong></td><td>วันที่เป็นเลข Excel + เศษทศนิยม</td><td>แปลงเป็นปี-เดือน-วัน และปัดเศษราคาให้สวย</td></tr>
                    <tr><td><strong>P06</strong></td><td>มีเครื่องหมาย <code>'</code> หน้าโค้ด</td><td>ถอด <code>'</code> ออก โดยยังเก็บเลข 0 ด้านหน้าไว้</td></tr>
                    <tr><td><strong>P13, P20</strong></td><td>เขียนคำว่า <code>NA</code> หรือ <code>?</code></td><td>ปรับเป็นช่องว่างมาตรฐาน (ไม่เติม 0 แทน)</td></tr>
                  </tbody>
                </table>
              </div>
              <div class="card soft">
                <h3>ค่าที่หน้าตาเหมือนผิด แต่ “เป็นข้อมูลจริง ห้ามแก้”</h3>
                <ul>
                  <li><strong>P11 (อุบัติเหตุ):</strong> เลข <code>-1</code> ไม่ใช่ค่าเสีย แต่เป็นรหัสมาตรฐานอังกฤษที่แปลว่า “ไม่ระบุ” จึงต้องเก็บไว้</li>
                  <li><strong>P17 (ต้นไม้ NYC):</strong> คำว่า <code>None</code> แปลว่า “ไม่มีรั้วป้องกัน” เป็นคำตอบจริง ไม่ใช่ช่องว่าง</li>
                  <li><strong>P19 (Wikipedia):</strong> คำว่า <code>NA</code>, <code>NaN</code>, <code>null</code> คือ <strong>ชื่อบทความจริง</strong> ห้ามปล่อยให้โปรแกรมลบออก</li>
                  <li><strong>P20 (สำมะโนประชากร):</strong> ยึดโครงสร้าง 42 คอลัมน์ตรงตามเอกสาร PDF โจทย์ล่าสุด</li>
                </ul>
                <div class="note-pill"><strong>จุดเล่าสำคัญ:</strong> เราเข้าใจบริบทข้อมูลก่อนคลีน จึงไม่เผลอลบข้อมูลสำคัญทิ้งโดยไม่รู้ตัว</div>
              </div>
            </div>
            """,
        ),
        # Slide 3
        slide_shell(
            3,
            "วิธีคลีนข้อมูล · อ่านทีละแถวแบบไม่ให้ตกหล่น",
            "คลีนครบ 20 ไฟล์สำเร็จ 100% — นำเข้า 38,771,228 แถว ส่งออกครบ 38,771,228 แถว",
            f"""
            <div class="two-col chart-split">
              <div class="card">
                <h3>ระบบช่วยจัดการอะไรไปบ้าง?</h3>
                <ul>
                  <li><strong>ถอด <code>'</code> หน้าโค้ด (P06):</strong> แก้ไป <strong>{fmt_num(t['apostrophes_stripped'])}</strong> ช่อง</li>
                  <li><strong>จัดรูปช่องว่าง (<code>?</code> / <code>NA</code>):</strong> แก้ไป <strong>{fmt_num(t['qmarks_normalized'] + t['na_normalized'])}</strong> ช่อง</li>
                  <li><strong>จัดรูปวันที่ &amp; ทศนิยม (P01):</strong> <strong>{fmt_num(t['dates_converted'])}</strong> วันที่ · <strong>{fmt_num(t['floats_formatted'])}</strong> ตัวเลข</li>
                  <li><strong>ตัดช่องว่างหัว-ท้าย (Trim):</strong> <strong>{fmt_num(t['cells_trimmed'])}</strong> ช่อง</li>
                  <li><strong>ผลตรวจแถว:</strong> เข้า = ออก ({fmt_num(t['rows_out'])} แถว · แถวเสีย = <strong>0</strong>)</li>
                </ul>
                <div class="note-pill"><strong>จุดเล่าสำคัญ:</strong> ไม่เติม 0 แทนค่าว่าง และไม่ลบทิ้งแถวซ้ำอัตโนมัติ เพื่อไม่ให้ค่าเฉลี่ยในกราฟเพี้ยน</div>
              </div>
              <div class="card chart-card">
                <div class="chart-head">จำนวนช่องข้อมูลที่ระบบปรับปรุงให้สะอาด (แยกตามประเภทงาน)</div>
                <div id="chart_slide_3" class="chart-box"></div>
              </div>
            </div>
            """,
        ),
        # Slide 4
        slide_shell(
            4,
            "เบื้องหลังความเร็วเว็บ · จัดการไฟล์ใหญ่เกือบ 8 GB",
            "ย่อข้อมูลขนาด 7.97 GB ให้เปิดบนหน้าเว็บได้ใน < 1 วินาที (ไม่ค้าง)",
            f"""
            <div class="two-col chart-split">
              <div class="card">
                <h3>ปัญหาของไฟล์ใหญ่ และวิธีแก้แบบง่าย</h3>
                <ul>
                  <li><strong>ความท้าทาย:</strong> แค่ 3 ชุดใหญ่สุด (<code>{top6[0]['code']}</code>, <code>{top6[1]['code']}</code>, <code>{top6[2]['code']}</code>) ก็มีรวมกันเกือบ <strong>29 ล้านแถว</strong> แล้ว</li>
                  <li><strong>ปัญหาถ้าทำแบบปกติ:</strong> ถ้าส่งไฟล์ CSV 6 GB ให้เว็บเปิดตรง ๆ เครื่องผู้ใช้จะค้างทันที</li>
                  <li><strong>วิธีแก้ของเรา:</strong> ให้ Python คำนวณสถิติและสรุปข้อมูลกราฟไว้ล่วงหน้า <strong>ครบ 100%</strong> เป็นไฟล์ JSON เล็ก ๆ แล้วให้เว็บดึงมาแสดงเฉพาะชุดที่กดดู</li>
                </ul>
                <div class="note-pill"><strong>ผลลัพธ์:</strong> เปิดหน้าแรกใช้เวลา &lt; 1 วินาที (เกณฑ์ &le; 3 วิ) และสลับดูชุดข้อมูลทันใจ</div>
              </div>
              <div class="card chart-card">
                <div class="chart-head">6 ชุดข้อมูลที่มีขนาดใหญ่ที่สุดในระบบ (หน่วย: จำนวนแถว)</div>
                <div id="chart_slide_4" class="chart-box"></div>
              </div>
            </div>
            """,
        ),
        # Slide 5
        slide_shell(
            5,
            "ข้อค้นพบที่ 1 · การเงิน (P04) และการค้าออนไลน์ (P01)",
            "ร้องเรียนเครดิตพุ่งแตะ 7.31 ล้านเรื่อง/ปี — ส่วนร้านค้าออนไลน์ขายดีสุดเดือน พ.ย.",
            f"""
            <div class="two-col chart-split">
              <div class="card">
                <h3>สรุป 2 เรื่องเด่นสำหรับอธิบาย</h3>
                <ul>
                  <li><strong>การเงิน (P04 · {fmt_num(p04['rows'])} เรื่อง):</strong> <strong>71%</strong> เป็นเรื่องร้องเรียน “รายงานเครดิต” (14.25 ล้านเรื่อง) และยอดพุ่งสูงต่อเนื่องถึง <strong>7.31 ล้านเรื่อง</strong> ในปี 2026 แม้ตอบกลับทันเวลาถึง 99.41%</li>
                  <li><strong>ค้าปลีกออนไลน์ UK (P01 · {fmt_num(p01['rows'])} บิล):</strong> ยอดขายรวม <strong>£9.75 ล้าน</strong> โดย <strong>84%</strong> มาจากอังกฤษ และขายดีสุดเดือน <strong>พ.ย. 2011</strong> (£1.46 ล้าน)</li>
                  <li><strong>ข้อควรระวัง (P01):</strong> มีบิลคืนสินค้า ~1.96% และไม่ระบุรหัสลูกค้า 24.93% ต้องแยกออกก่อนคิดยอดซื้อต่อคน</li>
                </ul>
                <div class="note-pill"><strong>นำไปใช้ต่อ:</strong> เตรียมทีมรองรับข้อร้องเรียนกลุ่มเครดิต และสต็อกสินค้าล่วงหน้าก่อนเดือน พ.ย.</div>
              </div>
              <div class="card chart-card">
                <div class="chart-head">แนวโน้มข้อร้องเรียนทางการเงินรายปี (P04: เพิ่มขึ้นต่อเนื่องหลังปี 2020)</div>
                <div id="chart_slide_5" class="chart-box"></div>
              </div>
            </div>
            """,
        ),
        # Slide 6
        slide_shell(
            6,
            "ข้อค้นพบที่ 2 · การบินและการเดินทาง (P08 · เสริม P07, P09)",
            "การบิน (P08): ถ้าเครื่องออกช้า ขาเข้าแทบจะช้าตามทันที (สัมพันธ์กัน 96.3%)",
            f"""
            <div class="two-col chart-split">
              <div class="card">
                <h3>อธิบายปัญหาสายการบินดีเลย์ใน 3 ข้อ</h3>
                <ul>
                  <li><strong>ช้าต่อกันเป็นลูกโซ่:</strong> ดีเลย์ขาออกกับขาเข้าวิ่งตามกันเกือบ 100% (<code>r = 0.963</code>) ใน {fmt_num(p08['rows'])} เที่ยวบิน</li>
                  <li><strong>ตัวเลขที่ต้องระวัง:</strong> ปกติเครื่องถึงก่อนเวลา <code>8 นาที</code> แต่กลุ่ม <strong>5% ที่ช้าหนัก</strong> (P95) ดีเลย์นานเกิน <strong>74 นาที</strong></li>
                  <li><strong>ต้นตอใหญ่สุด:</strong> ใน 98,130 เที่ยวบินที่ดีเลย์ สาเหตุหลักคือ <strong>ระบบสายการบิน</strong> (25.6 นาที) และ <strong>เครื่องจากรอบก่อนมาช้า</strong> (24.6 นาที)</li>
                </ul>
                <div class="note-pill"><strong>เสริมเมือง NYC (P07 &amp; P09):</strong> คำร้องความร้อน (P07) พีคหน้าหนาว และ Taxi (P09) คนเรียกรถหนาแน่นช่วงเย็น–ค่ำ</div>
              </div>
              <div class="card chart-card">
                <div class="chart-head">สาเหตุความล่าช้าเฉลี่ยในเที่ยวบินที่ดีเลย์ (นาที) — ปัจจัยภายใน &amp; ลูกโซ่สูงกว่าอากาศ</div>
                <div id="chart_slide_6" class="chart-box"></div>
              </div>
            </div>
            """,
        ),
        # Slide 7
        slide_shell(
            7,
            "ข้อค้นพบที่ 3 · สิ่งแวดล้อม (P13) และการใช้ไฟฟ้า (P15)",
            "ฤดูหนาวฝุ่น PM2.5 พุ่งวิกฤต (P95 = 242) และคนใช้ไฟฟ้าพุ่งสูงตามพร้อมกัน",
            f"""
            <div class="two-col chart-split">
              <div class="card">
                <h3>ประเด็นสิ่งแวดล้อม &amp; พลังงานที่เข้าใจง่าย</h3>
                <ul>
                  <li><strong>ฝุ่นปักกิ่ง (P13 · 12 สถานี):</strong> ค่ากลางอยู่ที่ <code>55 µg/m³</code> แต่ช่วงพีค (P95) พุ่งถึง <strong>242 µg/m³</strong> โดยเขตเมืองมีฝุ่นมากกว่าชานเมืองทุกฤดู</li>
                  <li><strong>ตัวแปรที่เกี่ยวข้อง:</strong> PM2.5 ขึ้นพร้อมกับฝุ่นหยาบ <code>PM10</code> (r = 0.884) แต่จะ <strong>ลดลงเมื่อมีลมพัดแรง</strong> (r = -0.272)</li>
                  <li><strong>ไฟฟ้าลอนดอน (P15 · {fmt_num(p15_rows)} แถว):</strong> 29 ครัวเรือนใช้ไฟพุ่งสูงสุดช่วง <strong>ธ.ค.–ม.ค.</strong> จากการใช้เครื่องทำความร้อน</li>
                </ul>
                <div class="note-pill"><strong>นำไปใช้ต่อ:</strong> ตั้งระบบแจ้งเตือนภัยสุขภาพช่วงหน้าหนาว (พ.ย.–ก.พ.) และรณรงค์ลดโหลดไฟฟ้าช่วงพีค</div>
              </div>
              <div class="card chart-card">
                <div class="chart-head">ค่าเฉลี่ย PM2.5 ตามฤดูกาล × พื้นที่ (เขตเมืองสูงกว่าชานเมือง และพีคสุดในฤดูหนาว)</div>
                <div id="chart_slide_7" class="chart-box"></div>
              </div>
            </div>
            """,
        ),
        # Slide 8
        slide_shell(
            8,
            "ข้อค้นพบที่ 4 · การกระจายตัวไม่สมดุล (P20 & P16)",
            "บทเรียนสถิติ: ข้อมูลจริงไม่สมดุลสูง — ห้ามตัดสินใจจาก “ค่าเฉลี่ย” เพียงอย่างเดียว",
            f"""
            <div class="two-col chart-split">
              <div class="card">
                <h3>2 ตัวอย่างชัดเจนจากข้อมูลจริง</h3>
                <ul>
                  <li><strong>รายได้ประชากร (P20 · {fmt_num(p20['rows'])} คน):</strong> คนมีรายได้สูง &gt;$50,000 มีเพียง <strong>6.20%</strong> (กลุ่มอายุ 45–64 ปี มีโอกาสสูงสุด โดยเฉพาะเพศชาย <code>24.1%</code>)</li>
                  <li><strong>พื้นที่ป่า (P16 · {fmt_num(p16['rows'])} แปลง):</strong> ป่าหลักแค่ 2 ชนิดครอบคลุมพื้นที่ถึง <strong>85.2%</strong> ส่วนชนิดหายากมีแค่ <strong>0.47%</strong></li>
                  <li><strong>ผลกระทบต่อ AI:</strong> ถ้าไม่ถ่วงน้ำหนักข้อมูล โมเดลจะทายแต่กลุ่มใหญ่แล้วเมินกลุ่มส่วนน้อย</li>
                </ul>
                <div class="note-pill"><strong>หลักที่ถูกต้อง:</strong> รายงาน <strong>ค่ามัธยฐาน (Median) + P95</strong> คู่ค่าเฉลี่ย และใช้ตัวถ่วงน้ำหนักก่อนฝึกโมเดล</div>
              </div>
              <div class="card chart-card">
                <div class="chart-head">สัดส่วนผู้มีรายได้ &gt;$50,000 (%) แยกตามช่วงอายุและเพศ (P20 Census-Income)</div>
                <div id="chart_slide_8" class="chart-box"></div>
              </div>
            </div>
            """,
        ),
        # Slide 9
        slide_shell(
            9,
            "ความพร้อมของระบบเว็บ · ใช้ง่าย โปร่งใส มีแผนสำรอง",
            "เว็บแดชบอร์ดพร้อมใช้งานจริง: ดูง่าย ตรวจสอบได้ และเปิดได้แม้ไม่มีอินเทอร์เน็ต",
            """
            <div class="three-col">
              <div class="card">
                <h3>1. ใช้งานง่าย &amp; ปลอดภัย</h3>
                <ul>
                  <li><strong>เข้าสู่ระบบเร็ว:</strong> มีปุ่มกรอกรหัสทดสอบอัตโนมัติ (<code>judge / skill59</code>)</li>
                  <li><strong>ไม่หลงทาง:</strong> เลือกดู P01–P20 ได้ในคลิกเดียว พร้อมปุ่มกลับหน้าหลักและค้นหา</li>
                  <li><strong>สบายตา:</strong> สลับ <strong>โหมดสว่าง / โหมดมืด</strong> และจัดหมวดเป็น 4 ส่วนชัดเจน</li>
                </ul>
              </div>
              <div class="card">
                <h3>2. โปร่งใส &amp; ตรวจสอบได้จริง</h3>
                <ul>
                  <li><strong>ตารางตรวจครบ 20 ชุด:</strong> โชว์แถวเข้า-ออก, % สมบูรณ์, แถวซ้ำ และค่าผิดปกติ</li>
                  <li><strong>โหลดไปใช้ต่อได้ทันที:</strong> ปุ่มส่งออก <strong>CSV ตัวอย่าง 50 แถว</strong> และ <strong>พจนานุกรมข้อมูล</strong></li>
                  <li><strong>ทดสอบความเร็วสด:</strong> มีปุ่มกดวัดความเร็ว 3 รอบบนหน้าเว็บจริง</li>
                </ul>
              </div>
              <div class="card soft">
                <h3>3. พร้อมนำเสนอทุกสถานการณ์</h3>
                <ul>
                  <li><strong>ออนไลน์:</strong> เปิดใช้งานจริงได้ที่<br /><code>ai-udon.vercel.app</code></li>
                  <li><strong>แผนสำรอง (Offline):</strong> ดับเบิลคลิกไฟล์ <code>run_local.bat</code> เปิดเว็บได้ทันทีแม้เน็ตหลุด</li>
                  <li><strong>สไลด์แยก PDF:</strong> แยกออกจากเว็บเป็นเอกสารชุดนี้ เพื่อความสะอาดตาในการนำเสนอ</li>
                </ul>
              </div>
            </div>
            <div class="qa-bar" style="margin-top:0.16in;">
              <strong>จุดเด่นด้านการใช้งาน:</strong> กดเข้าได้ทันทีในคลิกเดียวด้วยบัญชี <code>judge / skill59</code> · ข้อมูลทุกชุดโหลดลื่น &lt; 1 วินาที · มีคู่มือ 4 ขั้นตอนในตัวเว็บ
            </div>
            """,
        ),
        # Slide 10
        slide_shell(
            10,
            "แผนงานในอนาคต & สรุปพร้อมตอบคำถาม · Action Plan & Q&A",
            "แผนนำไปใช้จริง 3 ระยะ พร้อมผู้รับผิดชอบ และประเด็นสำคัญพร้อมตอบกรรมการ",
            f"""
            <div class="card" style="margin-bottom:0.16in;">
              <h3>สรุปแผนปฏิบัติการ 3 ระยะ (ใครทำ · ทำอะไร · วัดผลอย่างไร)</h3>
              <table class="mini-table roadmap">
                <thead>
                  <tr><th>ระยะเวลา</th><th>ผู้รับผิดชอบ</th><th>สิ่งที่ลงมือทำได้ทันที</th><th>เป้าหมายที่วัดผลได้</th></tr>
                </thead>
                <tbody>
                  <tr>
                    <td><strong>ระยะสั้น</strong><br>(1–2 สัปดาห์)</td>
                    <td>ทีมจัดการข้อมูล</td>
                    <td>ใช้สคริปต์คลีนอัตโนมัติและคู่มือคอลัมน์จาก P01–P20 เป็นมาตรฐานตั้งต้นของทุกงาน</td>
                    <td><strong>ข้อมูลไม่ตกหล่น (0 แถว)</strong> และไม่มีแถวพัง</td>
                  </tr>
                  <tr>
                    <td><strong>ระยะกลาง</strong><br>(1–3 เดือน)</td>
                    <td>ฝ่ายปฏิบัติการ</td>
                    <td>ตั้งแจ้งเตือนเมื่อค่าเกินเกณฑ์ P95 (คำร้องเครดิต P04, ดีเลย์ P08, ฝุ่นฤดูหนาว P13)</td>
                    <td>ลดดีเลย์สะสม และเตือนภัยฝุ่นล่วงหน้า 24 ชม.</td>
                  </tr>
                  <tr>
                    <td><strong>ระยะยาว</strong><br>(3–6 เดือน)</td>
                    <td>ทีมพัฒนาโมเดล AI</td>
                    <td>ต่อยอดโมเดลทายเที่ยวบินดีเลย์ (P08) และจำแนกรายได้/ชนิดป่า (P20, P16)</td>
                    <td>ใช้ตัวถ่วงน้ำหนัก + F1-Score แทนความแม่นยำรวม</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <div class="qa-bar">
              <strong>สรุป 3 จุดแข็งพร้อมสาธิตสด (Q&amp;A):</strong>
              (1) ข้อมูลครบ 100% ({fmt_num(t['rows_out'])} แถว ไม่ตกหล่น) &nbsp;·&nbsp;
              (2) สถิติและกราฟคำนวณครบทั้ง 20 ชุด &nbsp;·&nbsp;
              (3) เว็บออนไลน์ + ออฟไลน์ + สไลด์ PDF ครบจบในระบบเดียว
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
    .card h3 {{ font-size: 13.8pt; font-weight: 700; color: #1e3a8a; margin-bottom: 0.12in; border-left: 4px solid #2563eb; padding-left: 9px; }}
    .card ul {{ padding-left: 0.22in; font-size: 12pt; line-height: 1.54; color: #1e293b; }}
    .card ul li {{ margin-bottom: 0.11in; }}
    .card ul.compact-list {{ font-size: 11.5pt; line-height: 1.46; }}
    .card ul.compact-list li {{ margin-bottom: 0.08in; }}
    code {{
      font-family: Consolas, monospace; font-size: 10pt; background: #eff6ff;
      padding: 1px 5px; border-radius: 4px; color: #1d4ed8; border: 1px solid #dbeafe;
    }}
    .note-pill {{
      margin-top: auto; background: #eff6ff; border: 1px solid #bfdbfe; border-left: 4px solid #2563eb;
      border-radius: 8px; padding: 0.10in 0.13in; font-size: 11pt; color: #1e3a8a; line-height: 1.42; font-weight: 500;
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
