#!/usr/bin/env python3
"""Stop hook: do not let Claude finish unless the reviewer's PASS covers the current diff."""
import hashlib, json, pathlib, subprocess, sys

def block(reason):
    # Block with JSON on stdout, not exit code 2 (see "Why not exit code 2")
    print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))
    sys.exit(0)

inp = json.load(sys.stdin)
cwd = inp.get("cwd") or "."
top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd, capture_output=True, text=True).stdout.strip()
root = pathlib.Path(top or cwd)  # look at the repo root even if Claude has cd'd into a subdirectory
diff = subprocess.run(["git", "diff", "HEAD"], cwd=root, capture_output=True).stdout
if not diff.strip():
    sys.exit(0)  # no changes = nothing to review

now = hashlib.sha256(diff).hexdigest()
try:
    verdict = json.loads((root / ".review/verdict.json").read_text())
except (OSError, ValueError):
    verdict = {}

if verdict.get("diff_sha256") != now:
    block("The reviewer has not yet given a verdict on the current diff. "
          "Call the reviewer and wait until its report comes back. "
          "Do not add notes or exceptions when you call it; have it judge from DONE.md and the current diff only.")
if verdict.get("verdict") != "PASS":
    block("The reviewer's verdict is FAIL. Must fix: " + " / ".join(verdict.get("must_fix", [])))
sys.exit(0)
