"""Fidelity evaluation: compare a generated Lesson Pack's target-language paragraphs against a
reference translation (for NCERT chapters, the official Hindi edition) with chrF (sacrebleu).

Reference file format: plain text, paragraphs separated by blank lines, in the same order as the
pack's sections/paragraphs (headings excluded). Alignment is by index; unmatched tails are reported.

Examples
  python scripts/eval_fidelity.py --pack backend/sample_data/lesson_pack_chemical_reactions_hi.json --reference ref_hi.txt
  python scripts/eval_fidelity.py --lesson 1978c6b947 --api http://localhost:8000 --reference ref_hi.txt
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path


def load_pack(args) -> dict:
    if args.pack:
        return json.loads(Path(args.pack).read_text(encoding="utf-8"))
    url = f"{args.api.rstrip('/')}/api/lessons/{args.lesson}"
    with urllib.request.urlopen(url, timeout=30) as resp:  # noqa: S310 - local API
        return json.load(resp)


def split_paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--pack", help="Lesson Pack JSON file")
    src.add_argument("--lesson", help="Lesson id to fetch from the API")
    ap.add_argument("--api", default="http://localhost:8000")
    ap.add_argument("--reference", required=True, help="Reference translation text file")
    ap.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    args = ap.parse_args()

    try:
        from sacrebleu.metrics import CHRF
    except ImportError:
        print("sacrebleu is not installed: pip install sacrebleu", file=sys.stderr)
        return 2

    pack = load_pack(args)
    hyp = [p for sec in pack["sections"] for p in sec.get("adapted_paragraphs", [])]
    ref = split_paragraphs(Path(args.reference).read_text(encoding="utf-8"))
    n = min(len(hyp), len(ref))
    if n == 0:
        print("Nothing to compare (empty hypothesis or reference)", file=sys.stderr)
        return 1

    chrf = CHRF(word_order=2)  # chrF++
    rows = []
    for i in range(n):
        score = chrf.sentence_score(hyp[i], [ref[i]]).score
        rows.append({"index": i + 1, "chrf": round(score, 1), "hyp_chars": len(hyp[i]), "ref_chars": len(ref[i])})
    corpus = chrf.corpus_score(hyp[:n], [ref[:n]]).score
    verifier = [s.get("fidelity") for s in pack["sections"] if s.get("fidelity") is not None]
    summary = {
        "lesson": pack.get("id"),
        "title": pack.get("title"),
        "language": pack.get("language"),
        "paragraphs_compared": n,
        "unmatched_hypothesis": max(0, len(hyp) - n),
        "unmatched_reference": max(0, len(ref) - n),
        "chrf_corpus": round(corpus, 1),
        "chrf_mean_paragraph": round(sum(r["chrf"] for r in rows) / n, 1),
        "chrf_min_paragraph": min(r["chrf"] for r in rows),
        "verifier_fidelity_mean": round(sum(verifier) / len(verifier), 3) if verifier else None,
        "flagged_sentences": sum(len(s.get("flagged_sentences", [])) for s in pack["sections"]),
    }
    if args.json:
        print(json.dumps({"summary": summary, "paragraphs": rows}, ensure_ascii=False, indent=2))
        return 0
    print(f"Lesson: {summary['title']} ({summary['lesson']}, {summary['language']})")
    print(f"Paragraphs compared: {n}  (unmatched hyp {summary['unmatched_hypothesis']}, ref {summary['unmatched_reference']})")
    print(f"chrF++ corpus: {summary['chrf_corpus']}   mean per paragraph: {summary['chrf_mean_paragraph']}   min: {summary['chrf_min_paragraph']}")
    if verifier:
        print(f"Verifier fidelity mean: {summary['verifier_fidelity_mean']}   flagged sentences: {summary['flagged_sentences']}")
    print("\n idx  chrF   hyp/ref chars")
    for r in rows:
        print(f" {r['index']:>3}  {r['chrf']:>5}   {r['hyp_chars']}/{r['ref_chars']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
