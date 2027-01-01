#!/usr/bin/env python3
"""Repository screening (pre-audit) — stdlib only, read-only text scan.

Walks a checked-out repo as plain text (never executes its code) and
reports: file/LOC inventory, license + CI presence, dependency manifests,
test-file count, Solidity pragma versions, and line-level hits for
risky patterns (delegatecall, selfdestruct, tx.origin, assembly,
unchecked external calls, secret-shaped strings — locations only,
values are never printed).

Usage:
  python3 tools/repo_screen.py /path/to/repo

This is a screening, not a full audit and not a safety guarantee.
Pattern hits are leads for a human to triage, not findings by themselves.
"""
import argparse, json, os, re, sys
from collections import Counter

SKIP_DIRS = {".git", "node_modules", "vendor", "lib", "out", "cache", "artifacts", "__pycache__"}
TEXT_EXT = {".sol", ".js", ".ts", ".py", ".json", ".md", ".yml", ".yaml", ".toml", ".txt", ".sh"}
PATTERNS = {
    "delegatecall": r"\.delegatecall\s*\(",
    "selfdestruct": r"\bselfdestruct\s*\(",
    "tx_origin": r"\btx\.origin\b",
    "assembly": r"\bassembly\s*\{",
    "unchecked_call": r"\.call\s*\{|\.call\s*\(",
    "only_owner_gate": r"\bonlyOwner\b",
    "mint_function": r"\bfunction\s+mint\w*\s*\(",
    "todo_fixme": r"\b(TODO|FIXME|XXX)\b",
    "secret_shaped": r"(?i)(private[_-]?key|api[_-]?key|secret|password)\s*[:=]\s*['\"][^'\"]{8,}['\"]",
}
MANIFESTS = {"package.json", "foundry.toml", "hardhat.config.js", "hardhat.config.ts",
             "requirements.txt", "pyproject.toml", "Cargo.toml", "go.mod", "remappings.txt"}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("--max-hits", type=int, default=40)
    a = ap.parse_args()
    root = os.path.abspath(a.repo)

    files, loc, ext_count = 0, 0, Counter()
    hits = {k: [] for k in PATTERNS}
    pragmas, manifests, licenses, workflows = Counter(), [], [], []
    test_files = 0

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            path = os.path.join(dirpath, fn)
            rel = os.path.relpath(path, root)
            ext = os.path.splitext(fn)[1].lower()
            if fn in MANIFESTS:
                manifests.append(rel)
            if fn.upper().startswith(("LICENSE", "LICENCE", "COPYING")):
                licenses.append(rel)
            if rel.startswith(os.path.join(".github", "workflows")):
                workflows.append(rel)
            if re.search(r"(test|spec)", rel, re.I) and ext in TEXT_EXT:
                test_files += 1
            if ext not in TEXT_EXT:
                continue
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    lines = f.readlines()
            except OSError:
                continue
            files += 1
            loc += len(lines)
            ext_count[ext] += 1
            for i, line in enumerate(lines, 1):
                if ext == ".sol":
                    m = re.search(r"pragma\s+solidity\s+([^;]+);", line)
                    if m:
                        pragmas[m.group(1).strip()] += 1
                for name, pat in PATTERNS.items():
                    if len(hits[name]) < a.max_hits and re.search(pat, line):
                        # location only — never echo a matched secret value
                        hits[name].append(f"{rel}:{i}")

    result = {
        "tool": "0xDhim repo_screen.py v1 (screening, not a full audit)",
        "repo_path_basename": os.path.basename(root),
        "text_files_scanned": files, "lines_of_text": loc,
        "files_by_extension": dict(ext_count.most_common()),
        "license_files": sorted(licenses),
        "ci_workflows": sorted(workflows),
        "dependency_manifests": sorted(manifests),
        "test_files": test_files,
        "solidity_pragmas": dict(pragmas),
        "pattern_hits": {k: {"count_capped": len(v), "locations": v} for k, v in hits.items()},
        "note": "Hits are triage leads, not confirmed findings. Secret-shaped hits show location only.",
    }
    print(json.dumps(result, indent=2))
    return 0

if __name__ == "__main__":
    sys.exit(main())
