# PRIORA

Aplikasi pendukung verifikasi usulan Musrenbang Kota Tegal. Backend FastAPI, SQLModel, SQLAlchemy 2 dan PostgreSQL melalui Psycopg3. Frontend Vue 3, Pinia, Vue Router, Vite. Bahasa antarmuka Indonesia dengan desain Executive Dashboard.

## Menjalankan

Python 3.11+ dan Node.js 20.19+ atau 22.12+ diperlukan. PostgreSQL harus tersedia dan database tujuan sudah dibuat.

Terminal backend:

```bash
cd BackEnd
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# Untuk instalasi baru: salin .env.example ke .env dan isi konfigurasi.
# Jangan timpa .env yang sudah ada.
python -m app.cli init-db
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Terminal frontend:

```bash
cd FrontEnd
npm ci
npm run dev
```

Buka http://127.0.0.1:5173. Login memakai `FIRST_SUPERUSER` dan `FIRST_SUPERUSER_PASSWORD` pada `BackEnd/.env`. API docs: http://127.0.0.1:8000/docs. `SECRET_KEY` wajib berupa nilai acak minimal 32 karakter. Untuk membuat nilai baru: `python -c 'import secrets; print(secrets.token_urlsafe(48))'`.

Vite meneruskan `/api` ke port 8000. Untuk backend lain gunakan `API_PROXY_TARGET`. Frontend tidak menerima kredensial database. `DATABASE_URL`, bila diisi, mengesampingkan konfigurasi `POSTGRES_*`. Default tetap PostgreSQL/Psycopg3; SQLite hanya digunakan secara eksplisit untuk tes.

## Fitur

- Dashboard jumlah usulan, distribusi kecamatan, komposisi kategori, antrean verifikasi, dan aktivitas terbaru.
- Daftar usulan dengan pencarian, filter kategori/wilayah/OPD/status, pengurutan skor dan pagination server.
- Verifikasi kelengkapan, kelayakan, OPD, kategori, biaya, penerima manfaat, dasar penilaian dan hasil pembahasan.
- Menu **Pengaturan → Kriteria** untuk admin: tambah kriteria, edit nama/panduan/bobot, dan simpan satu konfigurasi per tahun anggaran. Bobot positif dengan maksimal dua desimal; total wajib tepat 100%. Nama dan kode harus unik. Kode kriteria lama tidak dapat diganti atau dihapus.
- Skor deterministik 0–100 menggunakan kriteria aktif: Σ(nilai 0–5 ÷ 5 × bobot). Nilai awal: urgensi 30%, manfaat 25%, kesenjangan 20%, keselarasan 15%, keberlanjutan 10%. **Bobot awal adalah simulasi internal, bukan ketentuan resmi.**
- Perubahan kriteria menghitung ulang penilaian tahun terkait secara atomik. Nilai kriteria lama dipertahankan. Kriteria baru yang belum dinilai membuat skor kosong; status Direkomendasikan kembali menjadi Belum dibahas. Perubahan skor/status, konfigurasi sebelum/sesudah, versi, aktor, dan alasan tercatat.
- Formulir penilaian membaca kriteria dari backend. Versi konfigurasi dan versi usulan mencegah penyimpanan dengan bobot lama setelah pengaturan berubah. Skor daftar, pengurutan, dan CSV ikut diperbarui.
- Rekomendasi mensyaratkan data lengkap, layak, OPD terisi, serta seluruh skor kriteria aktif. Pemberian skor memerlukan dasar penilaian. Keputusan resmi tetap di luar aplikasi.
- Audit sebelum/sesudah, waktu UTC (ditampilkan WIB), aktor, alasan; penguncian baris PostgreSQL dan nomor versi untuk mencegah perubahan tertimpa.
- Calon duplikasi berdasarkan kesamaan uraian dan alamat dalam kelurahan/tahun yang sama. Kamus berbeda ditandai sebagai keterkaitan, tidak otomatis digabung atau dihapus.
- Ekspor CSV mengikuti filter, UTF-8 BOM dan perlindungan formula spreadsheet.
- Penyusunan Pagu: matriks ringkasan dengan filter kelompok belanja dan pencarian OPD; halaman rincian tiap OPD dengan ringkasan pagu, filter kategori, pencarian keyword, pagination, dan CRUD rincian.
- Pendapatan dan Pokir tetap halaman kosong yang disiapkan untuk tahap berikutnya.

## Database dan data contoh Pagu OPD

Jalankan `python -m app.cli init-db` dari `BackEnd` untuk membuat tabel aplikasi yang belum ada dan menambahkan kolom Penyusunan Pagu, termasuk skor kriteria prioritas, pada instalasi lama. `python -m app.cli seed-pagu` mengisi tabel Pagu OPD yang masih kosong dari data lembar `pagu.xlsx` untuk TA 2027. Perintah seed tidak menimpa tabel yang sudah berisi data. Konfigurasi kriteria awal per tahun dibuat saat pertama diakses tanpa menimpa pengaturan yang sudah ada.

## Data dan batas tahap awal

Data usulan dikelola di database aplikasi. Informasi yang belum diverifikasi tetap ditandai belum dinilai. Tidak ada pagu, tren, atau penilaian fiktif.

Tahap ini menggunakan satu akun admin (`FIRST_SUPERUSER`) dari konfigurasi dengan sesi bertanda tangan berlaku 8 jam. Login memiliki pembatasan percobaan per IP dalam satu proses. Belum mencakup akun/otorisasi per OPD, persetujuan berjenjang RT–RW–kelurahan–kecamatan, unggah lampiran bukti, integrasi SIPD, AI/forecasting, geospasial, atau optimasi pagu. Alasan dan bukti saat ini berupa teks/referensi dokumen.

`init-db` membuat tabel yang belum ada; tidak menghapus data dan bukan sistem migrasi skema. Perubahan skema berikutnya perlu migrasi terkelola. Untuk deployment, sajikan `FrontEnd/dist` dengan fallback SPA, proxy `/api` ke backend, HTTPS, rahasia yang sesuai lingkungan, dan database dengan hak akses terbatas. Multi-petugas/produksi memerlukan akun individual, otorisasi, backup, migrasi, dan rate limiter bersama.

## Verifikasi

```bash
cd BackEnd
python -m unittest discover -s tests -v
cd ../FrontEnd
npm run build
```

Pengujian API memakai database SQLite sementara; tidak mengubah PostgreSQL. Pengujian browser menggunakan server dan kredensial khusus tes:

```bash
# Terminal 1 — dari BackEnd
PYTHONPATH=. python tests/serve_e2e.py
# Terminal 2 — dari FrontEnd
API_PROXY_TARGET=http://127.0.0.1:8001 npm run dev -- --port 5174 --strictPort
# Terminal 3 — dari FrontEnd
npm run test:e2e
```

Playwright memakai Google Chrome lokal (`/usr/bin/google-chrome`); atur `CHROME_PATH` jika berbeda. Screenshot tes disimpan di `/tmp/priora-dashboard-desktop.png` dan `/tmp/priora-dashboard-mobile.png`.

## Struktur

- `BackEnd/app`: konfigurasi, model, autentikasi, API dan CLI.
- `BackEnd/tests`: tes API dan server browser terisolasi.
- `FrontEnd/src/views`: dashboard, daftar usulan, detail verifikasi, placeholder.
- `FrontEnd/src/stores`: sesi dan data bersama menggunakan Pinia.
- `design-system/priora/MASTER.md`: keputusan visual berdasarkan skill ui-ux-pro-max.

Referensi implementasi: [SQLModel sessions](https://sqlmodel.tiangolo.com/tutorial/fastapi/session-with-dependency/), [SQLAlchemy Psycopg3](https://docs.sqlalchemy.org/en/20/dialects/postgresql.html#module-sqlalchemy.dialects.postgresql.psycopg), [Pinia stores](https://pinia.vuejs.org/core-concepts/).
