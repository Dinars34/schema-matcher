"""Generate 6 synthetic benchmark workbooks + 1 privacy negative-test workbook."""

from pathlib import Path

import openpyxl

OUT_DIR = Path(__file__).parent / "benchmark_out" / "data"


def write_xlsx(filename: str, sheet_name: str, header: list[str], rows: list[list]):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = sheet_name
    ws.append(header)
    for row in rows:
        ws.append(row)
    path = OUT_DIR / filename
    wb.save(path)
    return path


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for stale in OUT_DIR.glob("*.xlsx"):
        stale.unlink()

    header = ["periode", "kode_wil_dagri", "nilai"]

    seed_rows = [
        [2021, 11, 33.2],
        [2021, 12, 25.8],
        [2021, 13, 23.3],
        [2021, 14, 22.3],
        [2022, 11, 31.2],
        [2022, 12, 21.1],
        [2022, 13, 25.2],
        [2022, 14, 17.0],
        [2024, 11, 28.6],
        [2024, 12, 19.4],
        [2024, 13, 23.1],
        [2024, 14, 15.8],
    ]

    enrichment_rows = [
        [2025, 11, 27.1],
        [2025, 12, 18.2],
        [2025, 13, 21.9],
        [2025, 14, 14.9],
    ]

    ski_rows = [
        [2023, 11, 29.4],
        [2023, 12, 18.9],
        [2023, 13, 23.6],
        [2023, 14, 13.6],
    ]

    underweight_rows = [
        [2024, 11, 21.5],
        [2024, 12, 15.2],
        [2024, 13, 17.8],
        [2024, 14, 13.4],
    ]

    kendaraan_rows = [
        [2024, 11, 125400],
        [2024, 12, 342100],
        [2024, 13, 218900],
        [2024, 14, 487300],
    ]

    new_col_rows = [
        [2024, 11, "Aceh", 28.6],
        [2024, 12, "Sumatera Utara", 19.4],
        [2024, 13, "Sumatera Barat", 23.1],
        [2024, 14, "Riau", 15.8],
    ]

    kabkota_rows = [
        [2024, 1101, 31.4],
        [2024, 1201, 24.8],
        [2024, 3171, 14.2],
        [2024, 3201, 22.9],
    ]

    paraphrase_rows = [
        [2024, 11, 28.6],
        [2024, 12, 19.4],
        [2024, 13, 23.1],
        [2024, 14, 15.8],
    ]

    wide_rows = [
        [11, "Aceh", 30.1, 28.6, 27.1],
        [12, "Sumatera Utara", 20.5, 19.4, 18.2],
        [13, "Sumatera Barat", 24.0, 23.1, 21.9],
        [14, "Riau", 16.4, 15.8, 14.9],
    ]

    files = [
        write_xlsx(
            "Prevalensi_Stunting_Provinsi_SSGI_2021-2024.xlsx",
            "Data",
            header,
            seed_rows,
        ),
        write_xlsx(
            "Rekap_Stunting_Prov_SSGI_Final_v2.xlsx",
            "Data",
            header,
            seed_rows,
        ),
        write_xlsx(
            "Data_Stunting_Provinsi_SSGI_2025.xlsx",
            "Data",
            header,
            enrichment_rows,
        ),
        write_xlsx(
            "Prevalensi_Stunting_Provinsi_SKI_2023.xlsx",
            "Data",
            header,
            ski_rows,
        ),
        write_xlsx(
            "Prevalensi_Underweight_Balita_Provinsi_SSGI_2024.xlsx",
            "Data",
            header,
            underweight_rows,
        ),
        write_xlsx(
            "Jumlah_Kendaraan_Bermotor_Provinsi_BPS_2024.xlsx",
            "Data",
            ["periode", "kode_wil_dagri", "jumlah_kendaraan"],
            kendaraan_rows,
        ),
        write_xlsx(
            "Kamus_Data_Stunting_Internal_Pusdatin.xlsx",
            "Otorisasi",
            ["Penanggung Jawab Data Internal", "Review by Pusdatin", "Email"],
            [["Dummy Reviewer", "Dummy Validator", "dummy@example.invalid"]],
        ),
        write_xlsx(
            "Stunting_Provinsi_Lengkap_SSGI_2024.xlsx",
            "Data",
            ["periode", "kode_wil_dagri", "nama_provinsi", "nilai"],
            new_col_rows,
        ),
        write_xlsx(
            "Data_Stunting_Kabupaten_Kota_SSGI_2024.xlsx",
            "Data",
            header,
            kabkota_rows,
        ),
        write_xlsx(
            "Indikator_Balita_Pendek_Provinsi_SSGI_2024.xlsx",
            "Data",
            header,
            paraphrase_rows,
        ),
        write_xlsx(
            "Laporan_Stunting_Provinsi_2024.xlsx",
            "Data",
            header,
            paraphrase_rows,
        ),
        write_xlsx(
            "Matriks_Stunting_Provinsi_SSGI_2023-2025.xlsx",
            "Data",
            ["kode_wil_dagri", "nama_provinsi", "tahun_2023", "tahun_2024", "tahun_2025"],
            wide_rows,
        ),
    ]

    print(f"Generated {len(files)} synthetic fixtures in {OUT_DIR}:")
    for p in files:
        print(f"  - {p.name}")


if __name__ == "__main__":
    main()
