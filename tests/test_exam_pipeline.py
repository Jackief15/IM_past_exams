"""Regression checks with isolated inputs. No project output is modified."""
import contextlib
import io
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from scripts import build_exam_db as builder, build_solution_db as sol_builder, export_exam as exporter

STAMP = "% Audited: 2026-12-24 | Tester | PDF+TikZ+Compile verified\n"
OK = "% [Audit-OK]\n"


def block(number="I-1", body="Question", count=1, kind="題組", units=None):
    units = units or ", ".join(list(builder.curriculum_catalog())[:count])
    return (r"\begin{examtag}{114}{測試}{MIS}" + f"{{{kind}}}{{{number}}}{{{units}}}"
            + "\\end{examtag}\n\\begin{exercise}\n" + body + "\n\\end{exercise}\n")


class PipelineTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        for module in (builder, exporter, sol_builder):
            mock = patch.object(module, "ROOT", self.root)
            mock.start()
            self.addCleanup(mock.stop)
        self.path = self.root / "tex/測試/X_114_MIS.tex"
        self.path.parent.mkdir(parents=True)
        self.catalog = builder.curriculum_catalog()

    def parse(self, source):
        issues = []
        exam, rows = builder.read_exam(self.path, self.catalog, issues, source=source)
        return exam, rows, [msg for _, _, level, msg in issues if level == "error"]

    def build(self, source):
        self.path.write_text(source, encoding="utf-8")
        exam, rows, errors = self.parse(source)
        self.assertFalse(errors)
        builder.build([exam], rows, self.catalog, None)

    def export(self, *flags):
        out = self.root / "test.tex"
        argv = ["export_exam.py", *flags, "-o", str(out)]
        with patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()):
            exporter.main()
        return out.read_text(encoding="utf-8")

    def test_roman_and_unique_numbers(self):
        for seq in [("I-1", "I-1"), ("I-1", "III-1"), ("II-1",), ("IIII-1",),
                    ("I-1", "II-1", "I-2"), ("I-.",)]:
            with self.subTest(seq=seq):
                self.assertTrue(self.parse("".join(block(n) for n in seq))[2])
        self.assertFalse(self.parse(block() + block("II-5") + block("III-a") + block("IV-1"))[2])

    def test_units(self):
        self.assertTrue(self.parse(OK + block(count=5))[2])
        for kind in builder.TYPES:
            self.assertEqual(self.parse(block(count=4, kind=kind))[1][0]["audit_status"], "flagged")
        for prefix, status in [(STAMP + OK, "verified"), (OK, "unverified"),
                               (STAMP + OK + "\n", "flagged"), (STAMP + OK + "% other\n", "flagged")]:
            self.assertEqual(self.parse(prefix + block(count=4))[1][0]["audit_status"], status)

    def test_audit_header(self):
        for invalid in ["% Audited: pending\n", STAMP.replace("12-24", "02-30"),
                        STAMP * 2, block() + STAMP, STAMP.replace("Tester", "<Model>")]:
            self.assertFalse(builder.audited_header(invalid))
        source = "%" + "X" * 1700 + "\n" + STAMP + block()
        self.assertTrue(builder.audited_header(source))
        self.assertEqual(self.parse(source)[1][0]["audit_status"], "verified")
        self.path.write_text(source)
        with patch.object(sys, "argv", ["builder", "--list-unaudited"]), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(builder.main(), 0)
        self.assertIn("待稽核：0", output.getvalue())

    def test_todo_text_cannot_be_certified(self):
        source = STAMP + block(body="% TODO-TEXT: page 3\npartial")
        self.assertFalse(builder.audited_header(source))
        self.assertTrue(self.parse(source)[2])

    def test_empty_math_figures_and_code(self):
        for text in ["% only comment", "$x", "$$x", r"\unclearfig{p}", r"\unclearfig{}{}",
                     "\\begin{lstlisting}\n\\end{lstlisting}"]:
            with self.subTest(text=text):
                self.assertTrue(self.parse(block(body=text))[2])
        text = r"""$a$ and \$5 % $ \unclearfig{p}{note}
\begin{lstlisting}
$ % \unclearfig{p}{code}
\end{lstlisting}"""
        _, rows, errors = self.parse(block(body=text))
        self.assertFalse(errors)
        self.assertFalse(rows[0]["has_unclear_fig"])
        self.assertTrue(rows[0]["has_code"])
        self.assertFalse(self.parse(block(body="\\begin{lstlisting}\nprint(1)\n\\end{lstlisting}"))[2])

    def test_unresolved_items_are_distinct(self):
        for text, has_fig in [(r"\unclearfig{p}{text {a}}", 1), ("visible\n% TODO-TEXT: p1", 0)]:
            row = self.parse(OK + block(body=text, count=4))[1][0]
            self.assertEqual(row["has_unclear_fig"], has_fig)
            self.assertEqual(row["audit_status"], "flagged")

    def test_source_export_ignores_stale_db_and_preserves_order(self):
        self.build(block(body="OLD"))
        source = block(body="NEW", kind="程式題") + block("I-2", "SECOND", kind="選擇題")
        self.path.write_text(source)
        result = self.export("--from-tex", str(self.path))
        self.assertIn(source, result)
        self.assertNotIn("OLD", result)
        self.assertEqual(self.path.read_text(), source)
        self.path.write_text(block(body="$x"))
        with self.assertRaises(SystemExit):
            self.export("--from-tex", str(self.path))

    def test_db_exclude_keeps_tex_but_not_database(self):
        mark = "% [DB-Exclude] 統計題\n"
        source = STAMP + block(body="FIRST") + mark + OK + block("I-2", "STATS", count=4) + block("I-3", "LAST")
        self.build(source)
        data = json.loads((self.root / "db/questions.json").read_text())
        self.assertEqual([r["question_id"] for r in data["questions"]], ["X_114_MIS__01", "X_114_MIS__03"])
        self.assertEqual(data["exams"][0]["question_count"], 2)
        with contextlib.closing(sqlite3.connect(self.root / "db/exams.sqlite")) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM questions").fetchone()[0], 2)
        self.assertIn("X_114_MIS__02", (self.root / "db/stats_report.md").read_text())
        self.assertIn("STATS", self.export("--from-tex", str(self.path)))
        for bad in [mark + "\n" + block(), "% [DB-Exclude]\n" + block(), block() + mark, mark + mark + block()]:
            with self.subTest(bad=bad):
                self.assertTrue(self.parse(bad)[2])

    def test_section_scope_and_hidden_units(self):
        self.build("\\subsection*{Choose one}\n" + block() + block("I-2") + block("II-1"))
        rows = json.loads((self.root / "db/questions.json").read_text())["questions"]
        self.assertEqual([r["section_instructions"] for r in rows], ["Choose one", "Choose one", ""])
        result = self.export("--db", str(self.root / "db/exams.sqlite"), "--units", "MIS-01",
                             "--hide-units", "--shuffle", "--seed", "91")
        self.assertEqual(result.count("Choose one"), 2)
        self.assertNotIn("MIS-01", result)
        self.assertNotIn(list(self.catalog)[0], result)
        self.assertNotIn("單元：", result)
        self.assertNotIn("全部試題", result)
        self.assertIn("IfFontExistsTF", result)

    def test_shared_scenario_is_printed_once(self):
        """第 1–2 題共用的情境要跟著題目匯出，第 3 題不受影響。"""
        story = "\\subsection*{選擇題}\n\n請閱讀以下陳述，並回答第 1—2 題。\n\nSTORY\n"
        self.build(story + "".join(block(f"I-{i}", f"Q{i}", kind="選擇題") for i in range(1, 4)) + block("II-1", "Q4"))
        db = ("--db", str(self.root / "db/exams.sqlite"))
        for flags in ((), ("--hide-tag",), ("--group-by", "exam"), ("--shuffle", "--seed", "3")):
            with self.subTest(flags=flags):
                result = self.export(*db, *flags)
                body = result[result.index(r"\begin{document}"):]
                self.assertEqual(body.count("STORY"), 1)
                self.assertLess(body.index("STORY"), min(body.index("\nQ1\n"), body.index("\nQ2\n")))
                first = 1 + body[:body.index("STORY")].count(r"\begin{exercise}")
                self.assertEqual(body.count("情境同第"), 1)
                self.assertIn(f"情境同第 {first} 題", body)
        self.assertNotIn("STORY", self.export(*db, "--types", "題組"))

    def test_heading_alone_is_not_a_scenario(self):
        self.assertIsNone(exporter.shared_scenario("\\subsection*{第 1--20 題為單選題}"))
        self.assertIsNone(exporter.shared_scenario(None))
        text, span = exporter.shared_scenario("\\subsection*{單選}\nanswer questions 1 to 25.")
        self.assertEqual((text, span), ("answer questions 1 to 25.", (1, 25)))

    def test_per_page_type_in_exam_order(self):
        self.build("".join(block(f"I-{i}", kind="選擇題") for i in range(1, 4)) + block("II-1"))
        result = self.export("--db", str(self.root / "db/exams.sqlite"), "--group-by", "exam",
                             "--per-page-type", "選擇題=2")
        parts = result.split(r"\end{exercise}")
        self.assertNotIn(r"\clearpage", parts[1])
        self.assertIn(r"\clearpage", parts[2])
        self.assertIn(r"\clearpage", parts[3])

    def test_review_summary(self):
        self.build(STAMP + OK + block(units="作業系統") + block("I-2", units="人工智慧"))
        summary = (self.root / "db/stats_report.md").read_text()
        self.assertIn("跨科單元標註待複核（1 筆）", summary)
        self.assertIn("跨科單元標註已確認例外（1 筆）", summary)
        with contextlib.closing(sqlite3.connect(self.root / "db/exams.sqlite")) as con:
            self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_exam_group_suffix_and_export(self):
        im_path = self.root / "tex/測試/X_114_ITC_IM.tex"
        tech_path = self.root / "tex/測試/X_114_ITC_TECH.tex"
        bad_path = self.root / "tex/測試/X_114_ITC_UNKNOWN.tex"
        itc_unit = "作業系統"
        def itc_block(num, body):
            return (f"\\begin{{examtag}}{{114}}{{測試}}{{ITC}}{{選擇題}}{{{num}}}{{{itc_unit}}}\\end{{examtag}}\n"
                    f"\\begin{{exercise}}\n{body}\n\\end{{exercise}}\n")
        im_src = itc_block("I-1", "IM_Q1") + itc_block("I-2", "IM_Q2")
        tech_src = itc_block("I-1", "TECH_Q1") + itc_block("I-2", "TECH_Q2")
        im_path.write_text(im_src, encoding="utf-8")
        tech_path.write_text(tech_src, encoding="utf-8")

        bad_issues = []
        builder.read_exam(bad_path, self.catalog, bad_issues, source=im_src)
        self.assertTrue(any(level == "error" for _, _, level, _ in bad_issues))

        issues = []
        im_exam, im_rows = builder.read_exam(im_path, self.catalog, issues, source=im_src)
        tech_exam, tech_rows = builder.read_exam(tech_path, self.catalog, issues, source=tech_src)
        self.assertFalse([m for _, _, lvl, m in issues if lvl == "error"])
        self.assertEqual(im_exam["exam_group"], "資管組")
        self.assertEqual(tech_exam["exam_group"], "科技組")
        self.assertEqual(im_rows[0]["problem_label"], "測試-114-ITC（資管組）-I-1")
        self.assertEqual(tech_rows[0]["problem_label"], "測試-114-ITC（科技組）-I-1")

        builder.build([im_exam, tech_exam], im_rows + tech_rows, self.catalog, None)
        data = json.loads((self.root / "db/questions.json").read_text(encoding="utf-8"))
        self.assertEqual({q["exam_group"] for q in data["questions"]}, {"資管組", "科技組"})

        db = ("--db", str(self.root / "db/exams.sqlite"))
        by_exam = self.export(*db, "--group-by", "exam")
        self.assertIn("測試-114年-計算機概論（資管組）", by_exam)
        self.assertIn("測試-114年-計算機概論（科技組）", by_exam)
        self.assertIn("{ITC（資管組）}", by_exam)
        self.assertIn("{ITC（科技組）}", by_exam)
        # Same school/year/subject groups must not interleave.
        self.assertLess(by_exam.index("IM_Q2"), by_exam.index("TECH_Q1"))

        only_tech = self.export(*db, "--groups", "TECH")
        self.assertIn("TECH_Q1", only_tech)
        self.assertNotIn("IM_Q1", only_tech)

    def test_export_refuses_protected_output_paths(self):
        original = block("I-1", "KEEP_ME")
        self.build(original)
        pdf_orig = self.root / "pdf/測試/X_114_MIS.pdf"
        pdf_orig.parent.mkdir(parents=True, exist_ok=True)
        pdf_bytes = b"%PDF-1.4 ORIGINAL%"
        pdf_orig.write_bytes(pdf_bytes)

        out_dir = self.root / "output"
        out_dir.mkdir(parents=True, exist_ok=True)
        pdf_link = out_dir / "trick.pdf"
        pdf_link.symlink_to(pdf_orig)
        tex_link = out_dir / "link.tex"
        tex_link.symlink_to(self.path)
        dir_link = out_dir / "link_dir"
        dir_link.symlink_to(self.path.parent)

        db = ("--db", str(self.root / "db/exams.sqlite"))
        for bad_target in (
            self.path,
            self.root / "TeX/測試/X_114_MIS.tex",
            self.root / "DB/exams.tex",
            self.root / "PDF/fake.pdf",
            self.root / "db/exams.tex",
            self.root / "resources/latex/preamble.tex",
            self.root / "docs/index.tex",
            out_dir / "trick.tex",
            tex_link,
            dir_link / "new.tex",
        ):
            with self.subTest(bad_target=bad_target), self.assertRaises(SystemExit):
                argv = ["export_exam.py", *db, "-o", str(bad_target)]
                with patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()):
                    exporter.main()
        with self.assertRaises(SystemExit):
            exporter.validate_output_path(out_dir / "trick.tex", will_compile=True)
        self.assertEqual(self.path.read_text(encoding="utf-8"), original)
        self.assertEqual(pdf_orig.read_bytes(), pdf_bytes)

    def test_concurrent_build_and_solution_import_serialized(self):
        source = block("I-1", "Q1") + block("I-2", "Q2")
        self.build(source)
        db_path = self.root / "db/exams.sqlite"
        updated = "2026-12-29T00:00:00Z"
        row1 = {
            "question_id": "X_114_MIS__01",
            "exam_id": "X_114_MIS",
            "final_answer_latex": "A",
            "key_concepts_json": "[]",
            "solution_latex": "Sol 1",
            "common_pitfalls": "",
            "verification_status": "verified",
            "notes": "",
            "updated_at": updated,
        }
        row2 = {
            "question_id": "X_114_MIS__02",
            "exam_id": "X_114_MIS",
            "final_answer_latex": "B",
            "key_concepts_json": "[]",
            "solution_latex": "Sol 2",
            "common_pitfalls": "",
            "verification_status": "verified",
            "notes": "",
            "updated_at": updated,
        }
        with contextlib.redirect_stdout(io.StringIO()):
            sol_builder.import_solutions(db_path, [row1], updated)

        exam, rows, errors = self.parse(source)
        self.assertFalse(errors)

        read_done = threading.Event()
        orig_preserve = builder.preserve_existing_solutions

        def slow_preserve(path, qids, *, timeout=5.0):
            res = orig_preserve(path, qids, timeout=timeout)
            read_done.set()
            time.sleep(0.15)
            return res

        thread_errors = []

        def run_build():
            try:
                builder.build([exam], rows, self.catalog, None)
            except BaseException as exc:  # pragma: no cover
                thread_errors.append(exc)

        def run_import():
            try:
                self.assertTrue(read_done.wait(timeout=3.0))
                with contextlib.redirect_stdout(io.StringIO()):
                    sol_builder.import_solutions(db_path, [row1, row2], updated)
            except BaseException as exc:  # pragma: no cover
                thread_errors.append(exc)

        with patch.object(builder, "preserve_existing_solutions", slow_preserve):
            t_build = threading.Thread(target=run_build)
            t_import = threading.Thread(target=run_import)
            t_build.start()
            t_import.start()
            t_build.join(timeout=10.0)
            t_import.join(timeout=10.0)

        self.assertFalse(thread_errors, f"Concurrent error: {thread_errors}")
        with contextlib.closing(sqlite3.connect(db_path)) as con:
            sql_rows = dict(con.execute("SELECT question_id, solution_latex FROM solutions").fetchall())
        json_data = json.loads((self.root / "db/solutions.json").read_text(encoding="utf-8"))
        json_rows = {s["question_id"]: s["solution_latex"] for s in json_data["solutions"]}
        self.assertEqual(sql_rows, {"X_114_MIS__01": "Sol 1", "X_114_MIS__02": "Sol 2"})
        self.assertEqual(json_rows, sql_rows)

    def test_build_aborts_when_existing_db_locked(self):
        self.build(block("I-1", "Q1"))
        db_path = self.root / "db/exams.sqlite"
        with contextlib.closing(sqlite3.connect(db_path)) as con:
            con.execute(
                "INSERT INTO solutions (question_id, exam_id, final_answer_latex, key_concepts_json, "
                "solution_latex, common_pitfalls, verification_status, notes, updated_at) "
                "VALUES ('X_114_MIS__01', 'X_114_MIS', 'A', '[]', 'proof', '', 'verified', '', '2026-12-29T00:00:00Z')"
            )
            con.commit()
            # Acquire an exclusive lock on existing DB to simulate concurrent writer/lock.
            con.isolation_level = None
            con.execute("BEGIN EXCLUSIVE")
            try:
                exam, rows, errors = self.parse(block("I-1", "Q1"))
                self.assertFalse(errors)
                orig = builder.preserve_existing_solutions
                with patch.object(builder, "preserve_existing_solutions",
                                  lambda p, qids: orig(p, qids, timeout=0.05)):
                    with self.assertRaises(RuntimeError):
                        builder.build([exam], rows, self.catalog, None)
            finally:
                con.execute("ROLLBACK")
        with contextlib.closing(sqlite3.connect(db_path)) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM solutions").fetchone()[0], 1)

    def test_keyword_escapes_like_wildcards(self):
        self.build(
            block("I-1", "Discount is 50\\% off.")
            + block("I-2", "Variable foo\\_bar value.")
            + block("I-3", "Plain question without specials.")
        )
        db = ("--db", str(self.root / "db/exams.sqlite"))
        pct = self.export(*db, "--keyword", "%")
        self.assertIn("Discount", pct)
        self.assertNotIn("Plain question", pct)
        und = self.export(*db, "--keyword", "_")
        self.assertIn("foo\\_bar", und)
        self.assertNotIn("Plain question", und)

    def test_export_strips_leading_qnum_and_source_comments(self):
        body = (
            "4. Consider the code:\n"
            "% [TikZ Redraw] Source: SECRET_EXAM_114.pdf, Page 1, Q4\n"
            "\\begin{lstlisting}\n"
            "% keep code comment\n"
            "\\end{lstlisting}\n"
            "Answer with 50\\% precision. % inline note"
        )
        self.build(block("I-4", body))
        db = ("--db", str(self.root / "db/exams.sqlite"))
        out = self.export(*db, "--hide-tag")
        self.assertNotIn("SECRET_EXAM_114", out)
        self.assertNotIn("inline note", out)
        self.assertNotIn("X_114_MIS__01", out)
        self.assertIn("% keep code comment", out)
        self.assertIn("50\\%", out)
        self.assertIn("\\begin{exercise}\nConsider the code:", out)

    def test_help(self):
        for module in (builder, exporter):
            with patch.object(sys, "argv", ["script", "--help"]), \
                    contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as exc:
                module.main()
            self.assertEqual(exc.exception.code, 0)


if __name__ == "__main__":
    unittest.main()
