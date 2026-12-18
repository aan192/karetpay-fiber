#!/usr/bin/env python3
"""KaretPay demo server (stdlib only).

Serves demo/index.html and bridges the browser to two local fnn v0.10.1
nodes over JSON-RPC:
  node1-petani   http://127.0.0.1:8227  (payer)
  node2-karetpay http://127.0.0.1:8237  (merchant: creates invoices)

Run:  python3 demo/server.py   ->  http://127.0.0.1:8787
No keys ever leave the fnn processes; this server only calls their RPC.
"""
import json, os, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

NODE1 = os.environ.get("FNN_PETANI_RPC", "http://127.0.0.1:8227")
NODE2 = os.environ.get("FNN_KARETPAY_RPC", "http://127.0.0.1:8237")
PRODUCTS = {"harga": 1, "pembeli": 2, "konsultasi": 5}  # CKB testnet
HERE = Path(__file__).resolve().parent

def rpc(url, method, params=None):
    body = json.dumps({"id": "karetpay", "jsonrpc": "2.0",
                       "method": method, "params": params or []}).encode()
    req = urllib.request.Request(url, data=body,
                                 headers={"Content-Type": "application/json"})
    # never route loopback RPC through a proxy
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=30) as r:
        out = json.loads(r.read())
    if "error" in out:
        raise RuntimeError(f"{method}: {out['error']}")
    return out["result"]

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send_json(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            b = (HERE / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers(); self.wfile.write(b)
        elif self.path == "/evidence.json":
            f = HERE / "evidence.json"
            if f.exists(): self.send_json(json.loads(f.read_text()))
            else: self.send_json({"error": "no evidence yet"}, 404)
        elif self.path == "/api/status":
            try:
                n1 = rpc(NODE1, "node_info"); n2 = rpc(NODE2, "node_info")
                ch = rpc(NODE1, "list_channels", [{}]).get("channels", [])
                state = ch[0]["state"]["state_name"] if ch else "no channel"
                self.send_json({"node1": n1["pubkey"], "node2": n2["pubkey"],
                                "channel_state": state,
                                "channels": len(ch)})
            except Exception as e:
                self.send_json({"error": str(e)}, 503)
        else:
            self.send_json({"error": "not found"}, 404)

    def do_POST(self):
        try:
            req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/api/invoice":
                ckb = PRODUCTS[req["product"]]
                inv = rpc(NODE2, "new_invoice", [{
                    "amount": hex(ckb * 100_000_000), "currency": "Fibt",
                    "description": f"KaretPay: {req['product']} ({ckb} CKB testnet)",
                    "expiry": hex(3600)}])
                self.send_json(inv)
            elif self.path == "/api/pay":
                t0 = time.time()
                pay = rpc(NODE1, "send_payment", [{"invoice": req["invoice"]}])
                h = pay["payment_hash"]
                for _ in range(60):
                    if pay["status"] in ("Success", "Failed"): break
                    time.sleep(0.5)
                    pay = rpc(NODE1, "get_payment", [{"payment_hash": h}])
                pay["elapsed_ms"] = round((time.time() - t0) * 1000)
                pay["fee"] = pay.get("fee", "0x0")
                self.send_json(pay)
            else:
                self.send_json({"error": "not found"}, 404)
        except Exception as e:
            self.send_json({"error": str(e)}, 500)

if __name__ == "__main__":
    print("KaretPay demo: http://127.0.0.1:8787")
    ThreadingHTTPServer(("127.0.0.1", 8787), H).serve_forever()
