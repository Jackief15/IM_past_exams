"""題庫網站的回歸測試：LaTeX → HTML 轉換，以及 docs/app.js 的行為。不會修改專案檔案。"""
from pathlib import Path
import shutil
import subprocess
import unittest

from scripts import build_site as site

ROOT = Path(__file__).resolve().parents[1]
TABLE = "\\begin{tabular}{l|l}\n%s & right \\\\\n\\end{tabular}"
SPAN = r"\begin{array}{cc}\multicolumn{2}{c}{j}\\1&2\end{array}"


def convert(source):
    return site.Converter(site.Wanted()).convert(source)


def listing(options, body):
    return convert(f"\\begin{{lstlisting}}[{options}]\n{body}\n\\end{{lstlisting}}")


class ConverterTests(unittest.TestCase):
    def test_comment_after_line_break(self):
        self.assertEqual(convert("a\\\\% note\nb"), convert("a\\\\b"))
        self.assertEqual(convert("a\\\\ % note\nb"), convert("a\\\\ b"))
        self.assertIn("50% off", convert("50\\% off"))
        self.assertNotIn("note", convert("a\\\\\\\\% note\nb"))
        self.assertEqual(convert("a % note\n\nb"), convert("a\n\nb"))

    def test_math_inside_table_cells(self):
        for math in ("$$a & b$$", r"$$a \\ b$$", r"\[a \\ b\]", r"\(a & b\)", r"$\text{x $y$ & z}$", r"$a\\$"):
            with self.subTest(math=math):
                out = convert(TABLE % math)
                self.assertEqual((out.count("<td"), out.count("<tr")), (2, 1))
                self.assertIn("right", out)
        for broken in ("$a", "$$a", r"\[a", r"\(a"):
            with self.subTest(broken=broken), self.assertRaises(site.ConvertError):
                convert(TABLE % broken)

    def test_every_figure_looked_up_is_registered(self):
        for source in (f"${SPAN}$", f"$$A = {SPAN}$$", f"\\[A = {SPAN} + 1\\]",
                       "\\begin{tikzpicture}\\draw (0,0);\\end{tikzpicture}"):
            with self.subTest(source=source):
                wanted = site.Wanted()
                site.Converter(wanted).convert(source)
                self.assertEqual(len(wanted), 1)
                figures = {name: "x.svg" for name in wanted}  # 一般 dict：查不到就會 KeyError
                self.assertIn("figures/x.svg", site.Converter(figures).convert(source))

    def test_starred_subsection(self):
        self.assertEqual(convert("\\subsection*{T} x"), convert("\\subsection{T} x"))

    def test_resizebox_keeps_only_its_content(self):
        table = TABLE % "left"
        self.assertEqual(convert(f"\\resizebox{{\\linewidth}}{{!}}{{%\n{table}%\n}}"), convert(table))

    def test_shortstack_breaks_lines_inside_one_cell(self):
        out = convert(TABLE % r"\shortstack{甲\\乙}")
        self.assertEqual((out.count("<td"), out.count("<tr")), (2, 1))
        self.assertIn("甲<br>乙</span>", out)

    def test_listing_escapes(self):
        for options in ("mathescape=true", "mathescape", "language=C, mathescape = true"):
            self.assertIn('<span class="math">\\leq</span>', listing(options, "a $\\leq$ b"))
        for options in ("mathescape=false", "language=C"):
            self.assertIn("$x$", listing(options, "a $x$ b"))
        for options, code in (("escapeinside={(*@}{@*)}", "(*@\\textbf{x}@*)"), ("escapeinside=||", "|\\textbf{x}|"),
                              ("escapeinside={||}", "|\\textbf{x}|"), ("escapeinside={{<@}{@>}}", "<@\\textbf{x}@>"),
                              ("escapeinside={\\%*}{*)}", "%*\\textbf{x}*)")):
            with self.subTest(options=options):
                self.assertEqual(listing(options, f"a {code} < b"), '<pre class="code">a <b>x</b> &lt; b</pre>')
        both = listing("mathescape, escapeinside={(*@}{@*)}", "$n$ (*@\\textbf{x}@*)")
        self.assertIn('<span class="math">n</span> <b>x</b>', both)


@unittest.skipUnless(shutil.which("node"), "需要 node 才能測試 docs/app.js")
class AppTests(unittest.TestCase):
    def test_app_js(self):
        run = subprocess.run(["node", str(ROOT / "tests/site_app_check.js")], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
