"""Preflight check for the active chat + embedding providers configured in .env."""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import llm


def main():
    llm.check_ollama()
    print(
        f"[Preflight OK] chat={llm.CHAT_PROVIDER}:{llm.CHAT_MODEL} | "
        f"embed={llm.EMBED_PROVIDER}:{llm.EMBED_MODEL}({llm.EMBED_DIM})"
    )

    t0 = time.time()
    reply = llm.chat(
        "Jawab dalam satu kalimat Bahasa Indonesia.",
        "Apa itu prevalensi stunting?",
    )
    print(f"[Chat OK in {time.time() - t0:.2f}s] {reply}")

    t1 = time.time()
    vecs = llm.embed(["Prevalensi Stunting Balita."])
    print(f"[Embed OK in {time.time() - t1:.2f}s] shape={vecs.shape}")


if __name__ == "__main__":
    main()
