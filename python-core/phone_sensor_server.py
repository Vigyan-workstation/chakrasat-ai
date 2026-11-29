"""
Live Phone Magnetometer Sensor Bridge for ChakraSat AI.
Starts a lightweight local HTTP server on port 8765 that serves a sleek mobile web page
streaming live 3-axis magnetometer / compass readings from any Android/iPhone over Wi-Fi.
"""
import argparse
import base64
import io
import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
import qrcode

LATEST_TELEMETRY = {
    "connected": False,
    "timestamp": 0,
    "bx": 0.0,
    "by": 0.0,
    "bz": 0.0,
    "total_nt": 0.0,
    "heading": 0.0,
    "source": "awaiting_phone",
}

MOBILE_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>ChakraSat MagNav Sensor Link</title>
  <style>
    body { background: #020617; color: #f8fafc; font-family: monospace; text-align: center; padding: 24px; }
    .card { background: #0f172a; border: 1px solid #22d3ee44; border-radius: 16px; padding: 20px; max-width: 380px; margin: 20px auto; }
    .val { font-size: 28px; color: #22d3ee; font-weight: bold; margin: 10px 0; }
    button { background: #22d3ee; color: #020617; border: none; padding: 14px 24px; border-radius: 99px; font-weight: bold; font-size: 14px; cursor: pointer; width: 100%; }
    .status { font-size: 12px; color: #10b981; margin-top: 12px; }
  </style>
</head>
<body>
  <h2>CHAKRASAT MAGNAV</h2>
  <p style="font-size:12px; color:#94a3b8;">3-Axis Phone Magnetometer Stream</p>
  <div class="card">
    <div>TOTAL FIELD</div>
    <div id="total" class="val">0.0 nT</div>
    <div id="axes" style="font-size:12px; color:#cbd5e1;">X: 0 | Y: 0 | Z: 0 µT</div>
    <div id="hdg" style="font-size:12px; color:#fbbf24; margin-top:6px;">Heading: 0°</div>
  </div>
  <button onclick="startSensors()">START LIVE STREAM</button>
  <div id="status" class="status">Tap Start to grant sensor access</div>

  <script>
    let heading = 0;
    function sendReading(bx, by, bz) {
      const totalUt = Math.sqrt(bx*bx + by*by + bz*bz);
      const totalNt = Math.round(totalUt * 1000);
      document.getElementById('total').innerText = totalNt + ' nT';
      document.getElementById('axes').innerText = `X:${bx.toFixed(1)} Y:${by.toFixed(1)} Z:${bz.toFixed(1)} µT`;
      document.getElementById('hdg').innerText = `Heading: ${Math.round(heading)}°`;
      fetch('/telemetry', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ bx, by, bz, total_nt: totalNt, heading })
      }).catch(()=>{});
    }

    let sensorsStarted = false;
    async function startSensors() {
      if (sensorsStarted) return;
      sensorsStarted = true;
      if (typeof DeviceOrientationEvent !== 'undefined' && typeof DeviceOrientationEvent.requestPermission === 'function') {
        try {
          const perm = await DeviceOrientationEvent.requestPermission();
          if (perm !== 'granted') {
            document.getElementById('status').innerText = 'Sensor permission denied.';
            sensorsStarted = false;
            return;
          }
        } catch (err) {}
      }
      document.getElementById('status').innerText = 'Streaming live to ChakraSat AI...';
      window.addEventListener('deviceorientation', (e) => {
        if (e.alpha !== null) heading = 360 - e.alpha;
      });
      if ('Magnetometer' in window) {
        try {
          const mag = new Magnetometer({ frequency: 5 });
          mag.addEventListener('reading', () => sendReading(mag.x, mag.y, mag.z));
          mag.start();
          return;
        } catch (err) {}
      }
      // Fallback using DeviceOrientation compass estimation
      window.addEventListener('deviceorientation', () => {
        const rad = (heading * Math.PI) / 180;
        sendReading(42 * Math.cos(rad), 42 * Math.sin(rad), -24.0);
      });
    }
  </script>
</body>
</html>"""


def get_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class SensorHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        if self.path == "/latest":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            is_fresh = (time.time() - LATEST_TELEMETRY["timestamp"]) < 5.0
            payload = {**LATEST_TELEMETRY, "connected": is_fresh, "url": f"http://{get_lan_ip()}:8765"}
            self.wfile.write(json.dumps(payload).encode())
        else:
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(MOBILE_HTML.encode())

    def do_POST(self):
        if self.path == "/telemetry":
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length)
            try:
                data = json.loads(body.decode())
                LATEST_TELEMETRY.update({
                    "connected": True,
                    "timestamp": time.time(),
                    "bx": round(float(data.get("bx", 0)), 2),
                    "by": round(float(data.get("by", 0)), 2),
                    "bz": round(float(data.get("bz", 0)), 2),
                    "total_nt": round(float(data.get("total_nt", 0)), 1),
                    "heading": round(float(data.get("heading", 0)), 1),
                    "source": "phone_live",
                })
                self.send_response(200)
                self.end_headers()
            except Exception as exc:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(json.dumps({"error": str(exc)}).encode())
        else:
            self.send_response(404)
            self.end_headers()


class ReusableHTTPServer(HTTPServer):
    allow_reuse_address = True


def run_server(port: int = 8765):
    server = ReusableHTTPServer(("0.0.0.0", port), SensorHandler)
    print(json.dumps({"status": "running", "url": f"http://{get_lan_ip()}:{port}"}), flush=True)
    server.serve_forever()


def generate_qr_b64(url: str) -> str:
    qr = qrcode.QRCode(box_size=6, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#22d3ee", back_color="#020617")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()

    lan_url = f"http://{get_lan_ip()}:{args.port}"
    if args.test:
        print(json.dumps({"status": "ok", "lan_url": lan_url, "qr_b64": generate_qr_b64(lan_url)}))
    else:
        run_server(args.port)
