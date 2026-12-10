<div align="center">

<img src="docs/screenshots/01-dashboard.webp" alt="Dashboard streamer MabarQueue" width="100%" />

# Sistem Antrian Mabar VIP

**Antrian streaming yang adil: Fast Track, FIFO, dan empat slot per sesi.**

[![Flask](https://img.shields.io/badge/Flask-3.1-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-d71f00?logo=sqlalchemy&logoColor=white)](https://www.sqlalchemy.org)
[![SQLite](https://img.shields.io/badge/SQLite-3-003b57?logo=sqlite&logoColor=white)](https://sqlite.org)
[![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3-7952b3?logo=bootstrap&logoColor=white)](https://getbootstrap.com)

</div>

---

Antrian mabar yang dikelola lewat chat mudah tertimpa: urutan tidak jelas,
penonton yang sudah membayar sulit dilacak, dan slot sesi sering kelebihan.
Aplikasi ini memindahkan seluruh proses ke satu sistem dengan aturan urutan
yang eksplisit dan bisa diuji.

## Daftar isi

- [Aturan antrian](#aturan-antrian)
- [Fitur](#fitur)
- [Tangkapan layar](#tangkapan-layar)
- [Menjalankan proyek](#menjalankan-proyek)
- [Pengujian](#pengujian)
- [Struktur proyek](#struktur-proyek)
- [Catatan](#catatan)

## Aturan antrian

1. **Prioritas lebih kecil didahulukan.** Fast Track = 1, Reguler = 2.
2. **FIFO sebagai penentu akhir.** Jika prioritas sama, waktu masuk antrean
   yang lebih awal dilayani lebih dulu.
3. **Maksimal empat pemain aktif per sesi.** Status `playing` dan
   `ready_check` dihitung sebagai pemain aktif.
4. **Alur status:** `pending_payment` → `waiting` → `ready_check` → `playing`
   → `finished`. Ada juga `paused`, `skipped`, `cancelled`, dan `expired`.
5. **Dua kali dilewati otomatis di-pause.** Pemain yang tidak merespons ready
   check dikembalikan ke belakang antrean, lalu di-pause setelah dua kali.

Logika ini berada di `algorithms/queue_engine.py`, terpisah dari tampilan,
sehingga bisa diuji tanpa membuka browser.

## Fitur

**Pelanggan**

- Beranda dan pencarian streamer
- Form pemesanan: Reguler atau Fast Track, jumlah match, nama dan nickname
- Simulasi pembayaran dengan QRIS, e-wallet, dan transfer bank
- Halaman pelacakan antrean: posisi, status, dan sisa sesi
- Check-in, jeda, dan lanjut kembali
- Kode booking unik untuk setiap pesanan

**Streamer**

- Registrasi dan login streamer
- Dashboard antrean yang dipisah per status
- Tombol **Next Match** untuk menyelesaikan sesi dan menarik pemain berikutnya
- Lewati pemain yang tidak merespons
- Ubah harga Reguler dan Fast Track
- Mode gelap dan terang

## Tangkapan layar

| Dashboard streamer | Beranda |
| :---: | :---: |
| ![Dashboard](docs/screenshots/01-dashboard.webp) | ![Beranda](docs/screenshots/02-beranda.webp) |

| Form pemesanan | Simulasi pembayaran |
| :---: | :---: |
| ![Order](docs/screenshots/03-form-order.webp) | ![Pembayaran](docs/screenshots/04-pembayaran.webp) |

| Pelacakan antrean | |
| :---: | :---: |
| ![Tracking](docs/screenshots/05-tracking.webp) | |

## Menjalankan proyek

**Prasyarat:** Python 3.10+.

```bash
python -m venv .venv
```

Windows:

```powershell
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Linux/macOS:

```bash
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Buka <http://localhost:5000>.

Database SQLite dibuat otomatis di `instance/mabarqueue.db` saat aplikasi
pertama kali dijalankan. Metode pembayaran awal (QRIS, Dana, OVO, GoPay,
ShopeePay, BCA, BRI, Mandiri) juga di-seed otomatis.

**Langkah demo:**

1. Buka `/streamer/register` dan buat akun streamer.
2. Login di `/streamer/login`.
3. Atur harga Reguler dan Fast Track.
4. Buka beranda, pilih streamer, lalu isi form pemesanan.
5. Selesaikan simulasi pembayaran dan lihat pelacakan antrean.
6. Kembali ke dashboard streamer untuk memanggil pemain berikutnya.

## Pengujian

`test_queue.py` menguji aturan prioritas, FIFO, kapasitas empat slot, dan
perubahan status memakai SQLite in-memory:

```bash
python -m unittest test_queue.py
```

## Struktur proyek

```
app.py                    Inisialisasi Flask, database, dan route utama
config.py                 Konfigurasi dan SECRET_KEY
algorithms/
  queue_engine.py         Aturan antrean: prioritas, FIFO, slot, status
models/
  database_models.py      Streamer, Order, Payment, Match, MatchPlayer
routes/
  streamer.py             Registrasi, login, dashboard, next match, skip
  customer.py             Pemesanan, pembayaran, pelacakan, check-in
templates/                Halaman Jinja2
test_queue.py             Unit test aturan antrean
```

## Catatan

- Pembayaran masih berupa simulasi, belum terhubung payment gateway.
- Tidak ada akun pelanggan. Pelanggan cukup mengisi form dan menyimpan kode
  booking.
- Aplikasi berjalan lokal dengan Flask development server, bukan untuk
  produksi.
- `queue_engine.py` mengimpor `db` dari `app.py`, jadi modul ini harus dijalankan
  di dalam konteks aplikasi Flask.

---

Dibuat oleh **Putra Ari Satria** ·
[Portofolio](https://putraari.vercel.app) ·
[GitHub](https://github.com/putraledger)
