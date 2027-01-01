#!/usr/bin/env python3
"""把 db/questions.json 轉成可離線開啟的靜態網站資料（docs/data、docs/figures）。

- LaTeX 題目 → HTML（清單、表格、程式碼），數學式保留給前端 KaTeX。
- TikZ 圖 → SVG（xelatex + dvisvgm），以內容雜湊快取，只重轉有變動的圖。
- 遇到不認得的指令或環境會列出題號並以非零狀態結束，避免網頁默默漏字。

用法：python3 scripts/build_site.py
"""

import hashlib
import html
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_exam_db as builder  # noqa: E402
import export_exam as exporter  # noqa: E402

SITE = ROOT / "docs"  # GitHub Pages 只能從分支的根目錄或 docs/ 發布
RESOURCES = exporter.RESOURCES_DIR
CJK = r"\u2e80-\u303f\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff\uff00-\uffef"
SIZES = {"tiny", "scriptsize", "footnotesize", "small", "normalsize", "large"}
SWITCHES = {"bfseries": "b", "boldmath": "b", "itshape": "i", "ttfamily": "tt", "sffamily": "sf"}
WRAPPERS = {
    "textbf": ("<b>", "</b>"), "textit": ("<i>", "</i>"), "emph": ("<i>", "</i>"),
    "underline": ("<u>", "</u>"), "textsuperscript": ("<sup>", "</sup>"),
    "textsubscript": ("<sub>", "</sub>"), "pk": ("<u><b>", "</b></u>"),
    "fk": ("<i>", "</i>"), "mbox": ('<span class="nb">', "</span>"),
    "text": ("", ""), "textrm": ("", ""), "textsf": ("", ""),
    "phantom": ('<span class="phantom">', "</span>"),
}
SYMBOLS = {
    "ldots": "…", "dots": "…", "textbullet": "•", "textasciigrave": "`",
    "textasciicircum": "^", "textasciitilde": "~", "textbackslash": "\\",
    "textquotedbl": '"', "texttrademark": "™", "quad": "\u2003", "qquad": "\u2003\u2003",
    "i": "ı", "textbar": "|", "textless": "<", "textgreater": ">", "textcurrency": "¤",
    "blank": None,
}
IGNORED = {"noindent", "centering", "raggedright", "relax", "hline", "hfill", "arraybackslash", "leavevmode"}
ACCENTS = {'"': "\u0308", "^": "\u0302", "'": "\u0301", "`": "\u0300"}


class ConvertError(ValueError):
    pass


def group_end(text, start, open_ch="{", close_ch="}"):
    """Index just past the group opening at text[start], honouring escapes and nesting."""
    depth, i = 0, start
    while i < len(text):
        ch = text[i]
        if ch == "\\":
            i += 2
            continue
        if open_ch == "[" and ch == "{":
            i = group_end(text, i)
            continue
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    raise ConvertError(f"括號未成對：{text[start:start + 40]!r}")


def env_end(text, name, start):
    """(content_end, after) for \\begin{name} whose content starts at start."""
    depth = 1
    for m in re.compile(r"\\(begin|end)\{" + re.escape(name) + r"\}").finditer(text, start):
        depth += 1 if m[1] == "begin" else -1
        if not depth:
            return m.start(), m.end()
    raise ConvertError(f"環境未關閉：{name}")


MATH_MARKS = {"$$": "$$", "$": "$", "\\(": "\\)", "\\[": "\\]"}


def math_span(text, start):
    """(content_start, content_end, after, display) for the math opening at text[start]."""
    mark = next(m for m in MATH_MARKS if text.startswith(m, start))
    begin = i = start + len(mark)
    while i < len(text):
        if text.startswith(MATH_MARKS[mark], i):
            return begin, i, i + len(MATH_MARKS[mark]), mark in ("$$", "\\[")
        if text[i] == "\\":
            i += 2
        elif text[i] == "{":
            i = group_end(text, i)
        else:
            i += 1
    raise ConvertError(f"數學式未關閉：{text[start:start + 40]!r}")


def escape_marks(opts):
    """listings 的 escapeinside：{(*@}{@*)}、{{(*@}{@*)}} 或 || 兩種寫法 → (開, 關)。"""
    m = re.search(r"\bescapeinside\s*=\s*", opts)
    if not m:
        return None
    rest = opts[m.end():]
    if rest.startswith("{{"):
        rest = rest[1:group_end(rest, 0) - 1]
    if rest.startswith("{"):
        end = group_end(rest, 0)
        first, rest = rest[1:end - 1], rest[end:]
        if rest.startswith("{"):
            marks = first, rest[1:group_end(rest, 0) - 1]
        else:
            marks = first[:1], first[1:]
    else:
        marks = rest[:1], rest[1:2]
    marks = tuple(re.sub(r"\\(.)", r"\1", mark) for mark in marks)
    if not all(marks):
        raise ConvertError(f"看不懂 escapeinside 設定：{opts!r}")
    return marks


def number_label(style, n):
    if style in "aA":
        return chr(ord(style) + n - 1)
    if style in "iI":
        roman = ""
        for value, sym in ((10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
            while n >= value:
                roman, n = roman + sym, n - value
        return roman.upper() if style == "I" else roman
    return str(n)


class Converter:
    """One question body → HTML. Nodes are ('i', inline) / ('b', block) / ('p', break)."""

    def __init__(self, figures):
        self.figures = figures
        self.held = []

    def convert(self, source):
        return self.blocks(self.protect(source))

    # --- verbatim protection and comments -------------------------------------------------
    def hold(self, kind, *data):
        self.held.append((kind, *data))
        return f"\x01{len(self.held) - 1}\x02"

    def protect(self, text):
        pattern = re.compile(
            r"\\begin\{(lstlisting|verbatim|tikzpicture)\}(.*?)\\end\{\1\}"
            r"|(?<!\\)((?:\\\\)*)%[^\n]*(?:\n(?![ \t]*\n)[ \t]*)?", re.S)

        def swap(m):
            if not m[1]:
                return m[3]  # 換行 \\\\ 要留下，只拿掉後面的註解
            if m[1] == "tikzpicture":
                return self.hold("tikz", m[0])
            body, opts = m[2], ""
            if m[1] == "lstlisting" and body.startswith("["):
                end = group_end(body, 0, "[", "]")
                opts, body = body[1:end - 1], body[end:]
            return self.hold("code", body, opts)

        return pattern.sub(swap, text)

    def held_html(self, index):
        kind, *data = self.held[index]
        if kind == "tikz":
            return f'<img class="fig" src="figures/{self.figures[data[0]]}" alt="題目附圖" loading="lazy">'
        body, opts = data
        body = re.sub(r"^[ \t]*\n", "", body).rstrip()
        body = body.expandtabs(4)
        escapes = []  # (樣式, 轉換方式)：listings 內仍要當 LaTeX 處理的片段
        if re.search(r"\bmathescape\b(?!\s*=\s*false)", opts):
            escapes.append((r"(?<!\\)\$(.*?)(?<!\\)\$", self.math))
        marks = escape_marks(opts)
        if marks:
            escapes.append((f"{re.escape(marks[0])}(.*?){re.escape(marks[1])}", self.inline))
        out, last = "", 0
        if escapes:
            for m in re.finditer("|".join(rx for rx, _ in escapes), body):
                out += html.escape(body[last:m.start()]) + escapes[m.lastindex - 1][1](m[m.lastindex])
                last = m.end()
        out += html.escape(body[last:])
        if "numbers=left" in opts:
            out = "".join(f'<span class="ln">{line}</span>\n' for line in out.split("\n")).rstrip("\n")
            return f'<pre class="code numbered">{out}</pre>'
        return f'<pre class="code">{out}</pre>'

    # --- node assembly --------------------------------------------------------------------
    def blocks(self, text, tt=False):
        out, run, paragraphs = [], [], []

        def flush():
            joined = re.sub(r"^(?:\s|<br>)+|(?:\s|<br>)+$", "", "".join(run))
            run.clear()
            if joined:
                paragraphs.append(len(out))
                out.append(joined)

        for kind, value in self.parse(text, tt):
            if kind == "i":
                run.append(value)
            else:
                flush()
                if kind == "b":
                    out.append(value)
        flush()
        if len(out) == 1 and paragraphs:
            return out[0]
        for k in paragraphs:
            out[k] = f"<p>{out[k]}</p>"
        return "".join(out)

    def inline(self, text, tt=False):
        nodes = self.parse(text, tt)
        if any(kind == "b" for kind, _ in nodes):
            raise ConvertError(f"行內位置出現區塊內容：{text[:60]!r}")
        return "".join(v if kind == "i" else " " for kind, v in nodes)

    def math(self, tex, display=False):
        if r"\multicolumn" in tex:  # KaTeX has no \multicolumn; use a LaTeX-rendered SVG
            return (f'<img class="fig" src="figures/{self.figures[matrix_source(tex)]}" '
                    'alt="題目附矩陣" loading="lazy">')
        cls = "math display" if display else "math"
        return f'<span class="{cls}">{html.escape(tex.strip(), quote=False)}</span>'

    @staticmethod
    def words(text, tt):
        if not tt:
            text = text.replace("---", "—").replace("--", "–")
            text = text.replace("``", "“").replace("''", "”").replace("`", "‘").replace("'", "’")
        # xeCJK drops spaces between CJK characters; browsers would show them.
        text = re.sub(rf"(?<=[{CJK}])\s+(?=[{CJK}])", "", text)
        return html.escape(text.replace("~", "\u00a0"), quote=False)

    def parse(self, s, tt=False):
        nodes, i, n = [], 0, len(s)

        def add(value):
            nodes.append(("i", value))

        def arg():
            nonlocal i
            while i < n and s[i] in " \n\t":
                i += 1
            if i < n and s[i] == "{":
                end = group_end(s, i)
                value, i = s[i + 1:end - 1], end
                return value
            raise ConvertError(f"缺少參數：{s[max(0, i - 30):i + 20]!r}")

        def optional():
            nonlocal i
            if i < n and s[i] == "[":
                end = group_end(s, i, "[", "]")
                value, i = s[i + 1:end - 1], end
                return value
            return None

        while i < n:
            ch = s[i]
            if ch == "\x01":
                end = s.index("\x02", i)
                nodes.append(("b", self.held_html(int(s[i + 1:end]))))
                i = end + 1
            elif ch == "$":
                begin, end, i, display = math_span(s, i)
                add(self.math(s[begin:end], display))
            elif ch == "{":
                end = group_end(s, i)
                nodes += self.parse(s[i + 1:end - 1], tt)
                i = end
            elif ch == "}":
                raise ConvertError(f"多餘的 }}：{s[max(0, i - 30):i + 5]!r}")
            elif ch == "\\":
                m = re.compile(r"\\([a-zA-Z]+\*?|.)", re.S).match(s, i)
                name, i = m[1], m.end()
                if name[0].isalpha():
                    if name.endswith("*") and name[:-1] not in ("hspace", "vspace", "subsection"):
                        name, i = name[:-1], i - 1  # e.g. \textbackslash*
                    while i < n and s[i] in " \t":
                        i += 1
                    if i < n and s[i] == "\n" and not re.match(r"\n\s*\n", s[i:]):
                        i += 1
                if name == "\\":
                    if i < n and s[i] == "[":
                        optional()
                    add("<br>")
                elif name in "%&#_${}":
                    add(html.escape(name))
                elif name in (" ", "\n"):
                    add(" ")
                elif name in (",", ";", ":"):
                    add("\u2009")
                elif name in ("!", "/", "-"):
                    pass
                elif name in ("(", "["):
                    begin, end, i, display = math_span(s, m.start())
                    add(self.math(s[begin:end], display))
                elif name in ACCENTS:
                    if i < n and s[i] == "{":
                        base = {"\\i": "i"}.get(s[i + 1:group_end(s, i) - 1], s[i + 1:group_end(s, i) - 1])
                        i = group_end(s, i)
                    else:
                        base, i = s[i], i + 1
                    add(html.escape(unicodedata.normalize("NFC", base + ACCENTS[name])) if base else name)
                elif name == "begin":
                    env = arg()
                    kind, value, i = self.environment(env, s, i)
                    if kind == "nodes":
                        nodes += value
                    else:
                        nodes.append((kind, value))
                elif name == "blank":
                    add('<span class="blank"></span>')
                    if s.startswith("{}", i):
                        i += 2
                elif name in SYMBOLS:
                    add(html.escape(SYMBOLS[name], quote=False))
                    if s.startswith("{}", i):
                        i += 2
                elif name == "code":
                    add(f"<code>{html.escape(arg(), quote=False)}</code>")
                elif name == "texttt":
                    add(f"<code>{self.inline(arg(), True)}</code>")
                elif name in WRAPPERS:
                    before, after = WRAPPERS[name]
                    add(before + self.inline(arg(), tt) + after)
                elif name == "url":
                    add(f'<span class="url">{html.escape(arg())}</span>')
                elif name in ("fbox", "parbox"):
                    optional()
                    if name == "parbox":
                        arg()
                    inner = self.blocks(arg(), tt)
                    if name == "parbox":
                        nodes.append(("b", f"<div>{inner}</div>"))
                    elif re.search(r"<(div|p|ol|ul|table|pre)\b", inner):
                        nodes.append(("b", f'<div class="box">{inner}</div>'))
                    else:
                        add(f'<span class="ibox">{inner}</span>')
                elif name == "makebox":
                    width, _ = optional(), optional()
                    inner = self.inline(arg(), tt)
                    w = re.fullmatch(r"([\d.]+)(em|cm|pt|ex|mm)", width or "")
                    if width and not w:
                        raise ConvertError(f"makebox 寬度：{width}")
                    style = f' style="min-width:{w[1]}{w[2]}"' if w else ""
                    add(f'<span class="mbox"{style}>{inner}</span>')
                elif name in ("hspace", "hspace*"):
                    arg()
                    add("\u2003")
                elif name in ("vspace", "vspace*"):
                    arg()
                elif name in ("par", "medskip", "smallskip", "bigskip"):
                    nodes.append(("p", ""))
                elif name == "newline":
                    add("<br>")
                elif name == "unclearfig":
                    where, what = arg(), arg()
                    nodes.append(("b", '<div class="unclear"><b>這張圖從掃描卷無法完整辨識</b>'
                                       f"<p>{html.escape(where)}</p><p>{self.inline(what)}</p></div>"))
                elif name in ("subsection", "subsection*"):
                    nodes.append(("b", f"<h4>{self.inline(arg(), tt)}</h4>"))
                elif name in SIZES or name in SWITCHES:
                    rest = self.parse(s[i:], tt or name == "ttfamily")
                    if name in SWITCHES:
                        cls = {"b": "font-weight:700", "i": "font-style:italic"}.get(SWITCHES[name])
                        if cls:
                            rest = [(k, f'<span style="{cls}">{v}</span>' if k == "i" else v)
                                    for k, v in rest]
                    nodes += rest
                    i = n
                elif name == "resizebox":  # 只縮放外框；網頁由 CSS 控制寬度
                    arg(), arg()
                    nodes += self.parse(arg(), tt)
                elif name == "shortstack":
                    optional()
                    add('<span style="display:inline-block;text-align:center;white-space:nowrap">'
                        + self.inline(arg(), tt) + "</span>")
                elif name == "setlength" or name == "renewcommand":
                    arg(), arg()
                elif name == "newcommand":
                    macro = arg()
                    optional()
                    arg()
                    if macro != r"\pbar":
                        raise ConvertError(f"題內自訂巨集：{macro}")
                elif name == "pbar":
                    value = arg()
                    add(f'<span class="pbar"><i style="width:{float(value) * .5:g}px"></i>{value}</span>')
                elif name == "rule":
                    w = re.fullmatch(r"([\d.]+)pt", arg())
                    arg()
                    if not w:
                        raise ConvertError("rule 寬度")
                    add(f'<span class="pbar"><i style="width:{float(w[1]) / .18 * .5:g}px"></i></span>')
                elif name in IGNORED:
                    pass
                else:
                    raise ConvertError(f"不認得的指令 \\{name}：{s[max(0, i - 30):i + 20]!r}")
            else:
                m = re.compile(r"[^\\${}\x01]+").match(s, i)
                i = m.end()
                for k, piece in enumerate(re.split(r"\n[ \t]*\n\s*", m[0])):
                    if k:
                        nodes.append(("p", ""))
                    add(self.words(piece, tt))
        return nodes

    # --- environments ---------------------------------------------------------------------
    def environment(self, env, s, i):
        def opt():
            nonlocal i
            if i < len(s) and s[i] == "[":
                end = group_end(s, i, "[", "]")
                value, i = s[i + 1:end - 1], end
                return value
            return None

        def arg():
            nonlocal i
            end = group_end(s, i)
            value, i = s[i + 1:end - 1], end
            return value

        options = opt()
        if env in ("tabular", "tabularx"):
            if env == "tabularx":
                arg()
            spec = arg()
        elif env in ("minipage", "multicols"):
            width = arg()
        stop, after = env_end(s, env, i)
        body = s[i:stop]
        if env == "enumerate" or env == "itemize":
            return "b", self.list_html(env, options, body), after
        if env in ("tabular", "tabularx"):
            return "b", self.table_html(spec, body), after
        if env == "center":
            return "b", f'<div class="center">{self.blocks(body)}</div>', after
        if env == "quote":
            return "b", f"<blockquote>{self.blocks(body)}</blockquote>", after
        if env == "mdframed":
            return "b", f'<div class="box">{self.blocks(body)}</div>', after
        if env == "minipage":
            return "b", f'<div class="mini">{self.blocks(body)}</div>', after
        if env == "multicols":
            return "b", f'<div class="cols">{self.blocks(body)}</div>', after
        if env == "adjustbox":
            return "nodes", self.parse(s[group_end(s, i):stop] if s[i] == "{" else body), after
        if env in ("align*", "equation*", "align"):
            return "i", self.math(r"\begin{aligned}" + body + r"\end{aligned}", True), after
        raise ConvertError(f"不認得的環境 {env}")

    def split_top(self, text, pattern):
        """Split on a regex, ignoring matches inside braces, math and nested environments."""
        parts, last, i, depth = [], 0, 0, 0
        rx = re.compile(pattern)
        while i < len(text):
            m = rx.match(text, i) if not depth else None
            if m:
                parts.append((text[last:i], m))
                last = i = m.end()
            elif text.startswith("\\begin{", i):
                depth, i = depth + 1, i + 7
            elif text.startswith("\\end{", i):
                depth, i = depth - 1, i + 5
            elif text[i] == "$" or text.startswith(("\\(", "\\["), i):
                i = math_span(text, i)[2]
            elif text[i] == "\\":
                i += 2
            elif text[i] == "{":
                i = group_end(text, i)
            else:
                i += 1
        parts.append((text[last:], None))
        return parts

    def list_html(self, env, options, body):
        options = options or ""
        start = re.search(r"start=(\d+)", options)
        counter = int(start[1]) - 1 if start else 0
        label = re.sub(r",?\s*start=\d+", "", options)
        m = re.fullmatch(r"label=\{?(.*?)\}?", label)
        if m:
            label = m[1].replace(r"\arabic*", "1")
        label = label or "1."
        style = re.search(r"[aAiI1]", label)
        items, previous = [], None
        for text, sep in self.split_top(body, r"\\item(?![a-zA-Z])"):
            if previous is None:
                jump = re.search(r"\\setcounter\{enum\w+\}\{(\d+)\}", text)
                if jump:
                    counter = int(jump[1])
                elif text.strip():
                    raise ConvertError(f"清單首項前有內容：{text[:40]!r}")
            else:
                text = text.lstrip()
                if text.startswith("["):
                    end = group_end(text, 0, "[", "]")
                    mark, text = self.inline(text[1:end - 1]), text[end:]
                elif env == "itemize":
                    mark = "•"
                else:
                    counter += 1
                    mark = (label[:style.start()] + number_label(style[0], counter)
                            + label[style.end():]) if style else label
                    mark = html.escape(mark)
                jump = re.search(r"\\setcounter\{enum\w+\}\{(\d+)\}\s*$", text)
                if jump:
                    counter, text = int(jump[1]), text[:jump.start()]
                items.append(f'<li><span class="lab">{mark}</span><div>{self.blocks(text)}</div></li>')
            previous = sep
        short = env == "enumerate" and len(items) > 1 and all(
            len(re.sub(r"<[^>]+>", "", it)) <= 24 and "<div class" not in it and "<ol" not in it
            and "<img" not in it and "<pre" not in it for it in items)
        return f'<ol class="{"opts short" if short else "opts"}">{"".join(items)}</ol>'

    def columns(self, spec):
        cols, i, left = [], 0, False
        while i < len(spec):
            ch = spec[i]
            if ch == "|":
                if cols:
                    cols[-1]["r"] = True
                else:
                    left = True
                i += 1
            elif ch in "lcrX":
                cols.append({"a": {"c": "center", "r": "right"}.get(ch, "left"), "r": False})
                i += 1
            elif ch in "pmb":
                cols.append({"a": "left", "r": False})
                i = group_end(spec, i + 1)
            elif ch in "@!><":
                i = group_end(spec, i + 1)
            elif ch == "*":
                end = group_end(spec, i + 1)
                times, end2 = int(spec[i + 2:end - 1]), group_end(spec, end)
                spec = spec[:i] + spec[end + 1:end2 - 1] * times + spec[end2:]
            elif ch.isspace():
                i += 1
            else:
                raise ConvertError(f"表格欄位格式：{spec}")
        if cols:
            cols[0]["l"] = left
        return cols

    def table_html(self, spec, body):
        cols = self.columns(spec)
        rule = re.compile(r"\s*\\(hline|toprule|midrule|bottomrule|cline|cmidrule|addlinespace)"
                          r"(?![a-zA-Z])(?:\[[^\]]*\])?(?:\([^)]*\))?(?:\{(\d+)-(\d+)\})?")
        rows, lines = [], []  # lines[k] = columns ruled above row k
        for text, _ in self.split_top(body, r"\\\\(?:\[[^\]]*\])?"):
            above = set()
            while m := rule.match(text):
                if m[1] != "addlinespace":
                    above |= set(range(int(m[2]) - 1, int(m[3])) if m[2] else range(len(cols)))
                text = text[m.end():]
            lines.append(above)
            if text.strip():
                rows.append(text)
            else:
                break
        out = []
        for r, text in enumerate(rows):
            cells, c = [], 0
            for raw, _ in self.split_top(text, r"&"):
                span, col = 1, cols[c] if c < len(cols) else None
                if col is None:
                    raise ConvertError(f"表格欄數超出：{text[:60]!r}")
                m = re.match(r"\s*\\multicolumn", raw)
                if m:
                    a = group_end(raw, m.end())
                    b = group_end(raw, a)
                    span = int(raw[m.end() + 1:a - 1])
                    col = self.columns(raw[a + 1:b - 1])[0]
                    raw = raw[b + 1:group_end(raw, b) - 1]
                cls = [{"center": "c", "right": "r", "left": ""}[col["a"]]]
                covered = set(range(c, c + span))
                cls += ["bt"] * (covered <= lines[r])
                cls += ["bb"] * (r == len(rows) - 1 and len(lines) > r + 1 and covered <= lines[r + 1])
                cls += ["bl"] * bool(col.get("l")) + ["br"] * bool(col["r"])
                name = " ".join(x for x in cls if x)
                cells.append(f'<td{f" class={chr(34)}{name}{chr(34)}" if name else ""}'
                             f'{f" colspan={span}" if span > 1 else ""}>{self.blocks(raw)}</td>')
                c += span
            out.append(f"<tr>{''.join(cells)}</tr>")
        return f'<div class="tw"><table>{"".join(out)}</table></div>'


# --- TikZ → SVG ---------------------------------------------------------------------------
def tikz_preamble():
    return (r"\def\pgfsysdriver{pgfsys-dvisvgm.def}" "\n"
            r"\documentclass[dvisvgm,11pt,multi=webfig,border=3pt]{standalone}" "\n"
            r"\newenvironment{webfig}{}{}" "\n" r"\usepackage{xeCJK}" "\n"
            r"\usepackage[dvipsnames]{xcolor}" "\n" + exporter.portable_preamble() + "\n"
            + (RESOURCES / "exam_style.tex").read_text(encoding="utf-8")
            + "\n" r"\pgfplotsset{compat=1.18}" "\n" r"\begin{document}" "\n")


def matrix_source(tex):
    return f"$\\displaystyle {tex.strip()}$"


class Wanted(dict):
    """第一輪轉換用：轉換器查圖時順便登記原始碼，清單就不會和第二輪查的對不上。"""

    def __missing__(self, source):
        self[source] = ""
        return ""


def build_figures(sources):
    """Return {tikz source: svg filename}; compile only sources without a cached SVG."""
    folder = SITE / "figures"
    folder.mkdir(parents=True, exist_ok=True)
    preamble, names = tikz_preamble(), {}
    for source in sources:
        digest = hashlib.sha256(("papersize" + preamble + source).encode()).hexdigest()[:12]
        names[source] = f"{digest}.svg"
    todo = [s for s, name in names.items() if not (folder / name).is_file()]
    if todo:
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "f.tex").write_text(preamble + "".join(
                f"\\begin{{webfig}}\n{s}\n\\end{{webfig}}\n" for s in todo) + "\\end{document}\n",
                encoding="utf-8")
            run = subprocess.run([exporter.tex_tool("xelatex"), "-no-pdf", "-interaction=nonstopmode", "-halt-on-error", "f.tex"],
                                 cwd=tmp, capture_output=True, text=True, errors="replace", timeout=300)
            if run.returncode:
                raise SystemExit("TikZ 編譯失敗：\n" + run.stdout[-2500:])
            subprocess.run([exporter.tex_tool("dvisvgm"), "--no-fonts", "--bbox=papersize", "-p1-", "-v3", "-o", "%p.svg", "f.xdv"],
                           cwd=tmp, check=True, timeout=300)
            made = {int(p.stem): p for p in Path(tmp).glob("*.svg")}
            if len(made) != len(todo):
                raise SystemExit(f"SVG 數量不符：應有 {len(todo)}，實得 {len(made)}")
            for k, source in enumerate(todo, 1):
                (folder / names[source]).write_bytes(made[k].read_bytes())
    stale = {p.name for p in folder.glob("*.svg") if re.fullmatch(r"[0-9a-f]{12}\.svg", p.name)}
    for name in stale - set(names.values()):
        (folder / name).unlink()
    print(f"附圖：{len(names)} 張，本次重轉 {len(todo)} 張")
    return names


# --- shared scenario (reference_notes) ----------------------------------------------------
def scenarios(exam, questions):
    """Exam-wide passages such as「請閱讀以下陳述，並回答第 1—25 題」→ (latex, question ids)."""
    found = exporter.shared_scenario(exam["reference_notes"])
    if not found:
        return None
    text, span = found
    if not span:
        raise ConvertError("共用情境沒有寫明適用題號")
    return text, [q["question_id"] for q in questions
                  if q["exam_id"] == exam["exam_id"] and exporter.uses_scenario(q, span)]


def tex_template():
    sty = (RESOURCES / "noteblock_no_section.sty").read_text(encoding="utf-8")
    sty = re.sub(r"\\ProvidesPackage\{.*?\}\[.*?\]|\\endinput", "", sty)
    main = (RESOURCES / "main_template.tex").read_text(encoding="utf-8")
    head = main.split(r"\begin{document}")[0]
    for old, new in ((r"\usepackage{noteblock_no_section}", "\\makeatletter\n" + sty + "\\makeatother"),
                     (r"\input{preamble.tex}", exporter.portable_preamble()),
                     (r"\input{exam_style.tex}", (RESOURCES / "exam_style.tex").read_text(encoding="utf-8"))):
        if old not in head:
            raise SystemExit(f"main_template.tex 找不到 {old}")
        head = head.replace(old, new)
    return head


def write_js(path, name, value):
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    text = text.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    path.write_text(f"window.{name}={text};\n", encoding="utf-8")


def convert_all(data, figures):
    """→ (題目列, 共用情境 HTML, 共用情境 LaTeX, 題目 LaTeX, 錯誤訊息)."""
    questions, errors = data["questions"], []

    def convert(where, source):
        try:
            return Converter(figures).convert(source)
        except (ConvertError, ValueError, AttributeError, IndexError) as exc:
            errors.append(f"{where}: {type(exc).__name__}: {exc}")
            return ""

    shared, shared_tex, context_of = [], [], {}
    for exam in data["exams"]:
        try:
            found = scenarios(exam, questions)
        except ConvertError as exc:
            errors.append(f"{exam['exam_id']}: {exc}")
            continue
        if found:
            for qid in found[1]:
                context_of[qid] = len(shared)
            shared.append(convert(exam["exam_id"], found[0]))
            shared_tex.append(found[0])

    def without_number(q):
        """Drop a leading「1.」that merely repeats the question number shown by the page."""
        return exporter.strip_leading_qnum(q["latex_body"], q["question_num"])

    rows, bodies = [], {}
    for q in questions:
        row = {
            "id": q["question_id"], "s": q["school"], "y": q["year"], "k": q["subject"],
            "t": q["question_type"], "n": q["original_qnum"], "u": q["unit_codes"],
            "h": convert(q["question_id"], without_number(q)),
        }
        if q.get("exam_group"):
            row["g"] = q["exam_group"]
        if q["section_instructions"]:
            row["i"] = convert(q["question_id"], q["section_instructions"])
        if q["question_id"] in context_of:
            row["c"] = context_of[q["question_id"]]
        if q["has_unclear_fig"]:
            row["x"] = 1
        rows.append(row)
        bodies[q["question_id"]] = [
            exporter.clean_export_body(q["latex_body"], q["question_num"]),
            q["section_instructions"],
        ]
    return rows, shared, shared_tex, bodies, errors


def main():
    data = json.loads((ROOT / "db/questions.json").read_text(encoding="utf-8"))
    wanted = Wanted()
    errors = convert_all(data, wanted)[-1]
    if errors:
        print(f"\n{len(errors)} 處無法轉換：", *errors, sep="\n", file=sys.stderr)
        raise SystemExit(1)
    rows, shared, shared_tex, bodies, _ = convert_all(data, build_figures(list(wanted)))

    units = [[u["unit_code"], u["unit_name"], u["subject"]] for u in builder.curriculum_catalog().values()]
    head = tex_template()
    version = hashlib.sha256(
        json.dumps([units, shared, rows, head, shared_tex, bodies], ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:10]
    (SITE / "data").mkdir(parents=True, exist_ok=True)
    write_js(SITE / "data/questions.js", "EXAM_DATA", {
        "version": version, "updated": data["generated_at"][:10], "exams": len(data["exams"]),
        "units": units, "shared": shared, "questions": rows})
    write_js(SITE / "data/tex.js", "EXAM_TEX", {
        "version": version, "head": head, "shared": shared_tex, "bodies": bodies})
    size = (SITE / "data/questions.js").stat().st_size
    print(f"已輸出 {len(rows)} 題、{len(data['exams'])} 份試卷、{len(shared)} 篇共用情境至 docs/（題庫 {size / 1e6:.1f} MB）")


if __name__ == "__main__":
    main()
