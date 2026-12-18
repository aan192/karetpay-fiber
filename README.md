# 🌿 KaretPay — Bayar per Laporan Harga Karet via Fiber Network

**Show Me the Use Case: Fiber Network Product Hackathon** · pool $20.000 ·
tutup 18 Des 2026 23:59 UTC (19 Des 06:59 WIB)

KaretPay menjual informasi pertanian **per laporan**, bukan langganan:
laporan harga bokar hari ini (1 CKB), peta pembeli terdekat (2 CKB), dan
konsultasi penyuluh per menit (5 CKB/menit) — dibayar dengan micropayment
**Fiber Network** di atas CKB. Demo ini berjalan nyata di **CKB testnet
(Pudge)** dengan dua node **fnn v0.10.1**: node petani membayar invoice
`fibt1…` dari node KaretPay lewat payment channel, lalu laporan terbuka.

> Semua angka CKB di repo ini adalah **testnet** tanpa nilai uang.
> Isi laporan adalah contoh ilustrasi, bukan data harga pasar langsung.

## Masalah & target pengguna

Petani karet rakyat di Lampung (dan sentra karet lain di Indonesia) menjual
bokar ke tengkulak/pengepul dengan informasi harga yang timpang. Selisih
harga gerbang pabrik vs tengkulak bisa >Rp1.000/kg — untuk 100 kg itu
>Rp100.000, jauh lebih besar dari harga satu laporan. Tetapi:

- **Langganan bulanan** tidak cocok: petani butuh harga hanya saat panen/jual.
- **Transfer on-chain per laporan** tidak masuk akal untuk pembayaran receh:
  fee + waktu konfirmasi melebihi nilai laporannya.
- **Kartu kredit / payment gateway** mensyaratkan akun, KYC, dan minimum fee
  yang membunuh micropayment.

Target: petani karet rakyat bermodal HP Android murah, penyuluh/agen
informasi lokal sebagai penjual laporan & konsultasi, koperasi tani sebagai
aggregator pembeli.

## Cara Fiber dipakai (bukan tempelan)

1. Channel dibuka sekali antara node petani dan node KaretPay
   (`open_channel`, funding 500 CKB testnet) dan disetel ke CKB L1.
2. Tiap produk = satu invoice Fiber dari node KaretPay
   (`new_invoice`, currency `Fibt`, deskripsi produk).
3. Node petani membayar invoice (`send_payment`), status dipoll sampai
   `Success` (`get_payment`); UI hanya membuka laporan setelah `Success`.
4. Konsultasi per menit = invoice baru tiap menit; petani berhenti kapan
   saja dan hanya membayar menit yang dipakai — pola streaming payment
   yang memang jadi kekuatan payment channel.
5. Saldo channel dapat ditutup kooperatif dan disetel on-chain kapan saja.

Bukti pembayaran testnet asli (invoice address, payment hash, channel id,
fee, log RPC): [`evidence/payment-proof.json`](evidence/payment-proof.json)
dan [`evidence/payment-log.txt`](evidence/payment-log.txt).

## Menjalankan demo

### Mode hosted statis (tanpa node)
Buka `demo/index.html` di host statis mana pun (GitHub Pages, dsb.) bersama
`demo/evidence.json`. Tombol bayar memutar bukti pembayaran testnet asli
yang terekam. Ini file yang siap di-deploy apa adanya.

### Mode live (dua node fnn lokal)
```bash
# 1. Unduh fnn v0.10.1 portable (x86_64 Linux) ke .tools/ lalu ekstrak
mkdir -p .tools && cd .tools
curl -LO https://github.com/nervosnetwork/fiber/releases/download/v0.10.1/fnn_v0.10.1-x86_64-linux-portable.tar.gz
tar -xzf fnn_v0.10.1-x86_64-linux-portable.tar.gz && cd ..

# 2. Buat kunci testnet dua node (alamat publik dicetak, kunci tidak)
python3 scripts/setup_nodes.py
# 3. Minta CKB testnet ke kedua alamat: https://faucet.nervos.org
#    (10.000 CKB per alamat cukup; channel butuh 500 + cadangan)

# 4. Jalankan relay RPC lokal (hanya perlu di sandbox berproxy; di mesin
#    normal arahkan rpc_url config ke https://testnet.ckbapp.dev/)
python3 scripts/ckb_rpc_relay.py &

# 5. Jalankan dua node (password bebas, konsisten tiap restart)
for n in node1-petani node2-karetpay; do
  (cd .nodes/$n && FIBER_SECRET_KEY_PASSWORD='<password-kamu>' \
     NO_PROXY=localhost,127.0.0.1 ./fnn -c config.yml -d . &)
done

# 6. Buka channel + bayar 3 invoice produk, tulis bukti
python3 scripts/run_payment.py

# 7. UI demo live
python3 demo/server.py   # http://127.0.0.1:8787
```

Catatan sandbox: di lingkungan kami fnn tidak bisa menembus egress proxy
dan faucet menolak format alamat pendek, jadi (a) alamat memakai format
penuh `ckt1qzda…`, (b) RPC CKB dilewatkan relay lokal
`scripts/ckb_rpc_relay.py`. Keduanya terdokumentasi di skrip.

## Struktur repo

```
demo/index.html        UI produk (statis, siap hosting)
demo/server.py         server demo lokal -> RPC dua node fnn
demo/evidence.json     salinan bukti untuk mode statis
scripts/setup_nodes.py buat kunci+config dua node testnet
scripts/run_payment.py channel + 3 pembayaran + tulis bukti
scripts/ckb_rpc_relay.py relay RPC CKB testnet (sandbox)
evidence/              payment-proof.json + payment-log.txt
video/                 skrip + video demo
```

## Model bisnis & roadmap

- **Pendapatan**: margin per laporan (mis. harga jual setara Rp1.000–2.000,
  penyuluh/agen menerima mayoritasnya), komisi konsultasi per menit.
- **Kenapa bisa murah**: biaya marginal pembayaran Fiber mendekati nol;
  tidak ada minimum fee gateway.
- **Roadmap**:
  1. Data harga nyata dari jaringan pengepul/pabrik + verifikasi silang.
  2. Wallet petani di HP (fiber-js/WASM) + LSP agar petani tidak perlu
     mengelola channel/liquiditas sendiri.
  3. Stablecoin UDT di Fiber (mis. RUSD yang sudah di-whitelist config
     testnet) agar harga laporan stabil dalam rupiah-equivalent.
  4. Mainnet setelah audit keamanan & kemitraan koperasi; kepatuhan
     pembayaran Indonesia (e-money/QRIS on-ramp) sebagai jalur masuk dana.
- **Risiko jujur**: adopsi wallet kripto oleh petani adalah hambatan
  terbesar; likuiditas channel & UX kunci harus disembunyikan total
  (custodial-lite/LSP) sebelum layak jual. Demo ini membuktikan rel
  pembayarannya, bukan traksi pasar.

## Keamanan

Kunci testnet dibuat lokal, mode file 600, tidak pernah dicetak/di-commit
(`.nodes/` dan `.tools/` di-gitignore). Tidak ada dana mainnet, tidak ada
fee mainnet, tidak ada posting X dalam pengerjaan ini.
