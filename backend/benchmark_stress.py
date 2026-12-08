"""Run PPT-aligned stress & caveat benchmark on a multi-dataset catalogue."""

import argparse
import json
import os
import time
from pathlib import Path

import accept
import catalogue
import extract
import llm
import matcher

DATA_DIR = Path(__file__).parent / "benchmark_out" / "data"
DEFAULT_OUT = Path(__file__).parent / "benchmark_out" / "results_stress_ppt.json"


def ingest_and_match(conn, filename: str, label: str, expected: str, auto_accept_as=None):
    t0 = time.time()
    ext = extract.extract_schema(DATA_DIR / filename)
    t_ext = time.time()

    if catalogue.count_accepted(conn) == 0:
        entry_id = catalogue.store_card(conn, ext, "accepted")
        accept.record_auto_accept(conn, entry_id)
        t_end = time.time()
        rec = {
            "case": label,
            "file": filename,
            "entry_id": entry_id,
            "accepted_count_before": 0,
            "expected": expected,
            "actual": "accepted",
            "ok": True,
            "match_id": None,
            "matched_file": None,
            "similarity": None,
            "judge": None,
            "kinds": [],
            "details": {},
            "disagregasi": ext["schema"]["disagregasi"],
            "sumber_data": ext["schema"]["sumber_data"],
            "sumber_singkatan": ext["schema"]["sumber_singkatan"],
            "sumber_key": catalogue.source_key(ext["schema"]),
            "tahun": sorted(set(ext["schema"]["tahun"])),
            "columns": [k["nama_kolom"] for k in ext["schema"]["kolom"]],
            "proposal_text": "Auto-accepted seed.",
            "seconds": round(t_end - t0, 2),
        }
        print(f"  {label:<30} -> accepted (seed #{entry_id}, {rec['seconds']:.1f}s)", flush=True)
        return rec

    n_before = catalogue.count_accepted(conn)
    entry_id = catalogue.store_card(conn, ext, "draft")
    res = matcher.match(conn, entry_id)
    matched_file = None
    if res["match_id"] is not None:
        matched_file = catalogue.card(conn, res["match_id"])["file_name"]

    if auto_accept_as is not None and res["verdict"] == auto_accept_as:
        accept.accept(conn, entry_id, decided_by="benchmark")

    t_end = time.time()
    rec = {
        "case": label,
        "file": filename,
        "entry_id": entry_id,
        "accepted_count_before": n_before,
        "expected": expected,
        "actual": res["verdict"],
        "ok": res["verdict"] == expected,
        "match_id": res["match_id"],
        "matched_file": matched_file,
        "similarity": res["similarity"],
        "judge": res["judge"],
        "kinds": res["kinds"],
        "details": res["details"],
        "disagregasi": ext["schema"]["disagregasi"],
        "sumber_data": ext["schema"]["sumber_data"],
        "sumber_singkatan": ext["schema"]["sumber_singkatan"],
        "sumber_key": catalogue.source_key(ext["schema"]),
        "tahun": sorted(set(ext["schema"]["tahun"])),
        "columns": [k["nama_kolom"] for k in ext["schema"]["kolom"]],
        "proposal_text": res["proposal_text"],
        "seconds": round(t_end - t0, 2),
    }
    status = "PASS" if rec["ok"] else "CAVEAT/DIFF"
    j_v = res["judge"]["verdict"] if res["judge"] else None
    print(
        f"  {label:<30} -> {rec['actual']:<12} [{status}] (catalog={n_before}, "
        f"match=#{res['match_id']} {matched_file}, sim={res['similarity']}, "
        f"judge={j_v}, kinds={res['kinds']}, level={rec['disagregasi']}, "
        f"src={rec['sumber_key']!r}, years={rec['tahun']}, {rec['seconds']:.1f}s)",
        flush=True,
    )
    return rec


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    llm.check_ollama()
    threshold = float(os.environ.get("SIM_THRESHOLD", str(matcher.SIM_THRESHOLD)))
    print(
        f"PPT Stress & Caveat Benchmark: chat={llm.CHAT_PROVIDER}:{llm.CHAT_MODEL} "
        f"embed={llm.EMBED_PROVIDER}:{llm.EMBED_MODEL} schema={catalogue.DB_SCHEMA} threshold={threshold}",
        flush=True,
    )

    conn = catalogue.connect(catalogue.DB_SCHEMA)
    try:
        catalogue.init_db(conn, reset=True)
        results = []

        # Build a 3-dataset catalogue first (Stunting, Underweight, Kendaraan Bermotor)
        print("\n--- Populating 3-dataset catalogue ---", flush=True)
        results.append(
            ingest_and_match(
                conn,
                "Prevalensi_Stunting_Provinsi_SSGI_2021-2024.xlsx",
                "setup_1_stunting_seed",
                "accepted",
            )
        )
        time.sleep(3)
        results.append(
            ingest_and_match(
                conn,
                "Prevalensi_Underweight_Balita_Provinsi_SSGI_2024.xlsx",
                "setup_2_underweight_accept",
                "new_dataset",
                auto_accept_as="new_dataset",
            )
        )
        time.sleep(3)
        results.append(
            ingest_and_match(
                conn,
                "Jumlah_Kendaraan_Bermotor_Provinsi_BPS_2024.xlsx",
                "setup_3_kendaraan_accept",
                "new_dataset",
                auto_accept_as="new_dataset",
            )
        )

        # Stress tests against 3 accepted datasets
        print("\n--- Stress tests (expected PASS against 3-dataset catalogue) ---", flush=True)
        time.sleep(3)
        results.append(
            ingest_and_match(
                conn,
                "Stunting_Provinsi_Lengkap_SSGI_2024.xlsx",
                "stress_1_new_column",
                "enrichment",
            )
        )
        time.sleep(3)
        results.append(
            ingest_and_match(
                conn,
                "Data_Stunting_Kabupaten_Kota_SSGI_2024.xlsx",
                "stress_2_kabkota_level",
                "needs_review",
            )
        )
        time.sleep(3)
        results.append(
            ingest_and_match(
                conn,
                "Indikator_Balita_Pendek_Provinsi_SSGI_2024.xlsx",
                "stress_3_paraphrase_multi_ds",
                "duplicate",
            )
        )

        # Caveat / boundary-breaking cases
        print("\n--- Caveat / known-limit cases ---", flush=True)
        time.sleep(3)
        results.append(
            ingest_and_match(
                conn,
                "Laporan_Stunting_Provinsi_2024.xlsx",
                "caveat_1_missing_source",
                "needs_review",
            )
        )
        time.sleep(3)
        results.append(
            ingest_and_match(
                conn,
                "Matriks_Stunting_Provinsi_SSGI_2023-2025.xlsx",
                "caveat_2_wide_format",
                "needs_review",
            )
        )

        args.out.write_text(
            json.dumps(
                {
                    "chat_provider": llm.CHAT_PROVIDER,
                    "embed_provider": llm.EMBED_PROVIDER,
                    "chat_model": llm.CHAT_MODEL,
                    "embed_model": llm.EMBED_MODEL,
                    "sim_threshold": threshold,
                    "results": results,
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        print(f"\nSaved stress benchmark report to {args.out}", flush=True)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
