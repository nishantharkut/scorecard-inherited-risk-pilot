"""Compare the plain Scorecard API result with the ?nocache=1 result for sampled repositories.

?nocache=1 bypasses the CDN cache (ossf/scorecard-webapp#1087). Standard library only.
Usage: python tools/cdn_staleness.py SAMPLE_SIZE SEED data/*/repos.csv
"""

import concurrent.futures as cf
import csv
import json
import random
import sys
import urllib.error
import urllib.request

API = "https://api.securityscorecards.dev/projects/"


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "bear-pilot"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = json.load(response)
            return (
                response.status,
                body.get("date", "")[:10],
                body.get("score"),
                response.headers.get("Age", ""),
            )
    except urllib.error.HTTPError as error:
        return error.code, "", None, error.headers.get("Age", "")
    except OSError:
        return -1, "", None, ""


def check(repo):
    plain = fetch(API + repo)
    fresh = fetch(API + repo + "?nocache=1")
    return [repo, *plain, *fresh]


def main(size, seed, paths):
    repos = []
    for path in paths:
        with open(path, newline="") as handle:
            repos += [
                r["repo"]
                for r in csv.DictReader(handle)
                if r["status"].startswith("scored")
            ]
    sample = random.Random(seed).sample(sorted(set(repos)), min(size, len(set(repos))))
    with cf.ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(check, sample))
    writer = csv.writer(sys.stdout)
    writer.writerow(
        [
            "repo",
            "plain_status",
            "plain_date",
            "plain_score",
            "plain_age",
            "fresh_status",
            "fresh_date",
            "fresh_score",
            "fresh_age",
        ]
    )
    writer.writerows(rows)


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3:])
