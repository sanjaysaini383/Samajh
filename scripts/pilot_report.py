"""Pilot report for Samajh: paired comparison of the two arms, plus what the check loop found.

Pre-registered primary outcome: accuracy on teacher-written English items after reading a section
with Samajh (rungs, glosses, check) versus after reading the original English, paired within
participant. Secondary: reading time per arm. Descriptive: language versus concept diagnoses from
the check loop, and placement outcomes.

Reads the learner events table from the SQLite database or from a CSV exported by
GET /api/report.csv. No scipy needed; the t-distribution is integrated numerically.

  python scripts/pilot_report.py --db backend/data/samajh.db
  python scripts/pilot_report.py --csv samajh_events.csv --lesson sample-chem-hi
"""
from __future__ import annotations

import argparse
import csv
import math
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

COLUMNS = ["event_id", "lesson_id", "participant", "phase", "concept", "item_id", "paragraph_id", "lang", "correct", "ms", "rung_before", "rung_after", "diagnosis", "arm", "unknown", "detail", "ts", "created_at"]


def load_rows(args) -> list[dict]:
    if args.csv:
        with open(args.csv, encoding="utf-8", newline="") as fh:
            return list(csv.DictReader(fh))
    con = sqlite3.connect(args.db)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(f"SELECT {', '.join(COLUMNS)} FROM events ORDER BY id")]
    con.close()
    return rows


def as_int(v, default=0) -> int:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return default


# ----------------------------------------------------------------- statistics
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
    if n == 0:
        return {"n": 0, "mean": None, "sd": None, "ci95": None, "t": None, "p": None}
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


def fmt_line(name: str, diffs: list[float], unit: str) -> str:
    s = paired_stats(diffs)
    if s["n"] == 0:
        return f"{name:<30} n=0"
    ci = f"[{s['ci95'][0]:+.1f}, {s['ci95'][1]:+.1f}]" if s["ci95"] else "n/a"
    p = f"p={s['p']:.3f}" if s["p"] is not None else "(no variance yet)"
    return f"{name:<30} n={s['n']:<3} mean {s['mean']:+.1f}{unit}  95% CI {ci}  {p}"


# -------------------------------------------------------------------- report
def pilot_pairs(rows: list[dict]) -> tuple[list[tuple], dict]:
    """Per (lesson, participant, arm): accuracy on pilot items and reading seconds."""
    acc: dict[tuple, dict] = defaultdict(lambda: {"n": 0, "correct": 0, "ms": 0, "reading_ms": 0, "reading_n": 0})
    for r in rows:
        if not r["arm"]:
            continue
        key = (r["lesson_id"], r["participant"] or "(anon)", r["arm"])
        if r["phase"] == "pilot":
            acc[key]["n"] += 1
            acc[key]["correct"] += as_int(r["correct"])
            acc[key]["ms"] += as_int(r["ms"])
        elif r["phase"] == "pilot_reading":
            acc[key]["reading_ms"] += as_int(r["ms"])
            acc[key]["reading_n"] += 1
    pairs = []
    for (lesson, participant, arm), a in acc.items():
        if arm != "samajh":
            continue
        b = acc.get((lesson, participant, "english"))
        if b and a["n"] and b["n"]:
            pairs.append((lesson, participant, a, b))
    return pairs, acc


def check_summary(rows: list[dict]) -> dict:
    out = {"participants": set(), "placement": [], "en": [0, 0], "hi": [0, 0], "language": 0, "concept": 0, "unknown": 0, "unknown_answers": 0, "climbs": 0, "blockers": defaultdict(int), "by_concept": defaultdict(lambda: {"language": 0, "concept": 0, "unknown": 0, "asked": 0})}
    placement: dict[tuple, list] = defaultdict(list)
    for r in rows:
        if r["phase"] == "blocker" and r.get("detail"):
            out["blockers"][r["detail"].strip().lower()] += 1
            continue
        if r["phase"] not in ("check", "placement"):
            continue
        out["participants"].add(r["participant"] or "(anon)")
        if r["phase"] == "placement":
            placement[(r["lesson_id"], r["participant"])].append(as_int(r["correct"]))
            continue
        lang = "hi" if r["lang"] == "hi" else "en"
        out[lang][0] += 1
        out[lang][1] += as_int(r["correct"])
        out["unknown_answers"] += as_int(r.get("unknown"))
        if r["diagnosis"] in ("language", "concept", "unknown"):
            out[r["diagnosis"]] += 1
            out["by_concept"][r["concept"]][r["diagnosis"]] += 1
        out["by_concept"][r["concept"]]["asked"] += 1
        if r["rung_before"] not in (None, "") and r["rung_after"] not in (None, "") and as_int(r["rung_after"]) > as_int(r["rung_before"]):
            out["climbs"] += 1
    out["placement"] = [sum(v) for v in placement.values()]
    return out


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

    rows = [r for r in load_rows(args) if not args.lesson or r["lesson_id"] == args.lesson]
    if not rows:
        print("No events found.")
        return 0

    print("== Pilot: Samajh arm versus English arm (paired within participant) ==")
    pairs, acc = pilot_pairs(rows)
    arms = sorted({k[2] for k in acc})
    for arm in arms:
        cells = [a for k, a in acc.items() if k[2] == arm]
        n_items = sum(a["n"] for a in cells)
        correct = sum(a["correct"] for a in cells)
        readers = [a for a in cells if a["reading_n"]]
        read_s = sum(a["reading_ms"] / a["reading_n"] for a in readers) / len(readers) / 1000 if readers else None
        print(f"  {arm:<8} participants {len(cells):<3} items {n_items:<4} accuracy {correct / n_items * 100 if n_items else 0:.1f}%" + (f"  mean reading {read_s:.0f} s" if read_s else ""))
    if pairs:
        acc_diff = [(a["correct"] / a["n"] - b["correct"] / b["n"]) * 100 for _, _, a, b in pairs]
        time_diff = [(a["ms"] / a["n"] - b["ms"] / b["n"]) / 1000 for _, _, a, b in pairs]
        read_diff = [(a["reading_ms"] / a["reading_n"] - b["reading_ms"] / b["reading_n"]) / 1000 for _, _, a, b in pairs if a["reading_n"] and b["reading_n"]]
        print(fmt_line("Accuracy, Samajh - English (pp)", acc_diff, ""))
        print(fmt_line("Seconds per item, Samajh - English", time_diff, "s"))
        if read_diff:
            print(fmt_line("Reading seconds, Samajh - English", read_diff, "s"))
        print("  Per participant (Samajh | English):")
        for lesson, participant, a, b in sorted(pairs, key=lambda x: (x[0], x[1])):
            print(f"    {lesson:<16} {participant:<10} {a['correct']}/{a['n']} | {b['correct']}/{b['n']}")
    else:
        print("  No participant has both arms yet; the paired comparison needs both.")

    print("\n== Check loop (what the diagnosis found) ==")
    c = check_summary(rows)
    if not c["participants"]:
        print("  No check or placement events yet.")
        return 0
    en, hi = c["en"], c["hi"]
    print(f"  participants {len(c['participants'])}   English items {en[0]} ({en[1] / en[0] * 100 if en[0] else 0:.0f}% right)   Hindi twins {hi[0]} ({hi[1] / hi[0] * 100 if hi[0] else 0:.0f}% right)")
    print(f"  language gaps {c['language']}   concept gaps {c['concept']}   not sure in either {c['unknown']}   'I don't know' answers {c['unknown_answers']}   rung climbs {c['climbs']}")
    if c["blockers"]:
        top = sorted(c["blockers"].items(), key=lambda kv: (-kv[1], kv[0]))[:12]
        print("  English words tapped as blockers: " + ", ".join(f"{w} ({n})" for w, n in top))
    if c["placement"]:
        print(f"  placement scores (of 5): {sorted(c['placement'])}")
    worst = sorted(c["by_concept"].items(), key=lambda kv: -(kv[1]["language"] + kv[1]["concept"]))[:8]
    if worst:
        print("  concepts by gaps found (language / concept / not sure / asked):")
        for name, v in worst:
            print(f"    {name:<36} {v['language']:>3} / {v['concept']:>3} / {v['unknown']:>3} / {v['asked']:>3}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
