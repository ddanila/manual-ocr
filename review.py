"""Align independent readings of the same region for human review."""

import argparse
import difflib
import json
import re
from pathlib import Path

from manual import digest


def align(anchor, alternative):
    """Keep punctuation and digits, including leading zeros and script changes."""
    words = list(re.finditer(r"\w+|[^\s\w]", anchor))
    a = [m.group() for m in words]
    b = re.findall(r"\w+|[^\s\w]", alternative)
    for tag, i, j, k, l in difflib.SequenceMatcher(
        None, a, b, autojunk=False
    ).get_opcodes():
        if tag == "equal":
            continue
        start = words[i].start() if i < len(words) else len(anchor)
        yield {
            "line": anchor.count("\n", 0, start) + 1,
            "offset": start,
            "before": a[max(0, i - 3) : i],
            "anchor": a[i:j],
            "reading": b[k:l],
            "after": a[j : j + 3],
        }


def queue(paths):
    if len(paths) < 2 or len(set(paths)) != len(paths):
        raise ValueError("Supply at least two distinct reading paths")
    base = paths[0].read_text(encoding="utf-8")
    entries = []
    for path in paths[1:]:
        for change in align(base, path.read_text(encoding="utf-8")):
            entries.append({"file": str(path), **change})
    return {
        "inputs": {str(p): digest(p) for p in paths},
        "review": sorted(entries, key=lambda r: r["offset"]),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("readings", nargs="+", type=Path)
    print(json.dumps(queue(p.parse_args().readings), ensure_ascii=False, indent=2))
