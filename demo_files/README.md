# Panduan Urutan Uji Coba Berkas Demo (`demo_files/`)

Folder ini berisi **7 berkas Excel (`.xlsx`) sintetis** untuk menguji seluruh skenario pencocokan skema secara berurutan. Seluruh data di dalamnya merupakan data buatan (bukan data rahasia instansi).

> **Tip sebelum memulai:** Pastikan katalog dalam keadaan kosong jika ingin melihat skenario awal (*auto-accepted*) pada langkah pertama. Untuk mereset katalog lokal dari awal:
> ```powershell
> docker compose down -v
> docker compose up -d
> ```
> Lalu buka **`http://localhost:5173`** → menu **Unggah**.

---

## Urutan Unggah yang Disarankan (1 → 7)

| Urutan | Nama Berkas | Skema & Isi Singkat | Hasil Sistem (*Expected Verdict*) | Tindakan Anda di UI |
|---|---|---|---|---|
| **1** | `Prevalensi_Stunting_Provinsi_SSGI_2021-2024.xlsx` | Kolom: `periode, kode_wil_dagri, nilai` · Tahun: `2021, 2022, 2024` (12 baris) · Tingkat: **Provinsi** (`11`) · Sumber: **SSGI** | **`accepted`** *(otomatis masuk katalog karena masih kosong)* | Cek di menu **Katalog** → muncul dataset `Stunting` (Entri #1). |
| **2** | `Data_Stunting_Provinsi_Lengkap_SSGI_2025.xlsx` | Kolom: `periode, kode_wil_dagri, nama_provinsi, nilai` · Tahun: `2025` (4 baris) · Tingkat: **Provinsi** · Sumber: **SSGI** | **`enrichment`** *(tahun baru `2025` + kolom baru `nama_provinsi`)* | Buka proposal → klik **Terima** (*merged* ke Entri #1). |
| **3** | `Rekap_Stunting_Prov_SSGI_Final_v2.xlsx` | Nama berkas berbeda, tetapi struktur kolom & tahun (`2021, 2022, 2024`) sudah tercakup di Entri #1 | **`duplicate`** *(indikator, level, sumber, dan kolom sudah ada)* | Buka proposal → klik **Terima** (simpan keputusan duplikat tanpa mengubah isi katalog) atau **Tolak**. |
| **4** | `Prevalensi_Stunting_Provinsi_SKI_2023.xlsx` | Kolom: `periode, kode_wil_dagri, nilai` · Tahun: `2023` (4 baris) · Tingkat: **Provinsi** · Sumber: **SKI** | **`new_source`** *(indikator & level sama dengan Stunting, sumber berbeda)* | Buka proposal → klik **Terima** → masuk sebagai entri baru di dataset `Stunting`. |
| **5** | `Data_Stunting_Kabupaten_Kota_SSGI_2024.xlsx` | Kolom: `periode, kode_wil_dagri, nilai` · Tahun: `2024` (4 baris) · Tingkat: **Kabupaten/Kota** (`1101`) · Sumber: **SSGI** | **`needs_review`** *(indikator sama, tetapi tingkat wilayah berbeda: Kabupaten/Kota vs Provinsi)* | Pilih **Terima** (override sebagai `new_dataset` / entri terpisah sesuai review) atau **Tolak**. |
| **6** | `Matriks_Stunting_Provinsi_SSGI_2023-2025.xlsx` | Tabel format matriks: `kode_wil_dagri, nama_provinsi, tahun_2023, tahun_2024, tahun_2025` (4 baris) · Tingkat: **Provinsi** · Sumber: **SSGI** | Menguji ekstraksi tabel format *wide/matrix* *(lihat catatan perilaku di bawah)* | Tinjau hasil ekstraksi kolom matriks & keputusan sistem pada proposal. |
| **7** | `Prevalensi_Underweight_Balita_Provinsi_SSGI_2024.xlsx` | Kolom: `periode, kode_wil_dagri, nilai` · Tahun: `2024` (4 baris) · Tingkat: **Provinsi** · Sumber: **SSGI** *(indikator **Underweight Balita**)* | **`new_dataset`** *(kolom identik dengan Stunting, tetapi penilai LLM membedakan indikatornya)* | Buka proposal → klik **Terima** → terbentuk dataset kedua untuk *Underweight Balita*. |

---

## Catatan Tentang Langkah #5 dan #6

- Pada katalog yang sudah berisi beberapa entri `Stunting` dengan tingkat wilayah berbeda (misalnya **Provinsi** dan **Kabupaten/Kota** setelah langkah #5 diterima), pencarian kandidat di backend (`catalogue.nearest`) saat ini mengambil **1 entri terdekat** murni berdasarkan jarak vektor (`nama_dataset` + `definisi`, tanpa menyertakan `disagregasi` atau `sumber`).
- Akibatnya, saat beberapa entri `Stunting` memiliki skor kemiripan vektor yang nyaris identik (`~1.000`), sistem dapat merekomendasikan kandidat dari tingkat wilayah lain (misalnya `Kabupaten/Kota` sehingga berstatus `needs_review`), meskipun entri `Stunting` + `Provinsi` + `SSGI` juga ada di katalog.
- Setelah selesai menguji seluruh berkas, cek menu **Katalog** (termasuk **Lihat Riwayat Audit**) dan tombol **Ekspor laporan** (CSV/XLSX).
