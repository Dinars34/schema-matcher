# Batasan Diketahui (*Known Limitations*) & Catatan Pengembangan Selanjutnya

Dokumen ini mencatat temuan perilaku mesin pencocok (*matching engine*) yang diamati saat pengujian langsung (*live testing*), agar dapat ditangani pada iterasi pengembangan backend berikutnya tanpa mengubah desain awal modul inti.

---

## 1. Pemilihan Kandidat Tunggal (`LIMIT 1`) Tanpa *Tie-Breaker* Level & Sumber

### Kasus yang Diamati
1. Katalog (`Dataset: Stunting`) sudah berisi **2 entri `accepted`**:
   - **Entri #1:** `Data_Stunting_Kabupaten_Kota_SSGI_2024.xlsx` — indikator *Stunting*, sumber `SSGI`, tingkat **`Kabupaten/Kota`**, tahun `2024`.
   - **Entri #2:** `Data_Stunting_Provinsi_Lengkap_SSGI_2025.xlsx` — indikator *Stunting*, sumber `SSGI`, tingkat **`Provinsi`**, tahun `2025`.
2. Pengguna mengunggah `Matriks_Stunting_Provinsi_SSGI_2023-2025.xlsx` (indikator *Stunting*, sumber `SSGI`, tingkat **`Provinsi`**).
3. Sistem merekomendasikan pencocokan terhadap **Entri #1 (`Kabupaten/Kota`)** dengan skor `similarity 1.000` dan menghasilkan *verdict* **`needs_review`** (karena `Provinsi` vs `Kabupaten/Kota`), padahal **Entri #2 (`Stunting` + `Provinsi` + `SSGI`)** sudah tersedia di katalog.

### Akar Masalah pada Kode Saat Ini
- **`backend/catalogue.py` → `embed_text(card)`:** Teks yang diubah menjadi vektor hanya `f"{card['nama_dataset']}. {card['definisi']}"` dan secara sengaja tidak menyertakan `disagregasi`, sumber data, maupun tahun. Akibatnya, semua entri dengan indikator sama menghasilkan vektor dengan jarak kosinus nyaris identik (`similarity ≈ 1.000`).
- **`backend/catalogue.py` → `nearest(conn, entry_id)`:** Kueri SQL hanya menjalankan:
  ```sql
  ORDER BY v.vector <=> nv.vector
  LIMIT 1
  ```
  tanpa urutan sekunder (*tie-breaker*) untuk `disagregasi` atau `sumber_key`.
- **`backend/matcher.py` → `match(conn, entry_id)` & `decide(...)`:** Mesin keputusan hanya menerima **1** kandidat dari `nearest()` lalu mengevaluasi langkah 3 (`new["disagregasi"] != tgt["disagregasi"]`), sehingga langsung berhenti pada `needs_review` tanpa sempat membandingkan kandidat lain di dataset yang sama.

### Dampak & Penanganan Sementara
- **Dampak:** Ketika satu dataset memiliki beberapa entri `accepted` dengan tingkat wilayah atau sumber berbeda, sistem bisa menyandingkan berkas baru dengan entri yang jarak vektornya seri namun level wilayahnya berbeda, sehingga membutuhkan tinjauan manual (*human-in-the-loop*) untuk *reject* atau *override*.
- **Status:** Diterima sebagai batasan arsitektur v0.1.0 dan didokumentasikan pada panduan demo ([`demo_files/README.md`](../../demo_files/README.md)).

### Rekomendasi Pengembangan Selanjutnya
1. Ubah `catalogue.nearest()` menjadi `nearest_candidates(..., limit=5)` (mengambil kandidat teratas yang melewati `SIM_THRESHOLD`), atau tambahkan *tie-breaker* pada kandidat dengan selisih jarak vektor sangat kecil (*epsilon*) agar memprioritaskan kecocokan `disagregasi` terlebih dahulu, diikuti `sumber_key`.
2. Di `matcher.match()`, evaluasi kandidat terbaik dari daftar tersebut (atau tampilkan opsi target alternatif kepada peninjau jika terdapat lebih dari satu entri pada dataset yang sama).
