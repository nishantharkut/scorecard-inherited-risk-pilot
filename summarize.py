#!/usr/bin/env python3
"""Print one table from the CSV files in results/ (dependencies only, the package itself is shown as "root").

Usage: python3 summarize.py [results_dir]
"""
import csv
import glob
import sys

folder = sys.argv[1] if len(sys.argv) > 1 else "results"
total = dict(deps=0, scored=0, no_result=0, no_repo=0, low=0, slash=0, canon=0, adv=0)
print(f"{'package':<36}{'root':>5}{'deps':>6}{'scored':>8}{'noRes':>6}{'noRepo':>7}{'<5':>5}{'slash':>6}{'name':>5}{'adv':>5}")
for path in sorted(glob.glob(f"{folder}/*.csv")):
    rows = list(csv.DictReader(open(path)))
    root = [r for r in rows if r["relation"] == "SELF"]
    deps = [r for r in rows if r["relation"] != "SELF"]
    scored = [r for r in deps if r["scorecard_status"].startswith("scored")]
    count = lambda status: sum(1 for r in deps if r["scorecard_status"] == status)
    low = sum(1 for r in scored if float(r["score"]) < 5)
    adv = sum(1 for r in deps if r["osv_advisories"] not in ("", "0"))
    name = path.split("/")[-1][:-4]
    print(f"{name:<36}{(root[0]['score'] or '-') if root else '-':>5}{len(deps):>6}{len(scored):>8}"
          f"{count('no_result'):>6}{count('no_repo'):>7}{low:>5}{count('scored_via_slash'):>6}{count('scored_via_canonical_name'):>5}{adv:>5}")
    for key, value in (("deps", len(deps)), ("scored", len(scored)), ("no_result", count("no_result")),
                       ("no_repo", count("no_repo")), ("low", low), ("slash", count("scored_via_slash")), ("canon", count("scored_via_canonical_name")), ("adv", adv)):
        total[key] += value
print()
print(f"dependencies: {total['deps']}, with a Scorecard score: {total['scored']}, no result: {total['no_result']}, "
      f"no GitHub repo linked: {total['no_repo']}")
print(f"scored below 5: {total['low']} of {total['scored']} ({100 * total['low'] / total['scored']:.0f}%)")
missing_naive = total["no_result"] + total["slash"] + total["canon"]
print(f"results that looked missing but were not: {total['slash'] + total['canon']} of {missing_naive} "
      f"({100 * (total['slash'] + total['canon']) / missing_naive:.1f}%)")
print(f"  recovered with a trailing slash: {total['slash']}, recovered with the exact GitHub name: {total['canon']}")
