"""Write or verify data/MANIFEST.sha256, the SHA-256 of every file under data/.

Usage:
  python tools/manifest.py write
  python tools/manifest.py check
"""

import hashlib
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
MANIFEST = DATA / "MANIFEST.sha256"


def digests() -> dict[str, str]:
    out = {}
    for path in sorted(DATA.rglob("*")):
        if path.is_file() and path != MANIFEST:
            out[path.relative_to(DATA).as_posix()] = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
    return out


def main(command: str) -> int:
    current = digests()
    if command == "write":
        MANIFEST.write_text("".join(f"{h}  {name}\n" for name, h in current.items()))
        print(f"wrote {len(current)} hashes to {MANIFEST}")
        return 0
    recorded = dict(
        reversed(line.split("  ", 1)) for line in MANIFEST.read_text().splitlines()
    )
    changed = sorted(n for n in current if recorded.get(n) != current[n])
    missing = sorted(set(recorded) - set(current))
    for name in changed:
        print(f"changed or new: {name}")
    for name in missing:
        print(f"missing: {name}")
    print(f"{len(current)} files checked, {len(changed) + len(missing)} problems")
    return 1 if changed or missing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "check"))
