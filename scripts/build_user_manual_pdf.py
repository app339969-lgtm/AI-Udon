"""Generate standalone 1-page A4 PDF Quick User Manual for the Skill 59 Web Dashboard."""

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
    profile_dir = tempfile.mkdtemp(prefix="edge_manual1p_")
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
    """Capture live PNG screenshots of Overview and Explorer screens for the 1-page manual."""
    handler = functools.partial(QuietHandler, directory=str(PUBLIC_DIR))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port_http = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()

    proc, sock = _open_edge_cdp(f"http://127.0.0.1:{port_http}/", port=9239, window_size="1360,780")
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
        time.sleep(1.3)

        shots: dict[str, str] = {}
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
    """Build a crisp single-page A4 Portrait Quick User Manual."""
    return f"""<!DOCTYPE html>
<html lang="th">
<head>
  <meta charset="UTF-8" />
  <title>คู่มือการใช้งานเว็บไซต์ (ฉบับย่อ 1 หน้า) — รายการที่ 59</title>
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
      font-size: 9.6pt;
      line-height: 1.44;
      -webkit-print-color-adjust: exact;
      print-color-adjust: exact;
    }}
    .page {{
      width: 8.27in;
      height: 11.69in;
      background: #ffffff;
      padding: 0.34in 0.40in 0.28in;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      overflow: hidden;
    }}
    .hero {{
      background: linear-gradient(135deg, #0b1120 0%, #16223b 62%, #1e3a8a 100%);
      color: #ffffff;
      border-radius: 10px;
      padding: 0.16in 0.22in;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 0.16in;
    }}
    .hero-eyebrow {{ font-size: 8.6pt; color: #7dd3fc; font-weight: 600; }}
    .hero-title {{ font-size: 15.5pt; font-weight: 700; line-height: 1.22; margin-top: 2px; }}
    .hero-sub {{ font-size: 9.2pt; color: rgba(255,255,255,0.88); margin-top: 2px; }}
    .hero-url {{
      background: rgba(255,255,255,0.12); border: 1px solid rgba(125,211,252,0.4);
      border-radius: 8px; padding: 8px 12px; text-align: right; flex-shrink: 0;
      font-size: 8.8pt; line-height: 1.45;
    }}
    .hero-url strong {{ color: #7dd3fc; display: block; font-size: 9.6pt; }}

    .steps-grid {{
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 0.10in;
    }}
    .step-card {{
      background: #f8fafc;
      border: 1px solid #dbe4f0;
      border-top: 3px solid #2563eb;
      border-radius: 8px;
      padding: 0.10in 0.11in;
    }}
    .step-num {{
      display: inline-block; background: #2563eb; color: #ffffff;
      font-size: 8pt; font-weight: 700; padding: 1px 7px; border-radius: 4px; margin-bottom: 4px;
    }}
    .step-card h4 {{ font-size: 10pt; font-weight: 700; color: #0f172a; margin-bottom: 3px; }}
    .step-card p {{ font-size: 8.8pt; color: #334155; line-height: 1.38; }}

    .shots-grid {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 0.12in;
    }}
    .shot-frame {{
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      overflow: hidden;
      background: #f1f5f9;
    }}
    .shot-frame img {{ width: 100%; height: 1.98in; object-fit: cover; object-position: top; display: block; }}
    .shot-cap {{
      background: #f8fafc; border-top: 1px solid #e2e8f0;
      padding: 4px 8px; font-size: 8.3pt; color: #475569; text-align: center; font-weight: 600;
    }}

    .two-col {{ display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 0.12in; }}
    .card {{
      background: #ffffff;
      border: 1px solid #dbe4f0;
      border-radius: 9px;
      padding: 0.11in 0.14in;
    }}
    .card.soft {{ background: #f8fafc; }}
    .card h3 {{
      font-size: 10.6pt; font-weight: 700; color: #1e3a8a;
      border-left: 3.5px solid #2563eb; padding-left: 7px; margin-bottom: 6px;
    }}
    table {{ width: 100%; border-collapse: collapse; font-size: 8.8pt; }}
    th {{ background: #0f172a; color: #ffffff; text-align: left; padding: 4px 7px; font-weight: 600; }}
    td {{ padding: 4px 7px; border-bottom: 1px solid #e2e8f0; vertical-align: top; line-height: 1.35; }}
    tr:nth-child(even) td {{ background: #f8fafc; }}
    ul {{ padding-left: 0.17in; font-size: 9pt; }}
    li {{ margin-bottom: 3px; line-height: 1.38; }}
    code {{
      font-family: Consolas, monospace; font-size: 8.6pt; background: #eff6ff;
      color: #1d4ed8; padding: 0.5px 4px; border-radius: 3px; border: 1px solid #dbeafe;
    }}

    .bottom-bar {{
      display: grid; grid-template-columns: 1fr 1fr; gap: 0.12in;
    }}
    .tip-box {{
      background: #eff6ff; border: 1px solid #bfdbfe; border-left: 4px solid #2563eb;
      border-radius: 8px; padding: 0.09in 0.12in; font-size: 8.8pt; color: #1e3a8a; line-height: 1.4;
    }}
    .offline-box {{
      background: #0f172a; color: #e2e8f0; border-radius: 8px;
      padding: 0.09in 0.12in; font-size: 8.8pt; line-height: 1.4;
    }}
    .offline-box strong {{ color: #7dd3fc; }}
    .offline-box code {{ background: rgba(255,255,255,0.12); color: #ffffff; border-color: rgba(255,255,255,0.2); }}

    .page-footer {{
      border-top: 1px solid #e2e8f0; padding-top: 5px;
      display: flex; justify-content: space-between; font-size: 8.2pt; color: #64748b;
    }}
    @media print {{
      body {{ background: #ffffff; }}
      .page {{ margin: 0; }}
    }}
  </style>
</head>
<body>
<section class="page">
  <!-- 1. Hero -->
  <header class="hero">
    <div>
      <div class="hero-eyebrow">รายการที่ 59 · ทักษะการวิเคราะห์ข้อมูล ระดับ ปวช.</div>
      <div class="hero-title">คู่มือการใช้งานเว็บแดชบอร์ดวิเคราะห์ข้อมูล (P01–P20)</div>
      <div class="hero-sub">สรุปจบใน 1 หน้า: วิธีเข้าสู่ระบบ การดูข้อมูล 20 ชุด การส่งออกไฟล์ และโหมดออฟไลน์</div>
    </div>
    <div class="hero-url">
      เว็บออนไลน์: <strong>https://ai-udon.vercel.app</strong>
      ออฟไลน์: <code>run_local.bat</code> &rarr; <code>127.0.0.1:8080</code>
    </div>
  </header>

  <!-- 2. 4 Quick Steps -->
  <div class="steps-grid">
    <div class="step-card">
      <span class="step-num">ขั้นที่ 1</span>
      <h4>ลงชื่อเข้าใช้</h4>
      <p>กดปุ่ม <strong>“กรอกข้อมูล”</strong> หน้าบัญชี <code>judge / skill59</code> หรือ <code>analyst / skill59</code> แล้วกด <strong>เข้าสู่ระบบ</strong></p>
    </div>
    <div class="step-card">
      <span class="step-num">ขั้นที่ 2</span>
      <h4>ดูภาพรวม &amp; ค้นหา</h4>
      <p>ตรวจตัวเลขรวม 38.77 ล้านแถว พิมพ์ค้นหา/กรองหมวดหมู่ แล้ว <strong>คลิกการ์ด P01–P20</strong> เพื่อเจาะลึก</p>
    </div>
    <div class="step-card">
      <span class="step-num">ขั้นที่ 3</span>
      <h4>เจาะลึก &amp; ส่งออก</h4>
      <p>อ่าน 4 ส่วน (ข้อค้นพบ, สถิติ, กราฟ, พจนานุกรม) และกดโหลด <strong>CSV 50 แถว</strong> หรือ <strong>พิมพ์ PDF</strong></p>
    </div>
    <div class="step-card">
      <span class="step-num">ขั้นที่ 4</span>
      <h4>ตรวจมาตรฐาน &amp; ความเร็ว</h4>
      <p>ดูตารางตรวจ 20 ชุดในแท็บ <strong>มาตรฐานคุณภาพ</strong> และกด <strong>ทดสอบประสิทธิภาพ 3 รอบ</strong> ด้านบน</p>
    </div>
  </div>

  <!-- 3. 2 Live Screenshots -->
  <div class="shots-grid">
    <div class="shot-frame">
      <img src="data:image/png;base64,{shots['overview']}" alt="หน้าภาพรวมและคุณภาพข้อมูล" />
      <div class="shot-cap">หน้า 1 · แท็บ “ภาพรวมและคุณภาพข้อมูล” (KPI, ผลคลีน, กราฟรวม, การ์ด P01–P20)</div>
    </div>
    <div class="shot-frame">
      <img src="data:image/png;base64,{shots['explorer']}" alt="หน้าวิเคราะห์รายชุด P04" />
      <div class="shot-cap">หน้า 2 · แท็บ “วิเคราะห์รายชุดข้อมูล” (ปุ่มสลับ P01–P20, โหลด CSV, สถิติ &amp; กราฟ)</div>
    </div>
  </div>

  <!-- 4. Menu + Buttons Guide -->
  <div class="two-col">
    <div class="card">
      <h3>เมนู 4 แท็บหลัก &amp; ปุ่มสำคัญบนเว็บ</h3>
      <table>
        <thead><tr><th style="width:34%;">เมนู / ปุ่ม</th><th>การใช้งาน</th></tr></thead>
        <tbody>
          <tr><td><strong>1. ภาพรวมและคุณภาพข้อมูล</strong></td><td>ดู KPI รวม, ผลคลีน Before→After และค้นหาชุดข้อมูล P01–P20</td></tr>
          <tr><td><strong>2. วิเคราะห์รายชุดข้อมูล</strong></td><td>ดู Insights, สถิติ Mean/Median/IQR/P95, กราฟ 4 มิติ และพจนานุกรม</td></tr>
          <tr><td><strong>3. มาตรฐานคุณภาพ &amp; ขั้นตอน</strong></td><td>ดูกฎห้ามลบค่าจริง (P11/P17/P19) และตาราง Audit ครบ 20 ชุด</td></tr>
          <tr><td><strong>4. คู่มือการใช้งาน</strong></td><td>ดูผังขั้นตอนอินโฟกราฟิก 4 ขั้นตอนบนหน้าเว็บ</td></tr>
          <tr><td><strong>พิมพ์ PDF / โหมดมืด</strong></td><td>บันทึกหน้ารายงานปัจจุบันเป็น PDF หรือสลับธีมมืด–สว่าง</td></tr>
          <tr><td><strong>ทดสอบ 3 รอบ / สถานะระบบ</strong></td><td>กดทดสอบความเร็ว (&le;3 วิ / &le;1 วิ) และจำลอง Empty/Error Recovery</td></tr>
        </tbody>
      </table>
    </div>

    <div class="card soft">
      <h3>บัญชีทดสอบ &amp; วิธีใช้งานสำคัญ</h3>
      <ul>
        <li><strong>บัญชีกรรมการ:</strong> <code>judge</code> / รหัส <code>skill59</code></li>
        <li><strong>บัญชีนักวิเคราะห์:</strong> <code>analyst</code> / รหัส <code>skill59</code></li>
        <li><strong>สลับชุดข้อมูลเร็ว:</strong> กดปุ่มรหัส <code>P01</code>–<code>P20</code> แถวบนสุดในแท็บ 2</li>
        <li><strong>โหลดไปเปิด Excel:</strong> กดปุ่ม <strong>CSV (50 แถว)</strong> หรือ <strong>พจนานุกรมข้อมูล</strong></li>
        <li><strong>เมื่อค้นหาไม่พบ:</strong> กดปุ่ม <strong>“รีเซ็ตตัวกรองทั้งหมด”</strong> ที่ปรากฏขึ้น</li>
        <li><strong>หลักอ่านค่าสถิติ:</strong> ข้อมูลเบ้สูงให้ดู <strong>Median &amp; P95</strong> คู่ Mean เสมอ</li>
      </ul>
    </div>
  </div>

  <!-- 5. Offline + Companion Files -->
  <div class="bottom-bar">
    <div class="offline-box">
      <strong>โหมดออฟไลน์ (กรณีไม่มีอินเทอร์เน็ต):</strong>
      เข้าไปที่โฟลเดอร์ <code>C:\\Ai udon</code> แล้วดับเบิลคลิกไฟล์ <code>run_local.bat</code> จากนั้นเปิดเบราว์เซอร์ไปที่ <code>http://127.0.0.1:8080</code> ใช้งานได้ครบ 100%
    </div>
    <div class="tip-box">
      <strong>เอกสารคู่กันในโฟลเดอร์หลัก:</strong><br />
      • สไลด์นำเสนอ (10 หน้า 16:9): <code>Skill59_Presentation_Slides.pdf</code><br />
      • อัปเดตข้อมูลใหม่: รัน <code>clean_datasets.py</code> &rarr; <code>build_dashboard_data.py</code>
    </div>
  </div>

  <footer class="page-footer">
    <span>คู่มือการใช้งานเว็บไซต์ (ฉบับ 1 หน้า) · ระบบวิเคราะห์ชุดข้อมูล P01–P20</span>
    <span>หน้า 1 / 1</span>
  </footer>
</section>
</body>
</html>
"""


def print_html_to_pdf(html_path: Path, pdf_path: Path) -> None:
    """Render HTML file to A4 Portrait PDF using Edge CDP Page.printToPDF."""
    proc, sock = _open_edge_cdp(html_path.resolve().as_uri(), port=9240, window_size="1200,1600")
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
    tmp_html = Path(tempfile.gettempdir()) / "skill59_web_user_manual_1p.html"
    tmp_html.write_text(html_text, encoding="utf-8")
    print_html_to_pdf(tmp_html, OUTPUT_PDF)
    print(f"MANUAL_PDF_GENERATED: {OUTPUT_PDF} ({OUTPUT_PDF.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
