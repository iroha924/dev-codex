from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import tempfile
import unittest

# pre-commit から走ると、Git が渡した GIT_INDEX_FILE などを使い捨てのリポジトリの git まで引き継ぐので消す。
for variable in subprocess.run(
    ["git", "rev-parse", "--local-env-vars"], capture_output=True, text=True, encoding="utf-8",
).stdout.split():
    os.environ.pop(variable, None)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(rel):
    path = os.path.join(ROOT, *rel.split("/"))
    spec = importlib.util.spec_from_file_location(os.path.splitext(os.path.basename(path))[0], path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


prompt_lint = load("skills/prompt-lint/scripts/prompt_lint.py")


class PromptLintTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def write(self, name, data):
        path = os.path.join(self.dir.name, name)
        with open(path, "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
        return path

    def codes(self, path, **kw):
        findings, used = prompt_lint.check_file(path, **kw)
        return [f.code for f in findings], used

    def test_clean_markdown(self):
        codes, _ = self.codes(self.write("a.md", "# 見出し\n本文\n"))
        self.assertEqual(codes, [])

    def test_bom_and_mixed_newlines(self):
        codes, _ = self.codes(self.write("a.txt", b"\xef\xbb\xbfa\r\nb\n"))
        self.assertEqual(sorted(codes), ["bom", "mixed-newline"])

    def test_not_utf8(self):
        codes, _ = self.codes(self.write("a.txt", "日本語".encode("cp932")))
        self.assertEqual(codes, ["encoding"])

    def test_json_duplicate_key(self):
        codes, _ = self.codes(self.write("a.json", '{"a": 1, "a": 2}'))
        self.assertEqual(codes, ["duplicate-key"])

    def test_json_syntax(self):
        codes, _ = self.codes(self.write("a.json", '{"a": 1,}'))
        self.assertEqual(codes, ["json"])

    def test_jsonl_reports_line(self):
        path = self.write("a.jsonl", '{"a": 1}\n{"b": \n')
        findings, _ = prompt_lint.check_file(path)
        self.assertEqual([(f.code, f.line) for f in findings], [("json", 2)])

    def test_brace_unescaped_json_example(self):
        codes, _ = self.codes(self.write("a.md", '出力例: {"key": 1}\n'), var_style="brace")
        self.assertEqual(codes, ["template"])

    def test_brace_variables_and_undefined(self):
        path = self.write("a.md", "{user} さん、{{literal}} {ticket.id}\n")
        codes, used = self.codes(path, var_style="brace", defined={"user"})
        self.assertEqual(used, {"user", "ticket"})
        self.assertEqual(codes, ["undefined-var"])

    def test_brace_nested_format_spec(self):
        # format(value=1.25) は KeyError: 'width' になる
        codes, used = self.codes(self.write("a.txt", "{value:{width}.{precision}f}"), var_style="brace", defined={"value"})
        self.assertEqual(used, {"value", "width", "precision"})
        self.assertEqual(codes, ["undefined-var", "undefined-var"])

    def test_brace_positional(self):
        codes, _ = self.codes(self.write("a.txt", "値は {} です"), var_style="brace")
        self.assertEqual(codes, ["template"])

    def test_dollar(self):
        _, used = self.codes(self.write("a.txt", "$name と ${other} と $$"), var_style="dollar")
        self.assertEqual(used, {"name", "other"})
        codes, _ = self.codes(self.write("b.txt", "価格 $ 100"), var_style="dollar")
        self.assertEqual(codes, ["template"])

    def test_double_brace(self):
        _, used = self.codes(self.write("a.md", "{{ name }} / {{ item.title }}"), var_style="double-brace")
        self.assertEqual(used, {"name", "item.title"})
        codes, _ = self.codes(self.write("b.md", "{{ name }"), var_style="double-brace")
        self.assertEqual(codes, ["template"])

    def test_json_only_string_values_are_templates(self):
        path = self.write("a.json", json.dumps({"system": "{role} として答える", "n": 3}, ensure_ascii=False))
        codes, used = self.codes(path, var_style="brace")
        self.assertEqual((codes, used), ([], {"role"}))

    def test_main_exit_code(self):
        good = self.write("ok.md", "ok\n")
        bad = self.write("ng.json", "{")
        self.assertEqual(prompt_lint.main([good]), 0)
        self.assertEqual(prompt_lint.main([good, bad]), 1)


if __name__ == "__main__":
    unittest.main()
