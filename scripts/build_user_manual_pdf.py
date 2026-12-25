"""Generate standalone 4-page A4 PDF User Manual for the Skill 59 Web Dashboard."""

from __future__ import annotations

import base64
import functools
import http.server
import json
import os
import socket
import struct
import subprocess
import tempfile
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
PUBLIC_DIR = ROOT_DIR / "public"
OUTPUT_PDF = ROOT_DIR / "Skill59_Web_User_Manual.pdf"
EDGE_EXE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    """Serve static files silently."""

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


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


def _open_edge_cdp(url: str, port: int, window_size: str = "1360,820") -> tuple[subprocess.Popen[bytes], socket.socket]:
    if not EDGE_EXE.exists():
        raise FileNotFoundError(f"Edge not found at {EDGE_EXE}")
    profile_dir = tempfile.mkdtemp(prefix="edge_manual_")
    proc = subprocess.Popen(
        [
            str(EDGE_EXE),
            "--headless=new",
            "--disable-gpu",
            f"--window-size={window_size}",
            f"--remote-debugging-port={port}",
            f"--user-data-dir={profile_dir}",
            url,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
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
        proc.terminate()
        raise RuntimeError("Timed out waiting for Edge CDP")
    return proc, _ws_handshake(ws_url)


def capture_web_screenshots() -> dict[str, str]:
    """Spin up an ephemeral local HTTP server on public/ and capture base64 PNGs of live UI states."""
    handler = functools.partial(QuietHandler, directory=str(PUBLIC_DIR))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port_http = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()

    proc, sock = _open_edge_cdp(f"http://127.0.0.1:{port_http}/", port=9237, window_size="1360,800")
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

    try:
        cdp("Runtime.enable")
        cdp("Page.enable")
        time.sleep(1.4)

        shots: dict[str, str] = {}
        shots["login"] = cdp("Page.captureScreenshot", {"format": "png"})["data"]

        cdp(
            "Runtime.evaluate",
            {
                "expression": """(async () => {
                  document.querySelector('[data-fill-user="judge"]').click();
                  document.getElementById('loginForm').dispatchEvent(new Event('submit', {cancelable:true, bubbles:true}));
                  await new Promise(r => setTimeout(r, 850));
                })()""",
                "awaitPromise": True,
            },
        )
        shots["overview"] = cdp("Page.captureScreenshot", {"format": "png"})["data"]

        cdp(
            "Runtime.evaluate",
            {
                "expression": """(async () => {
                  document.querySelector('[data-jump="P04"]').click();
                  await new Promise(r => setTimeout(r, 950));
                  window.scrollTo(0, 0);
                })()""",
                "awaitPromise": True,
            },
        )
        shots["explorer"] = cdp("Page.captureScreenshot", {"format": "png"})["data"]

        cdp(
            "Runtime.evaluate",
            {
                "expression": """(async () => {
                  document.querySelector('[data-tab="rules"]').click();
                  await new Promise(r => setTimeout(r, 450));
                  window.scrollTo(0, 0);
                })()""",
                "awaitPromise": True,
            },
        )
        shots["rules"] = cdp("Page.captureScreenshot", {"format": "png"})["data"]
        return shots
    finally:
        try:
            sock.close()
        except Exception:
            pass
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except Exception:
            proc.kill()
        httpd.shutdown()


def build_manual_html(shots: dict[str, str]) -> str:
    """Build 4-page A4 Portrait HTML User Manual with embedded real UI screenshots."""
    return f"""<!DOCTYPE html>
<html lang="th">
<head>
  <meta charset="UTF-8" />
  <title>คู่มือการใช้งานเว็บไซต์ — ระบบวิเคราะห์ชุดข้อมูล P01–P20 (รายการที่ 59)</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Thai:wght@400;500;600;700&family=Sarabun:wght@400;500;600;700&display=swap" rel="stylesheet" />
  <style>
    @page {{
      size: A4 portrait;
      margin: 0;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body {{
      font-family: 'Sarabun', 'Noto Sans Thai', 'Segoe UI', sans-serif;
      color: #0f172a;
      background: #e2e8f0;
      font-size: 10.6pt;
      line-height: 1.52;
      -webkit-print-color-adjust: exact;
      print-color-adjust: exact;
    }}
    .page {{
      width: 8.27in;
      height: 11.69in;
      background: #ffffff;
      padding: 0.45in 0.50in 0.36in;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      overflow: hidden;
      page-break-after: always;
      break-after: page;
    }}
    .page:last-child {{ page-break-after: auto; break-after: auto; }}
    .hero-banner {{
      background: linear-gradient(135deg, #0b1120 0%, #16223b 62%, #1e3a8a 100%);
      color: #ffffff;
      border-radius: 12px;
      padding: 0.24in 0.26in;
      margin-bottom: 0.18in;
    }}
    .hero-eyebrow {{ font-size: 9.5pt; color: #7dd3fc; font-weight: 600; margin-bottom: 4px; }}
    .hero-title {{ font-size: 18pt; font-weight: 700; line-height: 1.25; margin-bottom: 6px; }}
    .hero-sub {{ font-size: 10.2pt; color: rgba(255,255,255,0.88); }}
    .page-header {{
      border-bottom: 2px solid #2563eb;
      padding-bottom: 0.08in;
      margin-bottom: 0.16in;
      display: flex;
      justify-content: space-between;
      align-items: baseline;
    }}
    .page-header h2 {{ font-size: 14.5pt; font-weight: 700; color: #0f172a; }}
    .badge {{
      background: #eff6ff; color: #1d4ed8; border: 1px solid #bfdbfe;
      font-size: 9.2pt; font-weight: 700; padding: 2px 10px; border-radius: 999px;
      white-space: nowrap; flex-shrink: 0;
    }}
    .content {{ flex: 1; display: flex; flex-direction: column; gap: 0.12in; overflow: hidden; }}
    .card {{
      background: #ffffff;
      border: 1px solid #dbe4f0;
      border-radius: 10px;
      padding: 0.13in 0.17in;
    }}
    .card.soft {{ background: #f8fafc; }}
    .card h3 {{
      font-size: 11.4pt; font-weight: 700; color: #1e3a8a;
      border-left: 4px solid #2563eb; padding-left: 8px; margin-bottom: 0.07in;
    }}
    .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 0.13in; }}
    .shot-frame {{
      border: 1px solid #cbd5e1;
      border-radius: 10px;
      overflow: hidden;
      background: #f1f5f9;
      box-shadow: 0 3px 10px rgba(15, 23, 42, 0.07);
      flex-shrink: 0;
    }}
    .shot-frame img {{ width: 100%; height: 2.95in; object-fit: cover; object-position: top; display: block; }}
    .shot-frame.tall img {{ height: 3.35in; object-position: center; }}
    .shot-caption {{
      background: #f8fafc; border-top: 1px solid #e2e8f0;
      padding: 5px 10px; font-size: 9pt; color: #475569; text-align: center; font-weight: 500;
    }}
    ul, ol {{ padding-left: 0.20in; }}
    li {{ margin-bottom: 4px; }}
    code {{
      font-family: Consolas, monospace; font-size: 9.4pt; background: #eff6ff;
      color: #1d4ed8; padding: 1px 5px; border-radius: 4px; border: 1px solid #dbeafe;
    }}
    table {{ width: 100%; border-collapse: collapse; font-size: 9.8pt; }}
    th {{ background: #0f172a; color: #ffffff; text-align: left; padding: 6px 8px; font-weight: 600; }}
    td {{ padding: 6px 8px; border-bottom: 1px solid #e2e8f0; vertical-align: top; }}
    tr:nth-child(even) td {{ background: #f8fafc; }}
    .tip-box {{
      background: #eff6ff; border: 1px solid #bfdbfe; border-left: 4px solid #2563eb;
      border-radius: 8px; padding: 0.10in 0.14in; font-size: 9.8pt; color: #1e3a8a;
    }}
    .cmd-box {{
      background: #0f172a; color: #e2e8f0; border-radius: 8px; padding: 0.11in 0.14in;
      font-family: Consolas, monospace; font-size: 9.4pt; line-height: 1.5;
    }}
    .page-footer {{
      border-top: 1px solid #e2e8f0; padding-top: 0.08in; margin-top: 0.10in;
      display: flex; justify-content: space-between; font-size: 8.8pt; color: #64748b;
    }}
    @media print {{
      body {{ background: #ffffff; }}
      .page {{ margin: 0; }}
    }}
  </style>
</head>
<body>

<!-- PAGE 1: Cover, URLs & Login -->
<section class="page">
  <div class="content">
    <div class="hero-banner">
      <div class="hero-eyebrow">รายการที่ 59 · ทักษะการวิเคราะห์ข้อมูล ระดับ ปวช. · เอกสารประกอบการใช้งานเว็บไซต์</div>
      <div class="hero-title">คู่มือการใช้งานเว็บแดชบอร์ดวิเคราะห์ข้อมูล (P01–P20)</div>
      <div class="hero-sub">สำหรับคณะกรรมการตัดสิน นักวิเคราะห์ข้อมูล และผู้ใช้งานทั่วไป — ครอบคลุมการเข้าสู่ระบบ การสำรวจข้อมูล 20 ชุด การส่งออกรายงาน และโหมดออฟไลน์</div>
    </div>

    <div class="two-col">
      <div class="card">
        <h3>ช่องทางเข้าใช้งานเว็บไซต์</h3>
        <ul>
          <li><strong>ออนไลน์ (Vercel):</strong><br /><code>https://ai-udon.vercel.app</code></li>
          <li><strong>ออฟไลน์ (ในเครื่อง):</strong> ดับเบิลคลิกไฟล์ <code>run_local.bat</code> แล้วเปิด<br /><code>http://127.0.0.1:8080</code></li>
          <li><strong>สไลด์นำเสนอแยกไฟล์:</strong><br /><code>Skill59_Presentation_Slides.pdf</code></li>
        </ul>
      </div>
      <div class="card soft">
        <h3>บัญชีทดสอบสำหรับเข้าสู่ระบบ (Test Accounts)</h3>
        <table>
          <thead><tr><th>บทบาท</th><th>Username</th><th>Password</th></tr></thead>
          <tbody>
            <tr><td><strong>คณะกรรมการตัดสิน</strong></td><td><code>judge</code></td><td><code>skill59</code></td></tr>
            <tr><td><strong>นักวิเคราะห์ข้อมูล</strong></td><td><code>analyst</code></td><td><code>skill59</code></td></tr>
          </tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <h3>ขั้นตอนที่ 1: การลงชื่อเข้าใช้ระบบ (Login Gate)</h3>
      <ol>
        <li>เปิดหน้าเว็บจะพบกล่องลงชื่อเข้าใช้ (รองรับทั้งบัญชี <strong>judge</strong> และ <strong>analyst</strong>)</li>
        <li><strong>วิธีที่เร็วที่สุด:</strong> กดปุ่ม <strong>“กรอกข้อมูล”</strong> หลังชื่อบัญชีที่ต้องการ ระบบจะใส่ Username และ Password ให้อัตโนมัติ</li>
        <li>กดปุ่ม <strong>“เข้าสู่ระบบ”</strong> เพื่อเข้าสู่หน้าหลักของแดชบอร์ด</li>
      </ol>
    </div>

    <div class="shot-frame tall">
      <img src="data:image/png;base64,{shots['login']}" alt="หน้าจอลงชื่อเข้าใช้" />
      <div class="shot-caption">ภาพที่ 1: หน้าจอลงชื่อเข้าใช้ระบบ พร้อมปุ่ม “กรอกข้อมูล” อัตโนมัติ 1 คลิก และคำแนะนำไฟล์ออฟไลน์</div>
    </div>
  </div>
  <footer class="page-footer">
    <span>คู่มือการใช้งานเว็บไซต์ · ระบบวิเคราะห์ชุดข้อมูล P01–P20</span>
    <span>หน้า 1 / 4</span>
  </footer>
</section>

<!-- PAGE 2: Tab 1 Overview & Topbar Controls -->
<section class="page">
  <div class="content">
    <header class="page-header">
      <h2>ส่วนที่ 1 · หน้า “ภาพรวมและคุณภาพข้อมูล” และแถบควบคุมหลัก</h2>
      <span class="badge">แท็บที่ 1 จาก 4</span>
    </header>

    <div class="shot-frame">
      <img src="data:image/png;base64,{shots['overview']}" alt="หน้าภาพรวมและคุณภาพข้อมูล" />
      <div class="shot-caption">ภาพที่ 2: แท็บ “ภาพรวมและคุณภาพข้อมูล” แสดง KPI หลัก ผลสรุปการคลีนข้อมูล กราฟภาพรวม และการ์ด P01–P20</div>
    </div>

    <div class="card">
      <h3>คำอธิบายปุ่มบนแถบหัวเว็บ (Header) และแถบสถานะระบบ</h3>
      <table>
        <thead><tr><th style="width:28%;">ปุ่ม / ส่วนประกอบ</th><th>หน้าที่การทำงาน</th></tr></thead>
        <tbody>
          <tr><td><strong>เมนู 4 แท็บหลัก</strong></td><td>สลับระหว่าง <code>ภาพรวมและคุณภาพข้อมูล</code>, <code>วิเคราะห์รายชุดข้อมูล (P01–P20)</code>, <code>มาตรฐานคุณภาพ &amp; ขั้นตอน</code> และ <code>คู่มือการใช้งาน</code></td></tr>
          <tr><td><strong>พิมพ์ / บันทึก PDF</strong></td><td>สั่งพิมพ์หรือบันทึกหน้าแดชบอร์ดที่กำลังเปิดอยู่เป็นไฟล์ PDF ได้ทันที (ซ่อนเมนูรบกวนอัตโนมัติ)</td></tr>
          <tr><td><strong>โหมดมืด / โหมดสว่าง</strong></td><td>สลับธีมสีหน้าเว็บและกราฟทั้งหมดให้สบายตา และจำค่าไว้เมื่อเปิดครั้งถัดไป</td></tr>
          <tr><td><strong>ทดสอบประสิทธิภาพ 3 รอบ</strong></td><td>ทดสอบความเร็วโหลดข้อมูลและสลับมิติบนเบราว์เซอร์จริง เทียบเกณฑ์ &le; 3 วินาที และ &le; 1 วินาที</td></tr>
          <tr><td><strong>ทดสอบสถานะระบบ</strong></td><td>เปิดตัวอย่างสถานะ Loading / Empty State / Error Recovery และปุ่มกู้คืนตัวกรอง</td></tr>
        </tbody>
      </table>
    </div>

    <div class="card soft">
      <h3>การค้นหา กรอง และเลือกเปิดดูชุดข้อมูล (Overview &rarr; Detail)</h3>
      <ul>
        <li>เลื่อนลงด้านล่างของแท็บแรกจะพบการ์ดชุดข้อมูลทั้ง 20 ชุด (<code>P01–P20</code>) พร้อมช่อง <strong>ค้นหาชื่อ/รหัส</strong>, ตัวกรอง <strong>หมวดหมู่ (Domain)</strong> และ <strong>จัดเรียง</strong></li>
        <li>หากค้นหาแล้วไม่พบข้อมูล ระบบจะแสดงกล่อง <strong>“ไม่พบชุดข้อมูลที่ตรงกับเงื่อนไข”</strong> พร้อมปุ่ม <strong>“รีเซ็ตตัวกรองทั้งหมด”</strong></li>
        <li><strong>คลิกที่การ์ดใดก็ได้</strong> ระบบจะเปิดแท็บที่ 2 เพื่อเจาะลึกสถิติ กราฟ และพจนานุกรมของชุดข้อมูลนั้นทันที</li>
      </ul>
    </div>
  </div>
  <footer class="page-footer">
    <span>คู่มือการใช้งานเว็บไซต์ · ระบบวิเคราะห์ชุดข้อมูล P01–P20</span>
    <span>หน้า 2 / 4</span>
  </footer>
</section>

<!-- PAGE 3: Tab 2 Explorer -->
<section class="page">
  <div class="content">
    <header class="page-header">
      <h2>ส่วนที่ 2 · หน้า “วิเคราะห์รายชุดข้อมูล (P01–P20)” และการส่งออกไฟล์</h2>
      <span class="badge">แท็บที่ 2 จาก 4</span>
    </header>

    <div class="shot-frame">
      <img src="data:image/png;base64,{shots['explorer']}" alt="หน้าวิเคราะห์รายชุดข้อมูล P04" />
      <div class="shot-caption">ภาพที่ 3: แท็บ “วิเคราะห์รายชุดข้อมูล” แสดง Breadcrumb, แถบเลือกเร็ว P01–P20, ปุ่มดาวน์โหลด CSV/PDF และสถิติเชิงลึก</div>
    </div>

    <div class="card">
      <h3>องค์ประกอบ 4 ส่วนหลักภายในหน้าวิเคราะห์รายชุด</h3>
      <table>
        <thead><tr><th style="width:22%;">ส่วนที่</th><th>ข้อมูลที่แสดงและวิธีอ่าน</th></tr></thead>
        <tbody>
          <tr><td><strong>ส่วนที่ 1<br>ข้อค้นพบ &amp; ข้อจำกัด</strong></td><td>สรุปใจความสำคัญเชิงบริหาร (Insights), ข้อเสนอแนะที่ทำต่อได้จริง และข้อจำกัดที่ต้องระวังของชุดข้อมูลนั้น</td></tr>
          <tr><td><strong>ส่วนที่ 2<br>สถิติเชิงตัวเลข &amp; ค่าหาย</strong></td><td>ค่าเฉลี่ย (Mean), มัธยฐาน (Median), ส่วนเบี่ยงเบน (Std), Q1–Q3, IQR, P95, Outliers และตาราง Before &rarr; After</td></tr>
          <tr><td><strong>ส่วนที่ 3<br>กราฟวิเคราะห์เชิงลึก</strong></td><td>กราฟ ECharts (Histogram, Boxplot, Heatmap, Stratified Comparison) พร้อมกรอบสรุป <strong>สิ่งที่พบ · ความหมาย · แนวทางต่อ</strong></td></tr>
          <tr><td><strong>ส่วนที่ 4<br>พจนานุกรมข้อมูล</strong></td><td>คำอธิบายความหมาย หน่วย และชนิดข้อมูลครบทุกคอลัมน์ พร้อมช่องพิมพ์ค้นหาคอลัมน์ที่ต้องการ</td></tr>
        </tbody>
      </table>
    </div>

    <div class="two-col">
      <div class="card soft">
        <h3>การสลับชุดข้อมูลและนำทาง</h3>
        <ul>
          <li>คลิกปุ่มรหัส <code>P01</code> ถึง <code>P20</code> ด้านบนเพื่อสลับชุดทันที</li>
          <li>กดปุ่ม <strong>“&larr; กลับหน้าภาพรวม”</strong> หรือลิงก์ Breadcrumb เพื่อย้อนกลับ</li>
        </ul>
      </div>
      <div class="card soft">
        <h3>ปุ่มดาวน์โหลดและส่งออกข้อมูล</h3>
        <ul>
          <li><strong>CSV (50 แถว):</strong> โหลดข้อมูลตัวอย่างหลังคลีนไปเปิดใน Excel ได้ทันที</li>
          <li><strong>พจนานุกรมข้อมูล (CSV):</strong> ส่งออกคำอธิบายทุกคอลัมน์ของชุดนั้น</li>
        </ul>
      </div>
    </div>

    <div class="tip-box">
      <strong>คำแนะนำในการอ่านตัวเลข:</strong> หากข้อมูลมีความเบ้สูง (เช่น ราคาบ้าน รายได้ หรือค่าฝุ่น) ควรอ่าน <strong>ค่ามัธยฐาน (Median)</strong> และ <strong>P95</strong> ควบคู่กับค่าเฉลี่ย (Mean) เพื่อไม่ให้ค่าสุดโต่งดึงความเข้าใจคลาดเคลื่อน
    </div>
  </div>
  <footer class="page-footer">
    <span>คู่มือการใช้งานเว็บไซต์ · ระบบวิเคราะห์ชุดข้อมูล P01–P20</span>
    <span>หน้า 3 / 4</span>
  </footer>
</section>

<!-- PAGE 4: Tabs 3 & 4, Offline Mode & Troubleshooting -->
<section class="page">
  <div class="content">
    <header class="page-header">
      <h2>ส่วนที่ 3 · แท็บมาตรฐานคุณภาพ คู่มือในเว็บ และโหมดออฟไลน์</h2>
      <span class="badge">แท็บ 3–4 &amp; แผนสำรอง</span>
    </header>

    <div class="shot-frame">
      <img src="data:image/png;base64,{shots['rules']}" alt="หน้ามาตรฐานคุณภาพและตาราง Audit 20 ชุด" />
      <div class="shot-caption">ภาพที่ 4: แท็บ “มาตรฐานคุณภาพ &amp; ขั้นตอน” แสดงตารางตรวจสอบความครบถ้วนครบทั้ง 20 ชุด และปุ่มโหลดตัวอย่าง CSV</div>
    </div>

    <div class="two-col">
      <div class="card">
        <h3>แท็บ 3: มาตรฐานคุณภาพ &amp; ขั้นตอน</h3>
        <ul>
          <li>สรุปเกณฑ์คุ้มกันข้อมูลสำคัญที่ห้ามแปลงผิด (เช่น <code>-1</code> ของ P11, <code>None</code> ของ P17, บทความของ P19)</li>
          <li>ตาราง <strong>Audit ครบ 20 ชุด</strong> ตรวจดูจำนวนแถว In &rarr; Out (% สมบูรณ์, แถวซ้ำ, Outliers, Key Pass Rate) และกดกระโดดไปดูแต่ละชุดได้ทันที</li>
        </ul>
      </div>
      <div class="card">
        <h3>แท็บ 4: คู่มือการใช้งานในหน้าเว็บ</h3>
        <ul>
          <li>แสดงผังขั้นตอนการทำงาน 4 ขั้นตอนแบบอินโฟกราฟิก อ่านจบได้ภายใน 1 นาที</li>
          <li>มีปุ่ม <strong>“พิมพ์ / บันทึกคู่มือ PDF”</strong> สำหรับพิมพ์หน้าอินโฟกราฟิกจากเบราว์เซอร์ได้โดยตรง</li>
        </ul>
      </div>
    </div>

    <div class="card soft">
      <h3>วิธีใช้งานแบบออฟไลน์ (Offline Fail-Safe) เมื่อไม่มีอินเทอร์เน็ต</h3>
      <p style="margin-bottom:6px;">ในกรณีสถานที่แข่งขันหรือห้องประชุมไม่มีอินเทอร์เน็ต สามารถเปิดเว็บจากไฟล์ในเครื่อง <code>C:\\Ai udon</code> ได้ครบ 100%:</p>
      <div class="cmd-box">1) ดับเบิลคลิกไฟล์ <strong>run_local.bat</strong> (หรือรัน <strong>.\\run_local.ps1</strong>)<br/>2) เปิดเบราว์เซอร์ (Edge / Chrome) ไปที่ <strong>http://127.0.0.1:8080</strong></div>
    </div>

    <div class="card">
      <h3>การแก้ไขปัญหาเบื้องต้น (FAQ)</h3>
      <table>
        <thead><tr><th style="width:36%;">อาการที่พบ</th><th>วิธีแก้ไข</th></tr></thead>
        <tbody>
          <tr><td>ค้นหาแล้วไม่พบการ์ดชุดข้อมูล</td><td>กดปุ่ม <strong>“รีเซ็ตตัวกรองทั้งหมด”</strong> เพื่อล้างคำค้นและหมวดหมู่</td></tr>
          <tr><td>ต้องการไฟล์สไลด์นำเสนอ 10 หน้า</td><td>เปิดไฟล์ <code>Skill59_Presentation_Slides.pdf</code> ในโฟลเดอร์หลักโปรเจกต์</td></tr>
          <tr><td>ต้องการอัปเดตข้อมูลหรือรันสคริปต์ใหม่</td><td>รัน <code>python scripts\\clean_datasets.py</code> ตามด้วย <code>python scripts\\build_dashboard_data.py</code></td></tr>
        </tbody>
      </table>
    </div>
  </div>
  <footer class="page-footer">
    <span>คู่มือการใช้งานเว็บไซต์ · ระบบวิเคราะห์ชุดข้อมูล P01–P20</span>
    <span>หน้า 4 / 4</span>
  </footer>
</section>

</body>
</html>
"""


def print_html_to_pdf(html_path: Path, pdf_path: Path) -> None:
    """Render HTML file to A4 Portrait PDF using Edge CDP Page.printToPDF."""
    proc, sock = _open_edge_cdp(html_path.resolve().as_uri(), port=9238, window_size="1200,1600")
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

    try:
        cdp("Runtime.enable")
        for _ in range(30):
            res = cdp(
                "Runtime.evaluate",
                {
                    "expression": "(async () => { await document.fonts.ready; return Array.from(document.images).every(i => i.complete && i.naturalWidth > 0); })()",
                    "awaitPromise": True,
                    "returnByValue": True,
                },
            )
            if res.get("result", {}).get("value") is True:
                break
            time.sleep(0.25)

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
        pdf_path.write_bytes(base64.b64decode(pdf_res["data"]))
    finally:
        try:
            sock.close()
        except Exception:
            pass
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except Exception:
            proc.kill()


def main() -> None:
    shots = capture_web_screenshots()
    html_text = build_manual_html(shots)
    tmp_html = Path(tempfile.gettempdir()) / "skill59_web_user_manual.html"
    tmp_html.write_text(html_text, encoding="utf-8")
    print_html_to_pdf(tmp_html, OUTPUT_PDF)
    print(f"MANUAL_PDF_GENERATED: {OUTPUT_PDF} ({OUTPUT_PDF.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
