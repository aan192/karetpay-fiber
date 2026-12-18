#!/usr/bin/env python3
"""Generate two throwaway CKB *testnet* keys for local fnn nodes and print
only their public testnet addresses / lock args. Private keys are written
to <node>/ckb/key with mode 600 and are never printed.

Address derivation (CKB default secp256k1/blake160 lock, short format):
  lock_arg = blake2b-256(person=b"ckb-default-hash", compressed_pubkey)[:20]
  payload  = 0x01 || 0x00 (code-hash index of default lock) || lock_arg
  address  = bech32m(hrp="ckt", payload)
"""
import hashlib, os, secrets, shutil, stat, sys
from pathlib import Path

# --- secp256k1 (pure python, key generation only) ---
P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
G = (0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
     0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)

def _add(a, b):
    if a is None: return b
    if b is None: return a
    x1, y1 = a; x2, y2 = b
    if x1 == x2 and (y1 + y2) % P == 0: return None
    lam = ((3 * x1 * x1) * pow(2 * y1, -1, P)) % P if a == b else ((y2 - y1) * pow(x2 - x1, -1, P)) % P
    x3 = (lam * lam - x1 - x2) % P
    return x3, (lam * (x1 - x3) - y1) % P

def pubkey_compressed(priv: int) -> bytes:
    r, add = None, G
    k = priv
    while k:
        if k & 1: r = _add(r, add)
        add = _add(add, add); k >>= 1
    x, y = r
    return bytes([0x02 | (y & 1)]) + x.to_bytes(32, "big")

# --- bech32m (BIP-350) ---
CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
def _polymod(values):
    chk, gen = 1, [0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3]
    for v in values:
        b = chk >> 25
        chk = ((chk & 0x1ffffff) << 5) ^ v
        for i in range(5):
            if (b >> i) & 1: chk ^= gen[i]
    return chk

def bech32m(hrp: str, payload: bytes) -> str:
    data, acc, bits = [], 0, 0
    for byte in payload:  # 8 -> 5 bit conversion
        acc = (acc << 8) | byte; bits += 8
        while bits >= 5:
            bits -= 5; data.append((acc >> bits) & 31)
    if bits: data.append((acc << (5 - bits)) & 31)
    hrp_exp = [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp]
    const = _polymod(hrp_exp + data + [0] * 6) ^ 0x2bc830a3  # bech32m constant
    checksum = [(const >> 5 * (5 - i)) & 31 for i in range(6)]
    return hrp + "1" + "".join(CHARSET[d] for d in data + checksum)

DEFAULT_LOCK_CODE_HASH = bytes.fromhex(
    "9bd7e06f3ecf4be0f2fcd2188b23f1b9fcc88e5d4b65a8637b17723bbda3cce8")

def address_of(priv: int):
    lock_arg = hashlib.blake2b(pubkey_compressed(priv), digest_size=32,
                               person=b"ckb-default-hash").digest()[:20]
    # Full address format (0x00 || code_hash || hash_type=type || args);
    # the Pudge faucet rejects the short 0x01 format with HTTP 500.
    payload = b"\x00" + DEFAULT_LOCK_CODE_HASH + b"\x01" + lock_arg
    return bech32m("ckt", payload), lock_arg.hex()

def main():
    root = Path(__file__).resolve().parent.parent
    tools = root / ".tools"
    nodes = root / ".nodes"
    for name, rpc, p2p in [("node1-petani", 8227, 8228), ("node2-karetpay", 8237, 8238)]:
        d = nodes / name
        (d / "ckb").mkdir(parents=True, exist_ok=True)
        for b in ("fnn", "fnn-cli"):
            shutil.copy2(tools / b, d / b)
        cfg = (tools / "config/testnet/config.yml").read_text()
        cfg = cfg.replace("/ip4/0.0.0.0/tcp/8228", f"/ip4/127.0.0.1/tcp/{p2p}")
        cfg = cfg.replace("127.0.0.1:8227", f"127.0.0.1:{rpc}")
        (d / "config.yml").write_text(cfg)
        keyfile = d / "ckb" / "key"
        if keyfile.exists():
            print(f"{name}: key exists, not regenerated (address unknown without reading it)")
            continue
        priv = secrets.randbelow(N - 1) + 1
        addr, lock_arg = address_of(priv)
        keyfile.write_text(f"{priv:064x}\n")
        os.chmod(keyfile, stat.S_IRUSR | stat.S_IWUSR)
        (d / "address.txt").write_text(addr + "\n")
        (d / "lock_arg.txt").write_text(lock_arg + "\n")
        print(f"{name}: address={addr} lock_arg=0x{lock_arg}")

if __name__ == "__main__":
    main()
