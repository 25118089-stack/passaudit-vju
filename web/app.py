import json, sys, pathlib
from http.server import BaseHTTPRequestHandler, HTTPServer
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from core.counting import entropy
from core.advanced import Policy, patterns

KEYS = ["lower", "upper", "digit", "symbol"]

def handle(path, d):
    if path == "/api/patterns":
        return patterns()
    req = sorted({KEYS.index(k) for k in d["required"]})
    lo, hi = int(d["min"]), int(d["max"])
    p = Policy(req, int(d["r"]), str(d["ban"]))
    if path == "/api/sample":
        return {"password": p.sample(lo, hi)}
    speed = int(d["speed"])
    if speed <= 0:
        raise ValueError("Tốc độ thử phải dương")
    n = p.count(lo, hi)
    return {"count": str(n), "entropy": entropy(n), "seconds": n / (2 * speed)}

class H(BaseHTTPRequestHandler):
    def send(self, code, body, kind):
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != "/":
            return self.send(404, b"Not found", "text/plain")
        self.send(200, pathlib.Path(__file__).with_name("index.html").read_bytes(), "text/html")

    def do_POST(self):
        if self.path not in ("/api/count", "/api/sample", "/api/patterns"):
            return self.send(404, b"Not found", "text/plain")
        try:
            size = int(self.headers["Content-Length"])
            if not 0 < size <= 10000:
                raise ValueError("Yêu cầu không hợp lệ")
            code, out = 200, handle(self.path, json.loads(self.rfile.read(size)))
        except (ValueError, KeyError, TypeError) as e:
            code, out = 400, {"error": str(e)}
        self.send(code, json.dumps(out).encode(), "application/json")

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"Mở http://127.0.0.1:{port}")
    HTTPServer(("127.0.0.1", port), H).serve_forever()
