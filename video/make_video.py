#!/usr/bin/env python3
"""Render video/karetpay-demo.mp4: narrated-text slideshow (ffmpeg).
Reads evidence/payment-proof.json if present for the proof slide."""
import json, subprocess, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "video" / "slides"
OUT.mkdir(exist_ok=True)
W, H = 1280, 720
BG, FG, MUT, ACC = (13, 21, 18), (232, 242, 234), (157, 184, 166), (55, 201, 120)
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FM = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"

proof = None
pf = ROOT / "evidence/payment-proof.json"
if pf.exists():
    proof = json.loads(pf.read_text())

slides = [
    ("KaretPay", "Bayar per laporan harga karet\nvia Fiber Network (CKB)", 8),
    ("Masalahnya", "Petani menjual bokar tanpa tahu harga hari ini.\n"
     "Selisih pabrik vs tengkulak bisa >Rp1.000/kg.\n"
     "Langganan bulanan tidak cocok untuk info sesekali.", 10),
    ("Solusinya: bayar per pakai", "Laporan Harga Bokar — 1 CKB\n"
     "Peta Pembeli Terdekat — 2 CKB\n"
     "Konsultasi Penyuluh — 5 CKB per menit\n(testnet pada demo ini)", 10),
    ("Demo: buat invoice", "Node KaretPay (fnn v0.10.1) membuat\n"
     "invoice Fiber fibt1... untuk 1 CKB.\n"
     "Petani melihat harga sebelum membayar.", 10),
    ("Demo: bayar lewat channel", "Node petani membayar invoice lewat\n"
     "payment channel Fiber di CKB testnet.\n"
     "Off-chain, detik, tanpa minimum fee gateway.", 10),
]
if proof:
    p = proof["payments"][0]
    slides.append(("Bukti pembayaran testnet",
                   f"status: {p['status']}   fee: {p['fee_shannons']} shannon\n"
                   f"payment_hash:\n{p['payment_hash']}\n"
                   f"channel:\n{proof['channel']['channel_id']}", 12))
slides += [
    ("Laporan terbuka", "Harga bokar pengepul vs gerbang pabrik\n"
     "langsung tampil setelah pembayaran Success.\n"
     "Konsultasi: invoice baru tiap menit.", 10),
    ("Kenapa Fiber?", "Micropayment yang benar-benar mikro:\n"
     "channel dibuka sekali, tiap laporan dibayar\n"
     "instan, setel ke CKB kapan saja.\n\nKaretPay — use case Fiber untuk petani Indonesia.", 10),
]

def wrap(draw, text, font, maxw):
    lines = []
    for para in text.split("\n"):
        if not para:
            lines.append(""); continue
        cur = ""
        for word in para.split():
            t = f"{cur} {word}".strip()
            if draw.textlength(t, font=font) <= maxw or not cur:
                cur = t
            else:
                lines.append(cur); cur = word
        lines.append(cur)
    return lines

paths = []
for i, (title, body, dur) in enumerate(slides):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 10], fill=ACC)
    tf = ImageFont.truetype(FB, 54)
    mono = "payment_hash" in body
    bf = ImageFont.truetype(FM if mono else FR, 30 if mono else 34)
    d.text((70, 90), title, font=tf, fill=ACC)
    y = 210
    for line in wrap(d, body, bf, W - 140):
        d.text((70, y), line, font=bf, fill=FG); y += 52
    d.text((70, H - 60), "KaretPay · Fiber Network · CKB testnet (demo, bukan uang asli)",
           font=ImageFont.truetype(FR, 22), fill=MUT)
    p = OUT / f"slide{i:02d}.png"
    img.save(p); paths.append((p, dur))

concat = ROOT / "video" / "concat.txt"
concat.write_text("".join(f"file '{p}'\nduration {dur}\n" for p, dur in paths)
                  + f"file '{paths[-1][0]}'\n")
subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat),
                "-vf", "fps=30,format=yuv420p", "-c:v", "libx264",
                "-preset", "medium", "-crf", "20",
                str(ROOT / "video/karetpay-demo.mp4")],
               check=True, capture_output=True)
print("video/karetpay-demo.mp4 written")
