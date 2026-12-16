"""对 inline 假绿候选做运行时复核：import 该文件，看有没有任何「判据行」真的被执行。

判据行 = 该文件里含 `assert` 语句的行 + 含 `check/ok/ck/fail/assert_/expect` 调用的行。
用 sys.settrace 记录 import 期在本文件内执行过的行号，与之求交。

交集为空 且 testrun 判 inline PASS ⇒ 该文件在门禁里是绿的，但一条判据都没跑（假绿）。
用法：python3 reports/uf_scan_2026-14/inline_green_verify.py <test_xxx.py> [...]
"""
import ast
import importlib.util
import io
import json
import os
import sys
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from testrun import _MAIN_JUDGE  # noqa: E402
from inline_green_audit import _judging_funcs, _calls_in  # noqa: E402


sys.path.insert(0, os.path.join(ROOT, "reports", "uf_scan_2026-14"))


def judge_lines(tree):
    judging = _judging_funcs(tree)
    lines = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assert):
            lines.add(node.lineno)
        elif isinstance(node, ast.Raise) and "SystemExit" in ast.unparse(node):
            lines.add(node.lineno)
        elif isinstance(node, ast.Call):
            f0 = node.func
            if (getattr(f0, "attr", "") in ("append", "add")
                    and getattr(getattr(f0, "value", None), "id", "").upper().endswith("FAIL")):
                lines.add(node.lineno)
            f = node.func
            nm = getattr(f, "id", "") or getattr(f, "attr", "")
            if nm in _MAIN_JUDGE or nm in judging:
                lines.add(node.lineno)
    return lines


def main():
    out = []
    args = [a for a in sys.argv[1:] if not a.startswith("--") and a != "--json"]
    if "--json" in sys.argv:
        args = [a for a in args if a != sys.argv[sys.argv.index("--json") + 1]]
    for arg in args:
        path = os.path.join(ROOT, "tests", arg)
        src = io.open(path, encoding="utf-8", errors="replace").read()
        try:
            tree = ast.parse(src)
        except SyntaxError as e:
            out.append({"file": arg, "verdict": "SYNTAX", "why": str(e)})
            continue
        want = judge_lines(tree)
        hit = set()

        def tracer(frame, event, arg):
            if event == "line" and frame.f_code.co_filename == path:
                if frame.f_lineno in want:
                    hit.add(frame.f_lineno)
            return tracer

        name = "vt_" + arg[:-3]
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        old = sys.gettrace()
        _buf, _out = io.StringIO(), sys.stdout
        sys.settrace(tracer)
        err = None
        try:
            sys.stdout = _buf                              # 被测文件的 print 不污染结果
            spec.loader.exec_module(mod)
        except BaseException:                                   # noqa: BLE001
            err = traceback.format_exc().strip().split("\n")[-1][:160]
        finally:
            sys.stdout = _out
            sys.settrace(old)
        out.append({"file": arg, "judge_lines": len(want), "executed": len(hit),
                    "import_error": err,
                    "verdict": ("假绿确认" if (want and not hit and not err) else
                                ("import 即抛" if err else "有判据执行"))})
    if "--json" in sys.argv:
        dst = sys.argv[sys.argv.index("--json") + 1]
        with open(dst, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=1)
        print("写入", dst)
    else:
        print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()