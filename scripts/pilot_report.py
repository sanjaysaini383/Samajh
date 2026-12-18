"""Before/after report for the Samajh pilot.

Reads quiz results from the SQLite database (or a CSV exported from /api/report.csv), pairs each
participant's `before` and `after` attempts per lesson, and reports mean gain with a 95% confidence
interval and a paired t-test (no scipy needed).

  python scripts/pilot_report.py --db backend/data/samajh.db
  python scripts/pilot_report.py --csv samajh_results.csv --lesson sample-chem-hi
"""
from __future__ import annotations

import argparse
import csv
import math
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

COLUMNS = ["attempt_id", "lesson_id", "participant", "mode", "question_id", "concept", "correct", "time_ms", "confidence", "created_at"]


def load_rows(args) -> list[dict]:
    if args.csv:
        with open(args.csv, encoding="utf-8", newline="") as fh:
            return list(csv.DictReader(fh))
    con = sqlite3.connect(args.db)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(f"SELECT {', '.join(COLUMNS)} FROM quiz_results ORDER BY created_at")]
    con.close()
    return rows


def t_cdf(t: float, df: int) -> float:
    """Student-t CDF via numerical integration of the density (adequate for df >= 2)."""
    if df <= 0:
        return 0.5
    coef = math.gamma((df + 1) / 2) / (math.sqrt(df * math.pi) * math.gamma(df / 2))
    pdf = lambda x: coef * (1 + x * x / df) ** (-(df + 1) / 2)  # noqa: E731
    lo, hi, steps = -max(abs(t), 1) - 40, t, 20000
    h = (hi - lo) / steps
    area = sum((pdf(lo + i * h) + pdf(lo + (i + 1) * h)) / 2 * h for i in range(steps))
    return min(max(area, 0.0), 1.0)


def t_crit_975(df: int) -> float:
    """Two-sided 95% critical value by bisection on the CDF."""
    lo, hi = 0.0, 50.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if t_cdf(mid, df) < 0.975:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def paired_stats(diffs: list[float]) -> dict:
    n = len(diffs)
    mean = sum(diffs) / n
    if n < 2:
        return {"n": n, "mean": mean, "sd": None, "ci95": None, "t": None, "p": None}
    sd = math.sqrt(sum((d - mean) ** 2 for d in diffs) / (n - 1))
    se = sd / math.sqrt(n)
    if se < 1e-9:
        return {"n": n, "mean": mean, "sd": sd, "ci95": (mean, mean), "t": None, "p": None}
    t = mean / se
    tc = t_crit_975(n - 1)
    p = 2 * (1 - t_cdf(abs(t), n - 1))
    return {"n": n, "mean": mean, "sd": sd, "ci95": (mean - tc * se, mean + tc * se), "t": t, "p": p}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--db", help="SQLite database path")
    src.add_argument("--csv", help="CSV exported from /api/report.csv")
    ap.add_argument("--lesson", help="Restrict to one lesson id")
    args = ap.parse_args()
    if args.db and not Path(args.db).exists():
        print(f"No database at {args.db}", file=sys.stderr)
        return 1

    rows = [r for r in load_rows(args) if r["mode"] in ("before", "after") and (not args.lesson or r["lesson_id"] == args.lesson)]
    if not rows:
        print("No before/after results found.")
        return 0

    # Aggregate per attempt, then keep the latest attempt per (lesson, participant, mode).
    attempts: dict[str, dict] = {}
    for r in rows:
        a = attempts.setdefault(r["attempt_id"], {"lesson": r["lesson_id"], "participant": r["participant"] or "(anon)", "mode": r["mode"], "n": 0, "correct": 0, "time": 0, "conf": r["confidence"], "ts": r["created_at"]})
        a["n"] += 1
        a["correct"] += int(r["correct"])
        a["time"] += int(r["time_ms"] or 0)
    latest: dict[tuple, dict] = {}
    for a in attempts.values():
        key = (a["lesson"], a["participant"], a["mode"])
        if key not in latest or a["ts"] > latest[key]["ts"]:
            latest[key] = a

    pairs = []
    for (lesson, participant, mode), a in latest.items():
        if mode != "before":
            continue
        b = latest.get((lesson, participant, "after"))
        if b:
            pairs.append((lesson, participant, a, b))
    if not pairs:
        print("No participant has both a before and an after attempt yet.")
        return 0

    acc = [(b["correct"] / b["n"] - a["correct"] / a["n"]) * 100 for _, _, a, b in pairs]
    tim = [(b["time"] / b["n"] - a["time"] / a["n"]) / 1000 for _, _, a, b in pairs]
    conf_pairs = [(a["conf"], b["conf"]) for _, _, a, b in pairs if a["conf"] not in (None, "") and b["conf"] not in (None, "")]
    conf = [float(bc) - float(ac) for ac, bc in conf_pairs]

    def line(name, diffs, unit):
        s = paired_stats(diffs)
        ci = f"[{s['ci95'][0]:+.1f}, {s['ci95'][1]:+.1f}]" if s["ci95"] else "n/a"
        p = f"p={s['p']:.3f}" if s["p"] is not None else "(no variance yet)"
        print(f"{name:<28} n={s['n']:<3} mean {s['mean']:+.1f}{unit}  95% CI {ci}  {p}")

    before_acc = sum(a["correct"] / a["n"] for _, _, a, _ in pairs) / len(pairs) * 100
    after_acc = sum(b["correct"] / b["n"] for _, _, _, b in pairs) / len(pairs) * 100
    print(f"Paired participants: {len(pairs)}   lessons: {len({l for l, *_ in pairs})}")
    print(f"Accuracy before {before_acc:.1f}%  ->  after {after_acc:.1f}%")
    line("Accuracy gain (pp)", acc, "")
    line("Time per question (s)", tim, "s")
    if conf:
        line("Confidence (1-5)", conf, "")
    print("\nPer participant (accuracy before -> after):")
    for lesson, participant, a, b in sorted(pairs, key=lambda x: (x[0], x[1])):
        print(f"  {lesson:<16} {participant:<10} {a['correct']}/{a['n']} -> {b['correct']}/{b['n']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
