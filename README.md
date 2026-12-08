# Schema Matcher — Kurasi Metadata & Pencocokan Skema Dataset

**Schema Matcher** adalah prototipe aplikasi web berbasis kontrak (*contract-first*) untuk membantu penelaahan, kurasi metadata, dan deteksi kemiripan skema antarberkas lembar kerja Excel (`.xlsx`/`.xls`) sebelum digabungkan ke katalog data terpusat dengan persetujuan manusia (*human-in-the-loop*).

---

## Pilih Mode yang Cocok untuk Laptop Anda

| Mode | Cocok Untuk | Kebutuhan | Alamat Web |
|---|---|---|---|
| **Full Cloud *(Default)*** | **Laptop standar / staf non-GPU** | Docker + *API key* gratis Google AI Studio | `http://localhost:5173` |
| **Hybrid *(GPU Lokal)*** | Laptop ber-GPU dengan **Ollama (`bge-m3`)** | Docker + *API key* Google AI Studio + Ollama lokal | `http://localhost:5173` |
| **Mock *(Tanpa API Key)*** | Uji coba cepat antarmuka tanpa AI & tanpa DB Postgres | Docker saja (tanpa *API key*) | `http://localhost:5174` |

---

## Prasyarat

Anda hanya membutuhkan **2 aplikasi** di laptop:
1. **Git** — [git-scm.com](https://git-scm.com/downloads)
2. **Docker Desktop** (Windows/macOS) atau **Docker Engine + Compose** (Linux) — [docker.com/products/docker-desktop](https://www.docker.com/products/docker-desktop/)

> Tidak perlu menginstal Python, Node.js, maupun PostgreSQL secara manual. Pastikan **Docker Desktop** sudah terbuka dan berstatus **Engine running** sebelum memulai.

---

## Cara Pakai Cepat (4 Langkah Setelah Clone)

### Langkah 1 — Unduh Repositori
Buka **PowerShell** (Windows) atau **Terminal** (macOS/Linux), lalu jalankan satu per satu:

```powershell
git clone https://github.com/Dinars34/schema-matcher.git
cd schema-matcher
```

### Langkah 2 — Buat Kunci API Google AI Studio (Gratis)
1. Buka [aistudio.google.com/apikey](https://aistudio.google.com/apikey) dan masuk dengan akun Google Anda.
2. Klik **Create API key**, pilih proyek (*Create API key in new project* jika belum punya), lalu salin kunci yang diawali `AIza...`.

### Langkah 3 — Isi Konfigurasi `.env`
Salin templat `.env.example` menjadi berkas `.env`:

- **Di Windows PowerShell:**
  ```powershell
  Copy-Item .env.example .env
  ```
- **Di macOS / Linux:**
  ```bash
  cp .env.example .env
  ```

Buka berkas `.env` dengan Notepad atau VS Code, lalu ganti baris `GEMINI_API_KEY` dengan kunci Anda:

```env
GEMINI_API_KEY=AIzaSy...kunci_google_ai_studio_anda...
```

Secara *default*, `.env` sudah memakai **Full Cloud Mode** (`gemma-4-26b-a4b-it` + `gemini-embedding-001`), sehingga **siap jalan di laptop tanpa GPU**.

### Langkah 4 — Jalankan Aplikasi
Jalankan perintah berikut di dalam folder `schema-matcher`:

```powershell
docker compose up -d --build
```

*(Pembangunan awal memakan waktu sekitar 2–4 menit untuk mengunduh *image* Docker. Pemakaian berikutnya hanya hitungan detik.)*

Setelah selesai, buka peramban dan akses:
👉 **`http://localhost:5173`**

---

## Opsi Mode Lain (Mock & Hybrid)

### A. Menjalankan Mode Mock (Tanpa API Key sama sekali)
Cocok jika Anda hanya ingin mencoba antarmuka web dengan skenario simulasi deterministik:

```powershell
docker compose --profile mock up -d --build web-mock api-mock
```

Lalu buka 👉 **`http://localhost:5174`**

### B. Beralih ke Hybrid Mode (Ollama `bge-m3` Lokal + Gemma Cloud)
Jika laptop Anda memiliki GPU memadai dan ingin menghitung vektor *embedding* secara lokal:
1. Di komputer host, pasang Ollama, set environment `OLLAMA_HOST=0.0.0.0` (agar dapat diakses dari kontainer Docker), lalu tarik modelnya:
   ```powershell
   ollama pull bge-m3
   ```
2. Buka `.env`, lalu ubah baris embedding menjadi:
   ```env
   EMBED_PROVIDER=ollama
   EMBED_MODEL=bge-m3
   EMBED_DIM=1024
   OLLAMA_URL=http://host.docker.internal:11434
   ```
3. Jika sebelumnya Anda pernah mengunggah dataset dengan mode `google`, bersihkan dulu katalog lama agar vektor kedua model tidak tercampur (**catatan:** perintah `-v` menghapus data uji lokal di database Docker):
   ```powershell
   docker compose down -v
   docker compose up -d
   ```

---

## Uji Coba Langsung dengan Data Contoh (`demo_files/`)

Folder `demo_files/` berisi **7 berkas Excel sintetis** (bukan data rahasia instansi) yang siap langsung Anda unggah secara berurutan di halaman **Unggah** (`http://localhost:5173`). Rincian lengkap kolom, tahun, serta urutan tindakan tersedia di [demo_files/README.md](demo_files/README.md):

1. **`Prevalensi_Stunting_Provinsi_SSGI_2021-2024.xlsx`** — Mengisi katalog awal (*auto-accepted*).
2. **`Data_Stunting_Provinsi_Lengkap_SSGI_2025.xlsx`** — Pengayaan tahun `2025` + kolom `nama_provinsi` (**`enrichment`**). Klik **Terima**.
3. **`Rekap_Stunting_Prov_SSGI_Final_v2.xlsx`** — Nama berkas berbeda, terdeteksi sebagai duplikat (**`duplicate`**).
4. **`Prevalensi_Stunting_Provinsi_SKI_2023.xlsx`** — Indikator sama dari sumber survei baru (**`new_source`**). Klik **Terima**.
5. **`Data_Stunting_Kabupaten_Kota_SSGI_2024.xlsx`** — Indikator sama pada tingkat wilayah **Kabupaten/Kota** (**`needs_review`**).
6. **`Matriks_Stunting_Provinsi_SSGI_2023-2025.xlsx`** — Menguji ekstraksi skema tabel format matriks tahun (`tahun_2023`–`tahun_2025`).
7. **`Prevalensi_Underweight_Balita_Provinsi_SSGI_2024.xlsx`** — Struktur kolom identik dengan *Stunting*, tetapi sistem membedakan indikatornya (**`new_dataset`**).

Setelah menerima/menolak proposal, cek menu **Katalog** (serta **Lihat Riwayat Audit**) dan **Ekspor laporan** (CSV/XLSX).

---

## Cara Mengganti API Key, Mereset Katalog, & Menghentikan Aplikasi

- **Mengganti `GEMINI_API_KEY` dengan kunci baru:** Cukup ubah nilainya di berkas `.env`, lalu jalankan:
  ```powershell
  docker compose up -d
  ```
- **Mereset seluruh isi katalog/demo dari awal** *(menghapus data uji lokal di volume Docker)*:
  ```powershell
  docker compose down -v
  docker compose up -d
  ```
- **Menghentikan aplikasi sementara** *(data katalog tetap tersimpan)*:
  ```powershell
  docker compose down
  ```

---

## Pemecahan Masalah Umum (*Troubleshooting*)

| Gejala | Penyebab & Solusi |
|---|---|
| Error `GEMINI_API_KEY belum diisi` saat mengunggah berkas | Pastikan Anda sudah menyalin `.env.example` menjadi `.env`, mengisi `GEMINI_API_KEY`, lalu menjalankan `docker compose up -d`. |
| Error `Katalog saat ini berisi data dari model embedding ...` | Anda mengganti mode embedding (`google` ↔ `ollama`) saat katalog sudah terisi. Jalankan `docker compose down -v` lalu `docker compose up -d`. |
| Error HTTP `429` dari Google AI Studio | Batas kuota gratis per menit tercapai. Tunggu ~1 menit lalu unggah ulang, atau ganti `GEMINI_API_KEY` dengan kunci akun Google lain di `.env`. |
| Mode Hybrid gagal menghubungi Ollama (`Connection refused`) | Pastikan `OLLAMA_HOST=0.0.0.0` sudah aktif di komputer host sebelum menyalakan Ollama, dan model `bge-m3` sudah terpasang. |
| Perintah `docker compose` gagal di Windows | Pastikan aplikasi **Docker Desktop** sedang berjalan dan berstatus *Engine running*. |

---

## Arsitektur & Kredit Kontributor

Repositori ini menggabungkan dua komponen yang terhubung melalui kontrak **OpenAPI 3.1.0 (`v1.1.0`, 13 *endpoint*)**:

- **Fernando Dinar Setiawan** — Perancangan kontrak API (`contract/`), aplikasi web React 19 + TypeScript (`web/`), peladen tiruan FastAPI + SQLite (`api-mock/`), pengujian otomatis antarmuka & kontrak, lapisan konfigurasi Mode Hibrida/Cloud, serta pengemasan Docker.
- **Muhammad Kahvi Khakam Syah** — Perancangan dan implementasi mesin pencocok inti (`backend/`: FastAPI 13 *endpoint*, pekerja asinkron, ekstraksi skema dua tahap, pencocokan vektor `pgvector` + *LLM-as-a-Judge*, serta skema 7 tabel PostgreSQL).
