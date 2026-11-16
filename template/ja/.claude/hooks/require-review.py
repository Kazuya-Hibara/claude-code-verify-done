#!/usr/bin/env python3
"""Stop hook: 見る役の合格の印が「今の差分」に対して無ければ、終わらせない。"""
import hashlib, json, pathlib, subprocess, sys

def block(reason):
    # 止める時は、終了コード 2 でなく stdout の JSON で理由を返す (訳は下の本文)
    print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))
    sys.exit(0)

inp = json.load(sys.stdin)
cwd = inp.get("cwd") or "."
top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd, capture_output=True, text=True).stdout.strip()
root = pathlib.Path(top or cwd)  # AI が下の dir に cd しても、repo の根で探す
diff = subprocess.run(["git", "diff", "HEAD"], cwd=root, capture_output=True).stdout
if not diff.strip():
    sys.exit(0)  # 変更が無い = 見る物が無い

now = hashlib.sha256(diff).hexdigest()
try:
    verdict = json.loads((root / ".review/verdict.json").read_text())
except (OSError, ValueError):
    verdict = {}

if verdict.get("diff_sha256") != now:
    block("見る役の判定が、今の差分に対してまだ出ていません。"
          "reviewer を呼んで、報告が返るまで待ってください。"
          "呼ぶ文には補足や例外を書かず、DONE.md と今の差分だけで判定させてください。")
if verdict.get("verdict") != "PASS":
    block("見る役の判定は FAIL です。直す点: " + " / ".join(verdict.get("must_fix", [])))
sys.exit(0)
