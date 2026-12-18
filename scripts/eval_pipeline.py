"""Pipeline evaluation: run chapters through a Samajh server and record what the pipeline reports.

For each chapter: check pass rate (first try, after retry, needs review), second-model flags,
unofficial terms, items written and items flagged by the answerability check, token usage, estimated
cost and seconds per stage. The results go to a JSON file under results/ and a Markdown table is
printed, so every number on a slide has a file behind it. Works against the mock provider too
(then the numbers describe the mock, and the file says so).

  python scripts/eval_pipeline.py --api http://localhost:8000 --samples chemical_reactions motion
  python scripts/eval_pipeline.py --api http://localhost:8000 --files ch1.txt ch2.txt --title-prefix "NCERT 11"
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def call(api: str, path: str, payload: dict | None = None, token: str = "") -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(f"{api.rstrip('/')}{path}", data=data, method="POST" if data else "GET")
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("X-Samajh-Token", token)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310 - local API
            return json.load(resp)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        raise SystemExit(f"{path}: HTTP {exc.code}: {body[:300]}") from exc


def wait_ready(api: str, lesson_id: str, timeout_s: int, token: str) -> dict:
    started = time.time()
    last_stage = ""
    while time.time() - started < timeout_s:
        pack = call(api, f"/api/lessons/{lesson_id}", token=token)
        if pack["stage"] != last_stage:
            last_stage = pack["stage"]
            print(f"    {lesson_id}: {last_stage}", file=sys.stderr)
        if pack["status"] in ("ready", "failed"):
            return pack
        time.sleep(2)
    raise SystemExit(f"{lesson_id}: still processing after {timeout_s} s")


def summarise(pack: dict, source: str) -> dict:
    s = pack["stats"]
    u = pack["usage"]
    paras = [p for sec in pack["sections"] for p in sec["paragraphs"]]
    return {
        "source": source,
        "lesson_id": pack["id"],
        "title": pack["title"],
        "status": pack["status"],
        "error": pack.get("error"),
        "provider": pack["provider"],
        "model": pack["model"],
        "review_model": pack["review_model"],
        "source_chars": pack["source_chars"],
        "sections": len(pack["sections"]),
        "paragraphs": s["paragraphs"],
        "masked_spans": sum(len(p["masks"]) for p in paras),
        "checks_ok_first_try": s["checks_ok_first_try"],
        "checks_ok_after_retry": s["checks_ok_after_retry"],
        "needs_review": s["needs_review"],
        "review_flags": s["review_flags"],
        "unofficial_terms": s["unofficial_terms"],
        "items": s["items"],
        "items_flagged": s.get("items_flagged", 0),
        "section_errors": [sec["error"] for sec in pack["sections"] if sec.get("error")],
        "calls": u["calls"],
        "input_tokens": u["input_tokens"],
        "output_tokens": u["output_tokens"],
        "cache_read_tokens": u["cache_read_tokens"],
        "estimated_usd": u["estimated_usd"],
        "estimated_inr": u["estimated_inr"],
        "seconds": u["seconds"],
        "stage_seconds": pack.get("stage_seconds", {}),
    }


def markdown(rows: list[dict]) -> str:
    head = "| chapter | paras | ok 1st | retry | needs review | flags | unofficial | items | flagged | calls | tokens in/out | INR | s |"
    sep = "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"
    lines = [head, sep]
    for r in rows:
        lines.append(
            f"| {r['title']} | {r['paragraphs']} | {r['checks_ok_first_try']} | {r['checks_ok_after_retry']} | {r['needs_review']} | {r['review_flags']} | "
            f"{r['unofficial_terms']} | {r['items']} | {r['items_flagged']} | {r['calls']} | {r['input_tokens']}/{r['output_tokens']} | {r['estimated_inr']:.2f} | {r['seconds']:.0f} |"
        )
    n = len(rows) or 1
    paras = sum(r["paragraphs"] for r in rows) or 1
    lines.append("")
    lines.append(f"Chapters: {len(rows)}. Paragraphs: {paras}. First-try pass rate: {sum(r['checks_ok_first_try'] for r in rows) / paras * 100:.1f}%. "
                 f"After retry: {(sum(r['checks_ok_first_try'] + r['checks_ok_after_retry'] for r in rows)) / paras * 100:.1f}%. "
                 f"Needs review: {sum(r['needs_review'] for r in rows)}. Flags: {sum(r['review_flags'] for r in rows)}. "
                 f"Items flagged: {sum(r['items_flagged'] for r in rows)} of {sum(r['items'] for r in rows)}. "
                 f"Mean cost: INR {sum(r['estimated_inr'] for r in rows) / n:.2f} per chapter. Mean time: {sum(r['seconds'] for r in rows) / n:.0f} s.")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--api", default="http://localhost:8000")
    ap.add_argument("--samples", nargs="*", default=[], help="Bundled sample ids (see GET /api/samples)")
    ap.add_argument("--files", nargs="*", default=[], help="Chapter text files")
    ap.add_argument("--title-prefix", default="")
    ap.add_argument("--token", default="", help="X-Samajh-Token if the server requires one")
    ap.add_argument("--timeout", type=int, default=1800, help="Seconds to wait per chapter")
    ap.add_argument("--out", default=str(ROOT / "results"))
    ap.add_argument("--keep", action="store_true", help="Keep the generated lessons on the server (default: delete them)")
    args = ap.parse_args()
    if not args.samples and not args.files:
        ap.error("give --samples and/or --files")

    config = call(args.api, "/api/config", token=args.token)
    print(f"Server: provider={config['provider']} model={config['model']} review={config['review_model']}", file=sys.stderr)
    if config["provider"] == "mock":
        print("Note: the server runs the mock provider; these numbers describe the mock, not a model.", file=sys.stderr)

    jobs: list[tuple[str, dict]] = []
    for sid in args.samples:
        jobs.append((f"sample:{sid}", {"sample_id": sid, "language": "hi", "title": f"{args.title_prefix} {sid}".strip() if args.title_prefix else ""}))
    for path in args.files:
        text = Path(path).read_text(encoding="utf-8")
        jobs.append((path, {"text": text, "language": "hi", "title": f"{args.title_prefix} {Path(path).stem}".strip() if args.title_prefix else ""}))

    rows = []
    for source, payload in jobs:
        print(f"-> {source}", file=sys.stderr)
        created = call(args.api, "/api/lessons", payload, token=args.token)
        pack = wait_ready(args.api, created["id"], args.timeout, args.token)
        rows.append(summarise(pack, source))
        if not args.keep:
            req = urllib.request.Request(f"{args.api.rstrip('/')}/api/lessons/{created['id']}", method="DELETE")
            if args.token:
                req.add_header("X-Samajh-Token", args.token)
            try:
                urllib.request.urlopen(req, timeout=30).read()  # noqa: S310
            except urllib.error.HTTPError:
                pass

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = out_dir / f"pipeline_{stamp}.json"
    out.write_text(json.dumps({"run_at": stamp, "api": args.api, "server": config, "chapters": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(markdown(rows))
    print(f"\nWrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
