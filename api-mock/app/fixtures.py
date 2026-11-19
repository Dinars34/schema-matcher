from pathlib import PurePath
from typing import Any


FIXTURE_FILENAMES = {
    "bootstrap": "Jumlah_Penduduk_BPS_2023_Baseline.xlsx",
    "new_dataset": "Jumlah_Penduduk_Menurut_Kabupaten_Kota_2020-2024.xlsx",
    "new_source": "Jumlah_Penduduk_Kabupaten_Kota_Sumber_Dukcapil_2024.xlsx",
    "enrichment": "Jumlah_Penduduk_dan_Kepadatan_Kabupaten_Kota_2020-2024.xlsx",
    "duplicate": "Jumlah_Penduduk_Menurut_Kabupaten_Kota_2020-2024_Salinan.xlsx",
    "needs_review": "Jumlah_Penduduk_Kabupaten_Kota_2024_Perlu_Verifikasi.xlsx",
    "failed_job": "Jumlah_Penduduk_Menurut_Kabupaten_Kota_2024.xlsx",
}

_BASE_COLUMNS = [
    {"name": "kabupaten", "element_name": "wilayah", "data_type": "text"},
    {"name": "jumlah", "element_name": "jumlah penduduk", "data_type": "number"},
]

_SCENARIOS: dict[str, dict[str, Any]] = {
    "bootstrap": {
        "verdict": "new_dataset",
        "similarity": 0.32,
        "reason": "Katalog kosong; dataset awal disimpan otomatis.",
        "job_status": "completed",
        "job_message": "Dataset awal berhasil disimpan ke katalog.",
        "source": "Badan Pusat Statistik",
        "years": [2023],
        "columns": _BASE_COLUMNS,
    },
    "new_dataset": {
        "verdict": "new_dataset",
        "similarity": 0.32,
        "reason": "Tidak ditemukan dataset yang cukup serupa.",
        "job_status": "completed",
        "job_message": "Pemrosesan selesai; proposal dataset baru tersedia.",
        "years": [2020, 2021, 2022, 2023, 2024],
        "columns": _BASE_COLUMNS,
    },
    "new_source": {
        "verdict": "new_source",
        "similarity": 0.78,
        "reason": "Struktur sesuai dengan dataset yang ada dan sumber berbeda.",
        "job_status": "completed",
        "job_message": "Pemrosesan selesai; sumber baru tersedia untuk ditinjau.",
        "source": "Direktorat Jenderal Kependudukan dan Pencatatan Sipil",
        "years": [2024],
        "columns": _BASE_COLUMNS,
    },
    "enrichment": {
        "verdict": "enrichment",
        "similarity": 0.92,
        "reason": "Kolom luas dan kepadatan serta periode 2020-2024 memperkaya entri yang cocok.",
        "job_status": "completed",
        "job_message": "Pemrosesan selesai; proposal pengayaan tersedia.",
        "years": [2020, 2021, 2022, 2023, 2024],
        "columns": [
            *_BASE_COLUMNS,
            {"name": "luas", "element_name": "luas wilayah", "data_type": "number"},
            {"name": "kepadatan", "element_name": "kepadatan penduduk", "data_type": "number"},
        ],
    },
    "duplicate": {
        "verdict": "duplicate",
        "similarity": 1.0,
        "reason": "Data dan periode sudah tercakup pada entri yang cocok.",
        "job_status": "completed",
        "job_message": "Pemrosesan selesai; proposal duplikat tersedia.",
        "years": [2020, 2021, 2022, 2023, 2024],
        "columns": _BASE_COLUMNS,
    },
    "needs_review": {
        "verdict": "needs_review",
        "similarity": 0.65,
        "reason": "Hasil pencocokan memerlukan peninjauan manual.",
        "job_status": "completed",
        "job_message": "Pemrosesan selesai; tinjauan manual diperlukan.",
        "years": [2024],
        "columns": _BASE_COLUMNS,
    },
    "failed_job": {
        "verdict": "new_dataset",
        "similarity": 0.0,
        "reason": "Pemrosesan gagal pada skenario uji.",
        "job_status": "failed",
        "job_message": "Pemrosesan gagal pada skenario mock.",
        "years": [2024],
        "columns": _BASE_COLUMNS,
    },
}

_SCENARIO_BY_FILENAME = {
    filename.casefold(): scenario for scenario, filename in FIXTURE_FILENAMES.items()
}


def scenario_for_filename(file_name: str) -> dict[str, Any]:
    basename = PurePath(file_name).name
    scenario_name = _SCENARIO_BY_FILENAME.get(basename.casefold())
    if scenario_name is None:
        raise ValueError(
            "Nama file tidak dikenali oleh server mock. Gunakan salah satu "
            "workbook pada api-mock/demo-kit/workbooks."
        )
    scenario = _SCENARIOS[scenario_name]
    return {
        **scenario,
        "incoming": {
            "columns": [dict(column) for column in scenario["columns"]],
            "years": list(scenario["years"]),
            **({"source": scenario["source"]} if scenario.get("source") else {}),
        },
    }
