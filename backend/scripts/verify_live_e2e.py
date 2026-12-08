"""Live end-to-end verification through Vite's /api proxy against schemait-cloud."""

import sys
import time
from pathlib import Path

import httpx

BASE = "http://localhost:5173/api"
DATA = Path(__file__).resolve().parent.parent / "benchmark_out" / "data"


def upload_and_wait(client: httpx.Client, filename: str) -> dict:
    path = DATA / filename
    with path.open("rb") as f:
        r = client.post(
            "/submissions",
            files={
                "file": (
                    filename,
                    f,
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
    assert r.status_code == 202, f"upload {filename} failed: {r.status_code} {r.text}"
    up = r.json()
    job_id = up["job_id"]
    sub_id = up["submission_id"]
    seen_progress = []
    for _ in range(120):
        jr = client.get(f"/jobs/{job_id}")
        assert jr.status_code == 200
        job = jr.json()
        if not seen_progress or seen_progress[-1] != (job["progress"], job["status"]):
            seen_progress.append((job["progress"], job["status"]))
        if job["status"] in ("completed", "failed"):
            break
        time.sleep(1.0)
    assert job["status"] == "completed", f"job {job_id} did not complete: {job}"
    detail = client.get(f"/submissions/{sub_id}").json()
    print(
        f"  [OK] {filename} -> sub={sub_id} status={detail['status']} "
        f"verdict={detail['verdict']} sim={detail['similarity']} "
        f"progress={seen_progress}",
        flush=True,
    )
    return detail


def main():
    with httpx.Client(base_url=BASE, timeout=30.0) as client:
        # 1. Privacy negative check (Otorisasi sheet -> HTTP 422 without calling LLM)
        priv_path = DATA / "Kamus_Data_Stunting_Internal_Pusdatin.xlsx"
        with priv_path.open("rb") as f:
            r = client.post(
                "/submissions",
                files={
                    "file": (
                        priv_path.name,
                        f,
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    )
                },
            )
        assert r.status_code == 422, f"Expected 422 for Kamus privacy file, got {r.status_code}"
        print(f"  [OK] Privacy guard blocked {priv_path.name} with HTTP 422: {r.json()['message']}", flush=True)

        # 2. Seed upload -> auto_accepted
        seed = upload_and_wait(client, "Prevalensi_Stunting_Provinsi_SSGI_2021-2024.xlsx")
        assert seed["status"] == "accepted"

        # 3. Enrichment upload -> draft proposal -> accept -> merged
        enr = upload_and_wait(client, "Data_Stunting_Provinsi_SSGI_2025.xlsx")
        assert enr["status"] == "draft"
        assert enr["verdict"] == "enrichment"
        assert enr["proposal"] and enr["proposal"]["matched"]

        dec = client.post(
            f"/submissions/{enr['id']}/decision",
            json={
                "action": "accept",
                "decided_by": "fernando",
                "note": "Live E2E integration check",
            },
        )
        assert dec.status_code == 200, dec.text
        assert dec.json()["status"] == "merged"
        print(f"  [OK] Accepted enrichment {enr['id']} -> status=merged", flush=True)

        # 4. Verify Catalog, History, Search, Download, and Report endpoints
        ds = client.get("/catalog/datasets").json()
        assert ds["total"] == 1
        ds_id = ds["items"][0]["dataset_id"]
        entries = client.get(f"/catalog/datasets/{ds_id}/entries").json()
        entry = entries["items"][0]
        assert entry["years"] == [2021, 2022, 2024, 2025], entry
        hist = client.get(f"/catalog/entries/{entry['entry_id']}/history").json()
        assert hist["total"] == 2  # auto_accepted + enrichment
        search = client.get("/catalog/search", params={"q": "stunting"}).json()
        assert len(search["datasets"]) >= 1
        dl = client.get(f"/submissions/{seed['id']}/file")
        assert dl.status_code == 200 and len(dl.content) == seed["size_bytes"]
        rep = client.get("/reports/submissions").json()
        assert rep["total"] == 2
        print(
            f"  [OK] Catalog years={entry['years']}, history_events={hist['total']}, "
            f"search_hits={len(search['datasets'])}, download_bytes={len(dl.content)}, "
            f"report_rows={rep['total']}",
            flush=True,
        )
    print("PASS: Live E2E through Vite /api proxy -> schemait-cloud -> Google AI Studio + pgvector!")


if __name__ == "__main__":
    main()
