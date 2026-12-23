import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from verbatim import parse, resolve, rules
from verbatim.cli import main

FIX = Path(__file__).parent / "fixtures"


def read(name):
    return (FIX / name).read_text(encoding="utf-8")


class ParseTest(unittest.TestCase):
    def test_blocks_carry_level_and_text(self):
        bs = parse.blocks("前言\n# 大标题\n## 小节\n正文\n### 更小\nx")
        self.assertEqual([b.level for b in bs], [1, 1, 2, 3])
        self.assertEqual(bs[0].title, "(前言)")  # 首个标题前的内容
        self.assertEqual(bs[1].title, "大标题")

    def test_heading_title_parsed(self):
        bs = parse.blocks("## 证据锚定\n正文")
        self.assertEqual(bs[0].title, "证据锚定")

    def test_citation_extracted(self):
        bs = parse.blocks("## a\n见（「原文片段」d.json#/0/x）\n")
        c = bs[0].citations[0]
        self.assertEqual(c.quote, "原文片段")
        self.assertEqual(c.target, "d.json#/0/x")
        self.assertEqual(c.line_no, 2)

    def test_double_angle_quotes(self):
        bs = parse.blocks("## a\n见（<<原文片段>>d.json#/0/x）\n")
        self.assertEqual(bs[0].citations[0].quote, "原文片段")

    def test_skip_marker(self):
        bs = parse.blocks("## a `verbatim:skip`\nx")
        self.assertTrue(bs[0].skipped)

    def test_split_target(self):
        self.assertEqual(parse.split_target("d.json#/0/x"), ("d.json", "/0/x"))
        self.assertEqual(parse.split_target("d.txt"), ("d.txt", ""))

    def test_segment_drops_empties(self):
        self.assertEqual(parse.segment("甲……乙…丙"), ["甲", "乙", "丙"])

    def test_normalize_collapses_and_nfkc(self):
        self.assertEqual(parse.normalize("ａ   b\n c"), "a b c")


class CompareTest(unittest.TestCase):
    def test_exact(self):
        self.assertTrue(resolve.compare("每轮重注入计划", "xx 每轮重注入计划 yy").ok)

    def test_whitespace_insensitive(self):
        self.assertTrue(resolve.compare("每轮 重注入", "每轮\n重注入").ok)

    def test_fullwidth_insensitive(self):
        self.assertTrue(resolve.compare("No shadows", "Ｎｏ shadows").ok)

    def test_missing(self):
        m = resolve.compare("每轮重注入方案", "每轮重注入计划")
        self.assertFalse(m.ok)
        self.assertIn("找不到", m.detail)

    def test_ellipsis_in_order(self):
        self.assertTrue(resolve.compare("先诊断…压工序", read("notes.txt")).ok)

    def test_ellipsis_out_of_order(self):
        m = resolve.compare("压工序…先诊断", read("notes.txt"))
        self.assertFalse(m.ok)
        self.assertIn("顺序", m.detail)

    def test_empty_quote(self):
        self.assertFalse(resolve.compare("…", "abc").ok)


class ResolveTest(unittest.TestCase):
    def test_json_pointer(self):
        self.assertEqual(
            resolve.resolve(FIX, "sources.json#/0/title"), "planning-with-files"
        )

    def test_pointer_escape(self):
        d = Path(tempfile.mkdtemp())
        (d / "o.json").write_text(json.dumps({"a/b": "斜杠键"}), encoding="utf-8")
        self.assertEqual(resolve.resolve(d, "o.json#/a~1b"), "斜杠键")

    def test_bad_pointer_raises(self):
        with self.assertRaises(resolve.ResolveError) as ctx:
            resolve.resolve(FIX, "sources.json#/0/nope")
        self.assertEqual(ctx.exception.kind, "pointer")

    def test_non_string_raises_type(self):
        with self.assertRaises(resolve.ResolveError) as ctx:
            resolve.resolve(FIX, "sources.json#/0")
        self.assertEqual(ctx.exception.kind, "type")

    def test_traversal_blocked(self):
        with self.assertRaises(resolve.ResolveError) as ctx:
            resolve.resolve(FIX, "../../../../../../etc/hostname")
        self.assertEqual(ctx.exception.kind, "missing")


class RulesTest(unittest.TestCase):
    def run_on(self, name, **kw):
        return rules.check_markdown(FIX, read(name), **kw)

    def codes(self, rep):
        return [f.code for f in rep.findings]

    def test_good_is_clean(self):
        rep = self.run_on("good.md")
        self.assertEqual(rep.errors, 0)
        self.assertEqual(rep.score, 100)
        self.assertEqual(rep.citations, 2)

    def test_altered_quote_flagged(self):
        rep = self.run_on("altered.md")
        self.assertIn("V104", self.codes(rep))
        self.assertEqual(rep.errors, 1)

    def test_ellipsis_doc_passes(self):
        rep = self.run_on("ellipsis.md")
        self.assertEqual(rep.errors, 0)

    def test_bad_pointer(self):
        self.assertIn("V103", self.codes(self.run_on("badpoint.md")))

    def test_missing_file(self):
        self.assertIn("V102", self.codes(self.run_on("missing.md")))

    def test_block_without_citation(self):
        rep = self.run_on("nocite.md")
        self.assertIn("V101", self.codes(rep))

    def test_no_citation_anywhere(self):
        rep = rules.check_markdown(FIX, "# t\n\n## a\n一句话。\n")
        self.assertIn("V202", self.codes(rep))

    def test_short_quote_warns(self):
        rep = self.run_on("shortquote.md")
        self.assertIn("V105", self.codes(rep))
        self.assertEqual(rep.errors, 0)

    def test_duplicate_quote_warns(self):
        self.assertIn("V106", self.codes(self.run_on("dupe.md")))

    def test_filler_density_warns(self):
        rep = rules.check_markdown(
            FIX, "## a\n这非常深入，十分全面，相当显著，整体有效。\n"
        )
        self.assertIn("V201", self.codes(rep))

    def test_h1_is_not_checked(self):
        rep = rules.check_markdown(
            FIX, "# 只有标题\n\n## 有引用\n（「每轮重注入计划」sources.json#/0/note）\n"
        )
        self.assertEqual(rep.checked_blocks, 1)
        self.assertEqual(rep.errors, 0)

    def test_skip_marker_honoured(self):
        rep = self.run_on("skipme.md")
        self.assertEqual(rep.checked_blocks, 1)
        self.assertEqual(rep.errors, 0)

    def test_score_floor(self):
        rep = rules.check_markdown(FIX, "# t\n\n## a\n## b\n## c\n")
        self.assertLess(rep.score, 70)


class CliTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        for f in FIX.iterdir():
            shutil.copy(f, self.dir / f.name)

    def call(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue() + err.getvalue()

    def test_good_exit0(self):
        self.assertEqual(self.call(str(self.dir / "good.md"))[0], 0)

    def test_error_exit1(self):
        self.assertEqual(self.call(str(self.dir / "altered.md"))[0], 1)

    def test_warn_only_passes_unless_strict(self):
        self.assertEqual(self.call(str(self.dir / "shortquote.md"))[0], 0)
        self.assertEqual(self.call(str(self.dir / "shortquote.md"), "--strict")[0], 1)

    def test_missing_markdown_exit2(self):
        self.assertEqual(self.call(str(self.dir / "nope.md"))[0], 2)

    def test_json_report(self):
        code, out = self.call(str(self.dir / "altered.md"), "--json")
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertGreaterEqual(data["errors"], 1)
        self.assertTrue(data["failed"])

    def test_min_score_flag(self):
        code, _ = self.call(str(self.dir / "shortquote.md"), "--min-score", "100")
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
