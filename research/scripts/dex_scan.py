#!/usr/bin/env python3
"""dex_scan.py — scan a baksmali output tree for a regex.

Usage:
    python3 dex_scan.py <smali_root> <regex> [--top N] [--path SUBSTR]

Prints matching line count, matching file count, and the top files.
--path filters by path substring (e.g. sporthealth/receive).
"""
import os
import re
import sys
from collections import Counter


def main() -> int:
    args = sys.argv[1:]
    if len(args) < 2:
        print(__doc__)
        return 1
    root, pattern = args[0], args[1]
    top = 20
    path_filter = None
    if "--top" in args:
        top = int(args[args.index("--top") + 1])
    if "--path" in args:
        path_filter = args[args.index("--path") + 1]

    rx = re.compile(pattern)
    hits = 0
    per_file = Counter()

    for dirpath, _dirs, names in os.walk(root):
        for name in names:
            if not name.endswith(".smali"):
                continue
            full = os.path.join(dirpath, name)
            if path_filter and path_filter not in full:
                continue
            try:
                with open(full, "r", errors="ignore") as fh:
                    c = sum(1 for line in fh if rx.search(line))
            except OSError:
                continue
            if c:
                hits += c
                per_file[full] = c

    print("hits: %d   files: %d" % (hits, len(per_file)))
    for path, count in per_file.most_common(top):
        print("%5d  %s" % (count, path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
