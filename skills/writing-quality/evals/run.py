#!/usr/bin/env python3
"""仕込んだ欠陥を check_draft_constraints.py が拾えるかを測る。

  python3 evals/run.py

fixture の無い検査は、次のバージョンで黙って落ちても気付けない。検査を足したら
cases.json に planted_defect 付きの fixture を先に置くこと。
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "scripts" / "check_draft_constraints.py"
FIXTURES = HERE / "fixtures"


def main() -> int:
    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))["cases"]
    failed = 0

    for case in cases:
        cmd = [sys.executable, str(SCRIPT), str(FIXTURES / case["draft"])]
        if case.get("template"):
            cmd += ["--template", str(FIXTURES / case["template"])]
        if case.get("max_chars") is not None:
            cmd += ["--max-chars", str(case["max_chars"])]

        proc = subprocess.run(cmd, capture_output=True, text=True)
        out = proc.stdout + proc.stderr
        problems = []

        if proc.returncode != case["expect_exit"]:
            problems.append(f"exit {proc.returncode}（期待 {case['expect_exit']}）")

        want_warnings = case.get("expect_warnings")
        if want_warnings is not None:
            got = out.count("warning:")
            if got != want_warnings:
                problems.append(f"warning {got} 件（期待 {want_warnings} 件）")

        needles = case.get("expect_in_output") or []
        for needle in [needles] if isinstance(needles, str) else needles:
            if needle not in out:
                problems.append(f"出力に「{needle}」が無い")
        for banned in case.get("expect_not_in_output") or []:
            if banned in out:
                problems.append(f"出力に「{banned}」がある")

        mark = "✗" if problems else "✓"
        print(f"{mark} {case['id']}")
        if case.get("planted_defect"):
            print(f"    仕込んだ欠陥: {case['planted_defect']}")
        for p in problems:
            print(f"    {p}")
            failed += 1
        if problems:
            print("    --- 実際の出力 ---")
            for line in out.strip().splitlines():
                print(f"    {line}")

    print(f"\n{len(cases)} 件中 {failed} 件の不一致")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
