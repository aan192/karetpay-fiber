#!/usr/bin/env python3
"""Local relay: fnn -> http://127.0.0.1:8118 -> https://testnet.ckbapp.dev/

Needed in this sandbox because fnn's HTTP client cannot traverse the
egress proxy, and proxied upstream latency (~3-5s) exceeds fnn's ~4s
RPC timeout. Read requests therefore use stale-while-revalidate
caching: a cached answer returns instantly while a background thread
refreshes it. send_transaction is never cached and always synchronous.
Testnet only.
"""
import os, threading, time
import requests
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UPSTREAM = os.environ.get("CKB_TESTNET_RPC", "https://testnet.ckbapp.dev/")
_local = threading.local()
_cache = {}          # body -> (timestamp, data)
_refreshing = set()
_guard = threading.Lock()

def session():
    if not hasattr(_local, "s"):
        s = requests.Session()
        s.headers.update({"Content-Type": "application/json",
                          "User-Agent": "curl/8.5.0"})
        _local.s = s
    return _local.s

def fetch(body):
    r = session().post(UPSTREAM, data=body, timeout=25)
    return r.content, r.status_code

def refresh(body):
    try:
        data, code = fetch(body)
        if code == 200:
            with _guard:
                _cache[body] = (time.time(), data)
    except Exception:
        _local.s = requests.Session()
    finally:
        with _guard:
            _refreshing.discard(body)

class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if b"send_transaction" in body:
            try:
                data, code = fetch(body)
            except Exception as e:
                data, code = f'{{"error":"relay: {e}"}}'.encode(), 502
        else:
            with _guard:
                hit = _cache.get(body)
                stale = hit and time.time() - hit[0] > 3
                if stale and body not in _refreshing:
                    _refreshing.add(body)
                    threading.Thread(target=refresh, args=(body,),
                                     daemon=True).start()
            if hit:
                data, code = hit[1], 200
            else:
                try:
                    data, code = fetch(body)
                    if code == 200:
                        with _guard:
                            _cache[body] = (time.time(), data)
                except Exception as e:
                    data, code = f'{{"error":"relay: {e}"}}'.encode(), 502
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers(); self.wfile.write(data)

if __name__ == "__main__":
    print(f"relay 127.0.0.1:8118 -> {UPSTREAM}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", 8118), H).serve_forever()
