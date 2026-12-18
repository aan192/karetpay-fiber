#!/usr/bin/env python3
"""Open a Fiber testnet channel petani -> KaretPay and pay 3 product
invoices (1 / 2 / 5 CKB testnet). Writes evidence/payment-proof.json and
evidence/payment-log.txt. Requires both fnn nodes already running
(see README). No private keys are read or printed."""
import json, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
N1, N2 = "http://127.0.0.1:8227", "http://127.0.0.1:8237"
PRODUCTS = [("harga", 1), ("pembeli", 2), ("konsultasi", 5)]
log_lines = []

def log(msg):
    line = f"[{datetime.now(timezone.utc).isoformat()}] {msg}"
    print(line, flush=True); log_lines.append(line)

def rpc(url, method, params=None):
    body = json.dumps({"id": "karetpay", "jsonrpc": "2.0",
                       "method": method, "params": params or []}).encode()
    req = urllib.request.Request(url, data=body,
                                 headers={"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=60) as r:
        out = json.loads(r.read())
    if "error" in out:
        raise RuntimeError(f"{method} @ {url}: {out['error']}")
    return out["result"]

def channels(url):
    return rpc(url, "list_channels", [{}]).get("channels", [])

def main():
    n1 = rpc(N1, "node_info"); n2 = rpc(N2, "node_info")
    log(f"node1-petani  fnn {n1['version']} pubkey={n1['pubkey']}")
    log(f"node2-karetpay fnn {n2['version']} pubkey={n2['pubkey']}")
    log(f"chain_hash={n1['chain_hash']} (CKB testnet)")

    rpc(N1, "connect_peer", [{"pubkey": n2["pubkey"],
                              "address": "/ip4/127.0.0.1/tcp/8238",
                              "save": False}])
    log("connect_peer petani -> karetpay ok")
    time.sleep(2)

    ch = channels(N1)
    if not ch:
        temp = rpc(N1, "open_channel", [{"pubkey": n2["pubkey"],
                                          "funding_amount": hex(500 * 100_000_000),
                                          "public": True}])
        log(f"open_channel 500 CKB testnet -> {temp}")
    else:
        log(f"channel already exists: {ch[0]['channel_id']}")

    deadline = time.time() + 3600
    while True:
        ch = channels(N1)
        if ch:
            st = ch[0]["state"]["state_name"]
            log(f"channel {ch[0]['channel_id']} state={st} "
                f"local={int(ch[0]['local_balance'],16)/1e8} CKB "
                f"remote={int(ch[0]['remote_balance'],16)/1e8} CKB")
            if st == "ChannelReady":
                break
        if time.time() > deadline:
            raise SystemExit("channel not ready in 15 minutes")
        time.sleep(15)

    proof = {
        "network": "CKB testnet (Pudge) via Fiber Network fnn v0.10.1",
        "chain_hash": n1["chain_hash"],
        "node1_petani": {"pubkey": n1["pubkey"],
                         "address": (ROOT/".nodes/node1-petani/address.txt").read_text().strip()},
        "node2_karetpay": {"pubkey": n2["pubkey"],
                           "address": (ROOT/".nodes/node2-karetpay/address.txt").read_text().strip()},
        "channel": {"channel_id": ch[0]["channel_id"],
                    "funding_ckb": 500,
                    "state_before_payments": ch[0]["state"]["state_name"]},
        "payments": [],
    }

    for product, ckb in PRODUCTS:
        inv = rpc(N2, "new_invoice", [{
            "amount": hex(ckb * 100_000_000), "currency": "Fibt",
            "description": f"KaretPay: {product} ({ckb} CKB testnet)",
            "expiry": hex(3600)}])
        log(f"invoice {product} {ckb} CKB: {inv['invoice_address']}")
        t0 = time.time()
        pay = rpc(N1, "send_payment", [{"invoice": inv["invoice_address"]}])
        h = pay["payment_hash"]
        while pay["status"] not in ("Success", "Failed"):
            time.sleep(0.5)
            pay = rpc(N1, "get_payment", [{"payment_hash": h}])
        elapsed = round((time.time() - t0) * 1000)
        log(f"  send_payment status={pay['status']} fee={pay.get('fee')} "
            f"elapsed_ms={elapsed}")
        if pay["status"] != "Success":
            raise SystemExit(f"payment failed: {pay}")
        proof["payments"].append({
            "product": product, "amount_ckb": ckb,
            "invoice_address": inv["invoice_address"],
            "payment_hash": h, "status": pay["status"],
            "fee_shannons": int(pay.get("fee", "0x0"), 16),
            "elapsed_ms": elapsed,
            "created_at": datetime.now(timezone.utc).isoformat(),
        })

    ch1, ch2 = channels(N1)[0], channels(N2)[0]
    proof["channel"]["local_balance_ckb_after"] = int(ch1["local_balance"], 16) / 1e8
    proof["channel"]["remote_balance_ckb_after"] = int(ch1["remote_balance"], 16) / 1e8
    log(f"after: petani local={proof['channel']['local_balance_ckb_after']} CKB "
        f"karetpay local={int(ch2['local_balance'],16)/1e8} CKB")

    (ROOT / "evidence").mkdir(exist_ok=True)
    (ROOT / "evidence/payment-proof.json").write_text(json.dumps(proof, indent=2))
    (ROOT / "demo/evidence.json").write_text(json.dumps(proof, indent=2))
    (ROOT / "evidence/payment-log.txt").write_text("\n".join(log_lines) + "\n")
    log("proof written to evidence/payment-proof.json")

if __name__ == "__main__":
    main()
