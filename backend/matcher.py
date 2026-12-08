import os
from typing import Any

from dotenv import load_dotenv

import catalogue
import llm
import prompts

load_dotenv()

# below this the nearest entry is not even a candidate; never tested with an unrelated file
SIM_THRESHOLD = float(os.environ.get("SIM_THRESHOLD", "0.60"))


def describe(c):
    """What the judge sees of one entry: its names and definition."""
    s = c["schema"]
    return (
        f"Nama dataset: {s['nama_dataset']}\n"
        f"Nama entitas: {s['nama_entitas']}\n"
        f"Definisi: {s['definisi']}"
    )


def _target_label(tgt):
    """Human-readable reference to a catalogue entry: id, dataset name, source, level, and file."""
    s = tgt["schema"]
    dataset = tgt.get("dataset_name") or s.get("nama_dataset") or "-"
    src = s.get("sumber_singkatan") or s.get("sumber_data")
    parts = []
    if src:
        parts.append(f"sumber {src}")
    if tgt.get("disagregasi"):
        parts.append(f"tingkat {tgt['disagregasi']}")
    if tgt.get("file_name"):
        parts.append(f"berkas '{tgt['file_name']}'")
    meta = f" ({', '.join(parts)})" if parts else ""
    return f"entri #{tgt['id']} '{dataset}'{meta}"


def judge(a, b):
    """Ask Gemma whether incoming entry a and catalogue entry b describe the same indicator."""
    a_hdr = f"BERKAS BARU ({a['file_name']})" if a.get("file_name") else "BERKAS BARU"
    b_id = f" #{b['id']}" if b.get("id") is not None else ""
    b_file = f" ({b['file_name']})" if b.get("file_name") else ""
    b_hdr = f"ENTRI KATALOG{b_id}{b_file}"
    prompt = f"{a_hdr}:\n{describe(a)}\n\n{b_hdr}:\n{describe(b)}"
    return llm.chat_json(prompts.JUDGE_SYSTEM, prompt, prompts.JUDGE_SCHEMA)


def decide(new, tgt, similarity, judge_fn, threshold=SIM_THRESHOLD) -> dict[str, Any]:
    """
    Steps 1-5 of the matcher, without database or Gemma.

    Args:
        new: the draft, from catalogue.card
        tgt: the nearest accepted entry, from catalogue.card; None if there is none
        similarity: of new and tgt; None if tgt is None
        judge_fn: called as judge_fn(new, tgt) only when similarity >= threshold
        threshold: SIM_THRESHOLD unless a test passes another one

    Return:
        dict with verdict, proposal_text (Indonesian), match_id, similarity,
        judge, kinds, details and log (one line per step)
    """
    res: dict[str, Any] = {
        "match_id": None,
        "similarity": None,
        "judge": None,
        "kinds": [],
        "details": {},
        "log": [],
    }
    log = res["log"].append
    name = f"'{new['file_name']}'"

    def finish(verdict, text):
        if res["judge"]:
            text += f" Alasan penilai LLM: {res['judge']['reason']}"
        log(f"-> {verdict}")
        return {**res, "verdict": verdict, "proposal_text": text}

    # 1. nearest vector
    if tgt is None:
        log("1. catalogue is empty")
        return finish(
            "new_dataset",
            f"Katalog masih kosong. Usulan: simpan {name} sebagai dataset baru "
            f"'{new['schema']['nama_dataset']}'.",
        )
    res["match_id"], res["similarity"] = tgt["id"], similarity
    tgt_lbl = _target_label(tgt)
    tgt_ds = tgt.get("dataset_name") or tgt["schema"]["nama_dataset"]
    log(
        f"1. nearest: #{tgt['id']} '{tgt['file_name']}', similarity {similarity:.4f} "
        f"(threshold {threshold})"
    )
    if similarity < threshold:
        return finish(
            "new_dataset",
            f"Berkas {name} tidak mirip dengan entri mana pun di katalog "
            f"(kemiripan tertinggi {similarity:.2f} dengan {tgt_lbl}). "
            f"Usulan: tambahkan sebagai dataset baru '{new['schema']['nama_dataset']}'.",
        )

    # 2. same indicator?
    res["judge"] = judge_fn(new, tgt)
    log(f"2. judge: {res['judge']['verdict']}")
    if res["judge"]["verdict"] == "different":
        return finish(
            "new_dataset",
            f"Berkas {name} mengukur indikator lain dari {tgt_lbl}. "
            f"Usulan: tambahkan sebagai dataset baru '{new['schema']['nama_dataset']}'.",
        )
    if res["judge"]["verdict"] == "unsure":
        return finish(
            "needs_review",
            f"Berkas {name} perlu ditinjau: penilai LLM tidak yakin apakah indikatornya "
            f"sama dengan {tgt_lbl}.",
        )

    # 3. level
    log(f"3. level: {new['disagregasi']} vs {tgt['disagregasi']}")
    if new["disagregasi"] != tgt["disagregasi"]:
        return finish(
            "needs_review",
            f"Berkas {name} perlu ditinjau: indikatornya sama dengan {tgt_lbl}, "
            f"tetapi tingkat wilayahnya berbeda ({new['disagregasi']} vs "
            f"{tgt['disagregasi']}).",
        )

    # 4. source
    log(f"4. source: {new['sumber_key']!r} vs {tgt['sumber_key']!r}")
    if not new["sumber_key"] or not tgt["sumber_key"]:
        return finish(
            "needs_review",
            f"Berkas {name} perlu ditinjau: indikatornya sama dengan {tgt_lbl}, "
            f"tetapi sumber data tidak diketahui sehingga tidak dapat dibedakan antara "
            f"duplikat, pengayaan, atau sumber baru.",
        )
    if new["sumber_key"] != tgt["sumber_key"]:
        new_src = new["schema"].get("sumber_singkatan") or new["schema"].get(
            "sumber_data"
        )
        return finish(
            "new_source",
            f"Berkas {name} mengukur indikator yang sama dengan {tgt_lbl}, "
            f"tetapi dari sumber lain ({new_src}). Usulan: tambahkan "
            f"sebagai entri baru di bawah dataset '{tgt_ds}'.",
        )

    # 5. years and columns
    new_years = sorted(set(new["years"]) - set(tgt["years"]))
    new_cols = [c for c in new["columns"] if c not in tgt["columns"]]
    missing_cols = [c for c in tgt["columns"] if c not in new["columns"]]
    res["details"] = {
        "new_years": new_years,
        "known_years": sorted(set(new["years"]) & set(tgt["years"])),
        "new_columns": new_cols,
        "missing_columns": missing_cols,
    }
    log(
        f"5. years {new['years']} vs {tgt['years']}: new {new_years}; "
        f"new columns {new_cols}, missing {missing_cols}"
    )
    res["kinds"] = (["new_year"] if new_years else []) + (
        ["new_column"] if new_cols else []
    )
    note = (
        f" Kolom entri #{tgt['id']} yang tidak ada di berkas baru: {', '.join(missing_cols)}."
        if missing_cols
        else ""
    )
    if res["kinds"]:
        parts = (
            [f"tahun baru {', '.join(map(str, new_years))}"] if new_years else []
        ) + ([f"kolom baru {', '.join(new_cols)}"] if new_cols else [])
        return finish(
            "enrichment",
            f"Berkas {name} memperkaya {tgt_lbl} "
            f"dengan {' dan '.join(parts)}. Usulan: gabungkan ke entri #{tgt['id']} ('{tgt_ds}').{note}",
        )
    return finish(
        "duplicate",
        f"Berkas {name} adalah duplikat dari {tgt_lbl}: indikator, tingkat wilayah, "
        f"sumber, kolom, dan tahun ({', '.join(map(str, new['years']))}) sudah ada di katalog. "
        f"Usulan: tidak ada perubahan.{note}",
    )


def match(conn, entry_id):
    """Match a draft against the catalogue and store the result as its open proposal."""
    new = catalogue.card(conn, entry_id)
    if new["status"] != "draft":
        raise ValueError(
            f"entry {entry_id} is {new['status']}, only a draft can be matched"
        )
    threshold = float(os.environ.get("SIM_THRESHOLD", str(SIM_THRESHOLD)))
    near = catalogue.nearest(conn, entry_id)
    if near is None:
        res = decide(new, None, None, judge, threshold=threshold)
    else:
        res = decide(
            new,
            catalogue.card(conn, near["id"]),
            near["similarity"],
            judge,
            threshold=threshold,
        )
    res["proposal_id"] = catalogue.save_proposal(conn, entry_id, res)
    return res
