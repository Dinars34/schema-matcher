"""Run multi-pass pre-integration cloud LLM benchmark on an isolated DB schema."""

import argparse
import json
import os
import re
import time
from pathlib import Path

import accept
import catalogue
import extract
import llm
import matcher

DATA_DIR = Path(__file__).parent / "benchmark_out" / "data"

LEAK_PATTERNS = {
    "source": re.compile(r"\b(ssgi|ski|bps|survei status gizi|survei kesehatan)\b", re.I),
    "level": re.compile(r"\b(provinsi|nasional|kabupaten|kota)\b", re.I),
    "year": re.compile(r"\b20\d{2}\b"),
}


def check_hygiene(schema: dict) -> dict[str, list[str]]:
    leaks = {}
    for field in ("nama_dataset", "definisi"):
        text = str(schema.get(field) or "")
        found = [k for k, pat in LEAK_PATTERNS.items() if pat.search(text)]
        if found:
            leaks[field] = found
    return leaks


def run_once(run_idx: int, pause_s: float) -> dict:
    chat_calls = {"count": 0}
    orig_chat = llm.chat

    def counted_chat(system, user):
        chat_calls["count"] += 1
        return orig_chat(system, user)

    llm.chat = counted_chat
    conn = catalogue.connect(catalogue.DB_SCHEMA)
    try:
        catalogue.init_db(conn, reset=True)
        cases = []

        def run_case(case_id: str, filename: str, expected_verdict: str, is_seed=False):
            path = DATA_DIR / filename
            before_calls = chat_calls["count"]
            t0 = time.time()
            ext = extract.extract_schema(path)
            extract_calls = chat_calls["count"] - before_calls
            t_ext = time.time()

            if is_seed:
                entry_id = catalogue.store_card(conn, ext, "accepted")
                accept.record_auto_accept(conn, entry_id)
                t_end = time.time()
                rec = {
                    "case": case_id,
                    "file": filename,
                    "entry_id": entry_id,
                    "expected": expected_verdict,
                    "actual": "accepted",
                    "ok": True,
                    "similarity": None,
                    "judge": None,
                    "kinds": [],
                    "sumber_key": catalogue.source_key(ext["schema"]),
                    "disagregasi": ext["schema"]["disagregasi"],
                    "tahun": sorted(set(ext["schema"]["tahun"])),
                    "schema_retries": max(0, extract_calls - 2),
                    "judge_retries": 0,
                    "hygiene_leaks": check_hygiene(ext["schema"]),
                    "seconds": {
                        "meaning": ext["seconds"]["meaning"],
                        "schema": ext["seconds"]["schema"],
                        "embed_and_match": round(t_end - t_ext, 2),
                        "total": round(t_end - t0, 2),
                    },
                    "nama_dataset": ext["schema"]["nama_dataset"],
                }
                cases.append(rec)
                print(
                    f"  [Run {run_idx}] {case_id:<22} -> {rec['actual']:<12} "
                    f"(total={rec['seconds']['total']:.1f}s, retries={rec['schema_retries']}, "
                    f"leaks={rec['hygiene_leaks']})"
                )
                return rec

            entry_id = catalogue.store_card(conn, ext, "draft")
            before_match = chat_calls["count"]
            res = matcher.match(conn, entry_id)
            match_calls = chat_calls["count"] - before_match
            t_end = time.time()

            judge_verdict = res["judge"]["verdict"] if res["judge"] else None
            judge_retries = max(0, match_calls - 1) if res["judge"] else 0
            rec = {
                "case": case_id,
                "file": filename,
                "entry_id": entry_id,
                "expected": expected_verdict,
                "actual": res["verdict"],
                "ok": res["verdict"] == expected_verdict,
                "similarity": res["similarity"],
                "judge": judge_verdict,
                "judge_reason": res["judge"]["reason"] if res["judge"] else None,
                "kinds": res["kinds"],
                "sumber_key": catalogue.source_key(ext["schema"]),
                "disagregasi": ext["schema"]["disagregasi"],
                "tahun": sorted(set(ext["schema"]["tahun"])),
                "schema_retries": max(0, extract_calls - 2),
                "judge_retries": judge_retries,
                "hygiene_leaks": check_hygiene(ext["schema"]),
                "seconds": {
                    "meaning": ext["seconds"]["meaning"],
                    "schema": ext["seconds"]["schema"],
                    "embed_and_match": round(t_end - t_ext, 2),
                    "total": round(t_end - t0, 2),
                },
                "nama_dataset": ext["schema"]["nama_dataset"],
            }
            cases.append(rec)
            mark = "OK" if rec["ok"] else "MISMATCH"
            print(
                f"  [Run {run_idx}] {case_id:<22} -> {rec['actual']:<12} [{mark}] "
                f"sim={rec['similarity']} judge={judge_verdict} "
                f"total={rec['seconds']['total']:.1f}s retries={rec['schema_retries']}+{judge_retries} "
                f"leaks={rec['hygiene_leaks']}"
            )
            return rec

        run_case("1_seed", "Prevalensi_Stunting_Provinsi_SSGI_2021-2024.xlsx", "accepted", is_seed=True)
        time.sleep(pause_s)
        run_case("2_duplicate", "Rekap_Stunting_Prov_SSGI_Final_v2.xlsx", "duplicate")
        time.sleep(pause_s)
        enr = run_case("3_enrichment", "Data_Stunting_Provinsi_SSGI_2025.xlsx", "enrichment")
        if enr["actual"] == "enrichment":
            accept.accept(conn, enr["entry_id"], decided_by="benchmark")
            merged_years = catalogue.card(conn, 1)["years"]
            print(f"  [Run {run_idx}] Accepted enrichment draft #{enr['entry_id']} -> seed #1 years={merged_years}")
        time.sleep(pause_s)
        run_case("3b_reupload_after_acc", "Data_Stunting_Provinsi_SSGI_2025.xlsx", "duplicate")
        time.sleep(pause_s)
        run_case("4_new_source", "Prevalensi_Stunting_Provinsi_SKI_2023.xlsx", "new_source")
        time.sleep(pause_s)
        run_case("5_new_dataset", "Prevalensi_Underweight_Balita_Provinsi_SSGI_2024.xlsx", "new_dataset")
        time.sleep(pause_s)
        run_case("6_hard_negative", "Jumlah_Kendaraan_Bermotor_Provinsi_BPS_2024.xlsx", "new_dataset")

        return {
            "run": run_idx,
            "all_ok": all(c["ok"] for c in cases),
            "cases": cases,
        }
    finally:
        llm.chat = orig_chat
        conn.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--pause", type=float, default=3.0)
    parser.add_argument("--out", type=Path, default=Path("benchmark_out/results.json"))
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    llm.check_ollama()
    threshold = float(os.environ.get("SIM_THRESHOLD", str(matcher.SIM_THRESHOLD)))
    print(
        f"Benchmark starting: chat={llm.CHAT_PROVIDER}:{llm.CHAT_MODEL} "
        f"embed={llm.EMBED_PROVIDER}:{llm.EMBED_MODEL}({llm.EMBED_DIM}) schema={catalogue.DB_SCHEMA} "
        f"threshold={threshold} runs={args.runs}",
        flush=True,
    )

    runs = []
    if args.resume and args.out.exists():
        prev = json.loads(args.out.read_text(encoding="utf-8"))
        runs = prev.get("runs", [])
        print(f"Resuming from {len(runs)} completed run(s) in {args.out}", flush=True)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    for i in range(len(runs) + 1, args.runs + 1):
        print(f"\n=== Run {i}/{args.runs} ===", flush=True)
        runs.append(run_once(i, args.pause))
        report = {
            "chat_provider": llm.CHAT_PROVIDER,
            "embed_provider": llm.EMBED_PROVIDER,
            "chat_model": llm.CHAT_MODEL,
            "embed_model": llm.EMBED_MODEL,
            "embed_dim": llm.EMBED_DIM,
            "db_schema": catalogue.DB_SCHEMA,
            "sim_threshold": threshold,
            "runs": runs,
        }
        args.out.write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    total_cases = sum(len(r["cases"]) for r in runs)
    passed_cases = sum(sum(1 for c in r["cases"] if c["ok"]) for r in runs)
    related_sims = [
        c["similarity"]
        for r in runs
        for c in r["cases"]
        if c["case"] in ("2_duplicate", "3_enrichment", "3b_reupload_after_acc", "4_new_source")
        and c["similarity"] is not None
    ]
    hard_neg_sims = [
        c["similarity"]
        for r in runs
        for c in r["cases"]
        if c["case"] == "6_hard_negative" and c["similarity"] is not None
    ]
    print("\n=== SUMMARY ===")
    print(f"Verdicts matched: {passed_cases}/{total_cases}")
    if related_sims:
        print(f"Related similarity range: min={min(related_sims):.4f}, max={max(related_sims):.4f}")
    if hard_neg_sims:
        print(f"Hard-negative similarity range: min={min(hard_neg_sims):.4f}, max={max(hard_neg_sims):.4f}")
    print(f"Saved detailed JSON report to {args.out}")


if __name__ == "__main__":
    main()
