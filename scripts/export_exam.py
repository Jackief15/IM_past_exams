#!/usr/bin/env python3
"""Filter MIS/ITC/DS graduate past exam questions from db/exams.sqlite and export compilable LaTeX/PDF.

Supports filtering by:
- Academic year (--years, e.g. 112-115 or 110,114)
- School (--schools, supports both Chinese name like 成功大學 and school code like NCKU)
- Subject (--subjects, MIS / ITC / DS)
- Textbook unit (--units, exact Chinese name, unit code like DS-14, or fuzzy Chinese/English substring)
- Question type (--types) and keyword (--keyword)
- Optional worked solutions attachment (--with-solutions / --solutions-only)
"""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
import json
import os
from pathlib import Path
import random
import re
import shutil
import sqlite3
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "db/exams.sqlite"
DEFAULT_OUTPUT_DIR = ROOT / "output"
RESOURCES_DIR = ROOT / ".agents/skills/mis-exam-transcriber/resources"

SUBJECTS = ("MIS", "ITC", "DS")
SUBJECT_ZH = {
    "MIS": "管理資訊系統",
    "ITC": "計算機概論",
    "DS": "資料結構與演算法",
}
QUESTION_TYPES = ("選擇題", "簡答（申論）題", "程式題", "題組")
DEFAULT_PER_PAGE_BY_TYPE = {"簡答（申論）題": 1, "程式題": 1, "題組": 1}
ZH_NUMS = ("一", "二", "三", "四", "五", "六", "七", "八", "九", "十")


def split_csv_args(values: list[str] | None) -> list[str]:
    if not values:
        return []
    out: list[str] = []
    for raw in values:
        for part in re.split(r"[,，]", raw):
            item = part.strip()
            if item:
                out.append(item)
    return out


def parse_int_ranges(values: list[str] | None) -> list[int]:
    tokens = split_csv_args(values)
    result: list[int] = []
    for tok in tokens:
        m = re.fullmatch(r"(\d+)\s*[-–~]\s*(\d+)", tok)
        if m:
            lo, hi = int(m.group(1)), int(m.group(2))
            if lo > hi:
                lo, hi = hi, lo
            result.extend(range(lo, hi + 1))
        elif tok.isdigit():
            result.append(int(tok))
        else:
            raise ValueError(f"無效的年度或範圍格式：{tok!r}（範例：112-115 或 111,114）")
    return sorted(set(result))


def escape_latex(text: str) -> str:
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    return "".join(replacements.get(ch, ch) for ch in text)


def sanitize_filename(text: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\s]+', "_", text).strip("_")
    return cleaned[:80] if cleaned else "exam_export"


def list_filters(con: sqlite3.Connection) -> None:
    cur = con.cursor()
    total_exams = cur.execute("SELECT COUNT(*) FROM exams").fetchone()[0]
    total_qs = cur.execute("SELECT COUNT(*) FROM questions").fetchone()[0]
    total_sols = cur.execute("SELECT COUNT(*) FROM solutions").fetchone()[0]
    print(f"資料庫統計：{total_exams} 份試卷 / {total_qs} 道試題 / {total_sols} 筆詳解\n")

    print("【學校 (--schools，支援中文校名或代碼)】")
    for school, scode, ecnt, qcnt in cur.execute(
        """
        SELECT e.school, e.school_code, COUNT(DISTINCT e.exam_id) AS ecnt, COUNT(q.question_id) AS qcnt
        FROM exams e
        LEFT JOIN questions q ON e.exam_id = q.exam_id
        GROUP BY e.school, e.school_code
        ORDER BY ecnt DESC, e.school
        """
    ).fetchall():
        print(f"  {school} ({scode}): {ecnt} 卷 / {qcnt} 題")

    print("\n【年度 (--years)】")
    for year, cnt in cur.execute(
        "SELECT year, COUNT(*) FROM exams GROUP BY year ORDER BY year DESC"
    ):
        print(f"  {year}: {cnt} 卷")

    print("\n【考科 (--subjects)】")
    for subj, ecnt, qcnt in cur.execute(
        """
        SELECT e.subject, COUNT(DISTINCT e.exam_id), COUNT(q.question_id)
        FROM exams e
        LEFT JOIN questions q ON e.exam_id = q.exam_id
        GROUP BY e.subject
        ORDER BY CASE e.subject WHEN 'MIS' THEN 1 WHEN 'ITC' THEN 2 ELSE 3 END
        """
    ):
        print(f"  {subj}（{SUBJECT_ZH.get(subj, subj)}）: {ecnt} 卷 / {qcnt} 題")

    print("\n【題型 (--types)】")
    type_counts = dict(
        cur.execute("SELECT question_type, COUNT(*) FROM questions GROUP BY question_type")
    )
    for qt in QUESTION_TYPES:
        print(f"  {qt}: {type_counts.get(qt, 0)} 題")

    print("\n【標準單元 (--units，支援單元名／編碼如 DS-14／英文關鍵字)】（僅列目前資料庫有題目之單元）")
    for subj, code, uname, en_title, cnt in cur.execute(
        """
        SELECT u.subject, u.unit_code, u.unit_name, u.english_title, COUNT(qu.question_id) AS cnt
        FROM units u
        LEFT JOIN question_units qu ON u.unit_name = qu.unit_name
        GROUP BY u.unit_name
        HAVING cnt > 0
        ORDER BY u.sort_order
        """
    ):
        print(f"  [{code}] {uname} ({en_title}): {cnt} 題")


def resolve_requested_units(con: sqlite3.Connection, requested: list[str]) -> list[list[str]]:
    """Resolve user-supplied unit tokens (exact Chinese name, unit code, or Chinese/English substring)."""
    if not requested:
        return []
    rows = con.execute(
        "SELECT unit_name, unit_code, english_title FROM units ORDER BY sort_order"
    ).fetchall()
    valid_names = {r[0] for r in rows}
    code_to_name = {r[1].upper(): r[0] for r in rows}

    resolved_groups: list[list[str]] = []
    unmatched: list[str] = []
    for token in requested:
        if token in valid_names:
            resolved_groups.append([token])
            continue
        if token.upper() in code_to_name:
            resolved_groups.append([code_to_name[token.upper()]])
            continue
        tok_low = token.lower()
        matches = [
            name for name, code, en in rows
            if (tok_low in name.lower()) or (tok_low in en.lower()) or (tok_low in code.lower())
        ]
        if matches:
            print(f"提示：單元關鍵字「{token}」已自動展開為：{'、'.join(matches)}")
            resolved_groups.append(matches)
        else:
            unmatched.append(token)

    if unmatched:
        raise SystemExit(
            "錯誤：以下單元名稱無法對應到任何標準單元：\n"
            + "\n".join(f"  - {u}" for u in unmatched)
            + "\n可用 `--list-filters` 查看所有標準單元名稱與編碼。"
        )
    return resolved_groups


def query_questions(con: sqlite3.Connection, args: argparse.Namespace) -> list[dict]:
    schools = split_csv_args(args.schools)
    years = parse_int_ranges(args.years)
    subjects = [s.upper() for s in split_csv_args(args.subjects)]
    units = split_csv_args(args.units)
    qtypes = split_csv_args(args.types)

    bad_subjects = [s for s in subjects if s not in SUBJECTS]
    if bad_subjects:
        raise SystemExit(f"錯誤：不支援的考科 {bad_subjects}，可用考科：{', '.join(SUBJECTS)}")

    bad_types = [t for t in qtypes if t not in QUESTION_TYPES]
    if bad_types:
        raise SystemExit(f"錯誤：不支援的題型 {bad_types}，可用題型：{', '.join(QUESTION_TYPES)}")

    unit_groups = resolve_requested_units(con, units)
    resolved_units_flat = list(dict.fromkeys(u for grp in unit_groups for u in grp))
    args._resolved_units = resolved_units_flat

    where: list[str] = []
    params: list[object] = []

    if schools:
        # Support both Chinese school name (成功大學) and school_code (NCKU)
        placeholders = ",".join("?" * len(schools))
        upper_schools = [s.upper() for s in schools]
        where.append(f"(e.school IN ({placeholders}) OR UPPER(e.school_code) IN ({placeholders}))")
        params.extend(schools)
        params.extend(upper_schools)
    if years:
        where.append(f"e.year IN ({','.join('?' * len(years))})")
        params.extend(years)
    if subjects:
        where.append(f"e.subject IN ({','.join('?' * len(subjects))})")
        params.extend(subjects)
    if qtypes:
        where.append(f"q.question_type IN ({','.join('?' * len(qtypes))})")
        params.extend(qtypes)
    if args.no_unclear_fig:
        where.append("q.has_unclear_fig = 0")
    if args.no_tikz:
        where.append("q.has_tikz = 0")
    if args.only_verified:
        where.append("q.audit_status = 'verified'")
    if args.solutions_only:
        where.append("s.question_id IS NOT NULL")
    if args.keyword:
        for kw in split_csv_args([args.keyword]):
            where.append("(q.plain_text LIKE ? OR q.latex_body LIKE ?)")
            like_pat = f"%{kw}%"
            params.extend([like_pat, like_pat])

    if args.only_units and not unit_groups:
        raise SystemExit("錯誤：--only-units 必須搭配 --units（或 --unit）使用。")

    if unit_groups:
        if args.match_all_units:
            for grp in unit_groups:
                where.append(
                    f"EXISTS (SELECT 1 FROM question_units qu WHERE qu.question_id = q.question_id "
                    f"AND qu.unit_name IN ({','.join('?' * len(grp))}))"
                )
                params.extend(grp)
        else:
            where.append(
                f"EXISTS (SELECT 1 FROM question_units qu WHERE qu.question_id = q.question_id "
                f"AND qu.unit_name IN ({','.join('?' * len(resolved_units_flat))}))"
            )
            params.extend(resolved_units_flat)

        if args.only_units:
            where.append(
                f"NOT EXISTS (SELECT 1 FROM question_units qu WHERE qu.question_id = q.question_id "
                f"AND qu.unit_name NOT IN ({','.join('?' * len(resolved_units_flat))}))"
            )
            params.extend(resolved_units_flat)

    order_map = {
        "year_desc": "e.year DESC, e.school ASC, e.subject ASC, q.seq_in_exam ASC",
        "year_asc": "e.year ASC, e.school ASC, e.subject ASC, q.seq_in_exam ASC",
        "school": "e.school ASC, e.year DESC, e.subject ASC, q.seq_in_exam ASC",
        "subject": "CASE e.subject WHEN 'MIS' THEN 1 WHEN 'ITC' THEN 2 ELSE 3 END, e.year DESC, e.school ASC, q.seq_in_exam ASC",
        "exam": "e.exam_id ASC, q.seq_in_exam ASC",
    }
    order_clause = order_map[args.order]

    sql = f"""
        SELECT
            q.question_id, q.exam_id, q.seq_in_exam, q.question_type, q.original_qnum,
            q.latex_body, q.unit_label_raw, q.has_tikz, q.has_unclear_fig, q.has_table, q.has_code,
            e.year, e.school, e.school_code, e.subject, e.reference_notes,
            s.final_answer_latex, s.key_concepts_json, s.solution_latex, s.common_pitfalls,
            s.verification_status AS sol_status
        FROM questions q
        JOIN exams e ON q.exam_id = e.exam_id
        LEFT JOIN solutions s ON q.question_id = s.question_id
        {"WHERE " + " AND ".join(where) if where else ""}
        ORDER BY {order_clause}
    """

    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(sql, params)]

    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        grouped[row["question_type"]].append(row)

    rng = random.Random(args.seed) if args.shuffle else None

    ordered_rows: list[dict] = []
    for qt in QUESTION_TYPES:
        items = grouped.get(qt, [])
        if not items:
            continue
        if rng is not None:
            rng.shuffle(items)
        if args.per_type_limit and args.per_type_limit > 0:
            items = items[: args.per_type_limit]
        ordered_rows.extend(items)

    if args.limit and args.limit > 0:
        ordered_rows = ordered_rows[: args.limit]

    return ordered_rows


def build_filter_summary(args: argparse.Namespace) -> list[tuple[str, str]]:
    summary: list[tuple[str, str]] = []
    if args.subjects:
        subjs = [f"{s.upper()}（{SUBJECT_ZH.get(s.upper(), s)}）" for s in split_csv_args(args.subjects)]
        summary.append(("考科", "、".join(subjs)))
    if args.schools:
        summary.append(("學校", "、".join(split_csv_args(args.schools))))
    if args.years:
        summary.append(("年度", "、".join(split_csv_args(args.years))))
    if args.units:
        joiner = " 且 " if args.match_all_units else "、"
        display_units = getattr(args, "_resolved_units", None) or split_csv_args(args.units)
        unit_text = joiner.join(display_units)
        if args.only_units and args.match_all_units:
            unit_text += "（恰等於所列單元）"
        elif args.only_units:
            unit_text += "（僅限所列單元）"
        summary.append(("單元", unit_text))
    if args.types:
        summary.append(("題型", "、".join(split_csv_args(args.types))))
    if args.keyword:
        summary.append(("關鍵字", args.keyword))
    if args.no_unclear_fig:
        summary.append(("圖表過濾", "已排除無法清楚辨識圖表題"))
    if args.with_solutions:
        summary.append(("詳解模式", "附完整詳解"))
    return summary


def default_title_and_filename(args: argparse.Namespace) -> tuple[str, str]:
    parts: list[str] = []
    if args.subjects:
        parts.append("_".join(s.upper() for s in split_csv_args(args.subjects)))
    if args.schools:
        s = split_csv_args(args.schools)
        parts.append("、".join(s[:2]) + (f"等{len(s)}校" if len(s) > 2 else ""))
    if args.years:
        parts.append("".join(split_csv_args(args.years)) + "學年")
    if args.units:
        u = split_csv_args(args.units)
        parts.append("、".join(u[:2]) + (f"等{len(u)}單元" if len(u) > 2 else ""))

    suffix = "_含詳解" if args.with_solutions else ""
    if parts:
        title = "資管所考古題精選：" + "｜".join(parts) + ("（含詳解）" if args.with_solutions else "")
        stem = sanitize_filename("_".join(parts) + suffix)
    else:
        title = "資管所考古題精選試題卷" + ("（含詳解）" if args.with_solutions else "")
        stem = "exam_export" + suffix
    return title, stem


def render_latex(
    questions: list[dict],
    title: str,
    filter_summary: list[tuple[str, str]],
    args: argparse.Namespace,
    out_dir: Path | None = None,
) -> str:
    groups: list[tuple[str, list[dict]]] = []
    by_type: dict[str, list[dict]] = defaultdict(list)
    for q in questions:
        by_type[q["question_type"]].append(q)
    for qt in QUESTION_TYPES:
        if by_type.get(qt):
            groups.append((qt, by_type[qt]))

    overview_items = [
        f"{ZH_NUMS[idx]}、{qt}（{len(items)} 題）"
        for idx, (qt, items) in enumerate(groups)
    ]
    overview_line = " \\quad\\textbar\\quad ".join(overview_items)
    overview_line += f" \\quad\\textbar\\quad \\textbf{{共 {len(questions)} 題}}"

    filter_line = (
        " \\quad\\textbar\\quad ".join(
            f"\\textbf{{{escape_latex(k)}：}}{escape_latex(v)}" for k, v in filter_summary
        )
        if filter_summary
        else "\\textbf{篩選條件：}全部試題"
    )

    input_paths = ["./"]
    if out_dir is not None:
        try:
            out_dir.resolve().relative_to(ROOT.resolve())
            rel_res = Path(os.path.relpath(RESOURCES_DIR.resolve(), out_dir.resolve())).as_posix().rstrip("/") + "/"
            input_paths.append(rel_res)
        except ValueError:
            pass
    for fallback in (
        "../.agents/skills/mis-exam-transcriber/resources/",
        ".agents/skills/mis-exam-transcriber/resources/",
    ):
        if fallback not in input_paths:
            input_paths.append(fallback)
    input_path_spec = "".join(f"{{{p}}}" for p in input_paths)
    lines: list[str] = [
        r"\makeatletter",
        f"\\def\\input@path{{{input_path_spec}}}",
        r"\makeatother",
        r"\documentclass[a4paper,11pt]{article}",
        r"\usepackage[left=0.8in,right=0.8in,top=0.8in,bottom=0.85in]{geometry}",
        r"",
        r"\usepackage{xeCJK}",
        r"\usepackage{noteblock_no_section}",
        r"\usepackage{needspace}",
        r"",
        r"\input{preamble.tex}",
        r"\input{exam_style.tex}",
        r"\pgfplotsset{compat=1.18}",
        r"",
        r"\setlength{\headheight}{15pt}",
        r"\setlength{\parindent}{0pt}",
        r"\renewcommand{\baselinestretch}{1.35}",
        r"",
        r"\NewDocumentEnvironment{examtag}{m m m m m m}{%",
        r"    \par\smallskip",
        r"    \needspace{7\baselineskip}%",
        r"    \noindent",
        r"    \begin{tcolorbox}[",
        r"        enhanced,",
        r"        size=small,",
        r"        colback=blue!4!gray!10!white,",
        r"        colframe=gray!60!black,",
        r"        arc=1.2mm,",
        r"        boxrule=0.5pt,",
        r"        left=2.5mm, right=2.5mm, top=1.2mm, bottom=1.2mm,",
        r"        nobeforeafter,",
        r"        after={\par\nopagebreak\vspace{-1.6mm}\nopagebreak}",
        r"    ]",
        r"    \footnotesize\sffamily",
    ]

    if args.hide_units:
        lines.append(r"    \textbf{出處：}#1學年\ #2\ [#3]（原 #4 第#5題）")
    else:
        lines.append(r"    \textbf{出處：}#1學年\ #2\ [#3]（原 #4 第#5題）\quad\textbar\quad \textbf{單元：}#6")

    lines.extend([
        r"    \end{tcolorbox}%",
        r"}{\par\nopagebreak}",
        r"",
        r"\newcommand{\unclearfig}[2]{%",
        r"    \begin{center}",
        r"    \begin{tcolorbox}[",
        r"        enhanced,",
        r"        width=0.86\textwidth,",
        r"        colback=orange!6!white,",
        r"        colframe=orange!80!black,",
        r"        boxrule=0.8pt,",
        r"        arc=2mm,",
        r"        halign=center,",
        r"        valign=center,",
        r"        top=3.5mm, bottom=3.5mm",
        r"    ]",
        r"    \textbf{\color{orange!85!black}[TODO: 無法清楚辨識之圖表 — 待人工核對／截圖替換]}\\[3pt]",
        r"    \footnotesize\texttt{\detokenize{#1}}\\[2pt]",
        r"    \footnotesize #2",
        r"    \end{tcolorbox}",
        r"    \end{center}",
        r"}",
        r"",
        r"\begin{document}",
        r"",
        r"\pagestyle{fancy}",
        r"\fancyhead{}",
        f"\\lhead{{\\small {escape_latex(title)}}}",
        r"\rhead{\small 第 \thepage\ 頁}",
        r"\cfoot{}",
        r"",
        r"\begin{tcolorbox}[",
        r"    enhanced,",
        r"    colback=gray!6!white,",
        r"    colframe=gray!70!black,",
        r"    arc=1.5mm,",
        r"    boxrule=0.7pt,",
        r"    left=3.5mm, right=3.5mm, top=2.5mm, bottom=2.5mm",
        r"]",
        f"    {{\\large\\bfseries {escape_latex(title)}}}\\\\[3pt]",
        f"    {{\\footnotesize\\sffamily {filter_line}}}\\\\[3pt]",
        f"    {{\\footnotesize\\sffamily \\textbf{{題型總覽：}}{overview_line}}}",
        r"\end{tcolorbox}",
        r"\vspace{2mm}",
    ])

    if args.toc:
        lines.extend([r"\tableofcontents", r"\clearpage"])

    default_per_page = max(1, args.per_page)
    per_page_by_type = dict(DEFAULT_PER_PAGE_BY_TYPE)
    for spec in split_csv_args(getattr(args, "per_page_type", None)):
        if "=" not in spec:
            raise SystemExit(f"錯誤：--per-page-type 格式須為 題型=數字（例如 選擇題=3），收到：{spec!r}")
        k, v = spec.split("=", 1)
        k, v = k.strip(), v.strip()
        if k not in QUESTION_TYPES or not v.isdigit() or int(v) < 1:
            raise SystemExit(f"錯誤：無效的 --per-page-type 設定：{spec!r}")
        per_page_by_type[k] = int(v)

    for g_idx, (qtype, items) in enumerate(groups):
        if g_idx > 0:
            lines.append(r"\clearpage")

        per_page = 1 if args.with_solutions else per_page_by_type.get(qtype, default_per_page)
        sec_num = ZH_NUMS[g_idx] if g_idx < len(ZH_NUMS) else str(g_idx + 1)
        sec_title = f"{sec_num}、{qtype}（共 {len(items)} 題）"

        lines.extend([
            "",
            f"\\section*{{{sec_title}}}",
            f"\\addcontentsline{{toc}}{{section}}{{{sec_title}}}",
            r"\vspace{-2mm}",
        ])

        if args.reset_numbering_per_type:
            lines.append(r"\makeatletter\setcounter{tcb@cnt@myexer}{0}\makeatother")

        for i, q in enumerate(items):
            units_str = escape_latex(q["unit_label_raw"].replace(", ", "、"))
            qnum_str = escape_latex(str(q["original_qnum"]))
            school_str = escape_latex(q["school"])
            qtype_str = escape_latex(q["question_type"])

            lines.append("")
            lines.append(f"% --- {q['question_id']} ---")
            if not args.hide_tag:
                lines.append(
                    f"\\begin{{examtag}}{{{q['year']}}}{{{school_str}}}{{{q['subject']}}}"
                    f"{{{qtype_str}}}{{{qnum_str}}}{{{units_str}}}"
                )
                lines.append(r"\end{examtag}")

            lines.append(r"\begin{exercise}")
            lines.append(q["latex_body"].strip())
            lines.append(r"\end{exercise}")

            if args.with_solutions and q.get("solution_latex"):
                concepts = []
                if q.get("key_concepts_json"):
                    try:
                        concepts = json.loads(q["key_concepts_json"])
                    except json.JSONDecodeError:
                        concepts = []
                lines.append(r"\begin{solutionbox}[完整詳解]")
                if q.get("final_answer_latex"):
                    lines.append(f"\\textbf{{參考答案：}}{q['final_answer_latex'].strip()}\\\\[4pt]")
                if concepts:
                    c_str = "、".join(escape_latex(str(c)) for c in concepts)
                    lines.append(f"\\textbf{{核心考點：}}{c_str}\\\\[4pt]")
                lines.append(q["solution_latex"].strip())
                if q.get("common_pitfalls"):
                    lines.append(f"\\par\\smallskip\\noindent\\textbf{{常見陷阱：}}{q['common_pitfalls'].strip()}")
                lines.append(r"\end{solutionbox}")
            elif args.with_solutions:
                lines.append(r"\begin{solutionbox}[詳解尚未建置]")
                lines.append(r"本題尚未撰寫詳解（請參考 Stage 3 `mis-exam-solution-writer`）。")
                lines.append(r"\end{solutionbox}")

            is_last_in_group = i == len(items) - 1
            pos_on_page = (i % per_page) + 1
            if not args.with_solutions:
                if pos_on_page < per_page and not is_last_in_group:
                    lines.append(r"\vfill")
                elif pos_on_page == per_page and not is_last_in_group:
                    lines.append(r"\vfill")
                    lines.append(r"\clearpage")
                else:
                    lines.append(r"\vfill")
            else:
                if not is_last_in_group:
                    lines.append(r"\medskip")

    lines.extend(["", r"\end{document}", ""])
    return "\n".join(lines)


def compile_tex(tex_path: Path, passes: int = 2, keep_aux: bool = False) -> Path:
    xelatex = shutil.which("xelatex") or "/Library/TeX/texbin/xelatex"
    if not Path(xelatex).exists():
        raise SystemExit("錯誤：找不到 xelatex，請確認已安裝 TeX Live / MacTeX。")

    tex_path = tex_path.resolve()
    out_dir = tex_path.parent
    cmd = [
        xelatex,
        "-interaction=nonstopmode",
        "-halt-on-error",
        f"-output-directory={out_dir}",
        str(tex_path),
    ]
    env = os.environ.copy()
    res_dir_str = RESOURCES_DIR.resolve().as_posix()
    existing_texinputs = env.get("TEXINPUTS", "")
    env["TEXINPUTS"] = f"{res_dir_str}:{existing_texinputs}" if existing_texinputs else f"{res_dir_str}:"
    for p in range(1, passes + 1):
        proc = subprocess.run(cmd, cwd=str(out_dir), env=env, capture_output=True, text=True)
        if proc.returncode != 0:
            log_tail = "\n".join(proc.stdout.splitlines()[-35:])
            raise SystemExit(
                f"xelatex 第 {p} 次編譯失敗（exit {proc.returncode}）。\n"
                f"請檢查日誌：{tex_path.with_suffix('.log')}\n"
                f"--- 錯誤尾段 ---\n{log_tail}"
            )

    pdf_path = tex_path.with_suffix(".pdf")
    if not keep_aux:
        for ext in (".aux", ".log", ".out", ".toc"):
            aux_file = tex_path.with_suffix(ext)
            if aux_file.exists():
                aux_file.unlink()
    return pdf_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="從 db/exams.sqlite 依年度、學校、考科（MIS/ITC/DS）、單元與題型篩選資管所考古題並匯出 LaTeX / PDF。"
    )
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="SQLite 資料庫路徑（預設：db/exams.sqlite）")
    parser.add_argument("--list-filters", action="store_true", help="列出資料庫所有可篩選的學校、年度、考科、題型與單元統計")

    # Core filters
    parser.add_argument("--year", "--years", dest="years", action="append", help="年度或範圍（如 112-115 或 111,114）")
    parser.add_argument("--school", "--schools", dest="schools", action="append", help="學校名稱或代碼（逗號分隔，如 成功大學,政治大學 或 NCKU,NCCU）")
    parser.add_argument("--subject", "--subjects", dest="subjects", action="append", help="考科（MIS, ITC, DS，逗號分隔）")
    parser.add_argument("--unit", "--units", dest="units", action="append", help="標準單元小標、單元編碼（如 DS-14）或中英關鍵字（逗號分隔）")
    parser.add_argument("--match-all-units", action="store_true", help="多單元條件改為 AND（題目須同時包含所有指定單元）")
    parser.add_argument("--only-units", action="store_true", help="限定題目的所有單元皆須落在指定 --units 範圍內")
    parser.add_argument("--type", "--types", dest="types", action="append", help="題型（選擇題,簡答（申論）題,程式題,題組）")
    parser.add_argument("--keyword", type=str, default="", help="題幹關鍵字篩選（逗號分隔多詞為 AND）")
    parser.add_argument("--no-unclear-fig", action="store_true", help="排除含 \\unclearfig 無法清楚辨識圖表的題目")
    parser.add_argument("--no-tikz", action="store_true", help="排除含 TikZ 圖形的題目")
    parser.add_argument("--only-verified", action="store_true", help="僅收錄 audit_status='verified' 的題目")

    # Solutions integration
    parser.add_argument("--with-solutions", action="store_true", help="於每題下方附上完整詳解框（若資料庫已有詳解）")
    parser.add_argument("--solutions-only", action="store_true", help="僅篩選資料庫中已有詳解的題目")

    # Ordering & sampling
    parser.add_argument("--order", choices=("year_desc", "year_asc", "school", "subject", "exam"), default="year_desc", help="題型內部排序方式（預設：year_desc）")
    parser.add_argument("--shuffle", action="store_true", help="於各題型內部隨機抽題排序")
    parser.add_argument("--seed", type=int, default=42, help="搭配 --shuffle 使用之隨機種子（預設：42）")
    parser.add_argument("--per-type-limit", type=int, default=0, help="每種題型最多收錄題數（0 表示不限）")
    parser.add_argument("--limit", type=int, default=0, help="整份試卷最多收錄總題數（0 表示不限）")

    # Layout & output
    parser.add_argument("--per-page", type=int, default=2, help="一般題型每頁題數（預設：2；簡答（申論）題、程式題與題組預設為 1）")
    parser.add_argument("--per-page-type", action="append", help="覆寫特定題型每頁題數（如 選擇題=3,程式題=1）")
    parser.add_argument("--title", type=str, default="", help="自訂卷頭標題（留空自動生成）")
    parser.add_argument("--hide-units", action="store_true", help="隱藏 Tag 中的單元標籤（測驗卷用，避免破梗）")
    parser.add_argument("--hide-tag", action="store_true", help="完全隱藏題目上方 Tag 欄")
    parser.add_argument("--reset-numbering-per-type", action="store_true", help="切換題型時將題目編號重置為「題目 1」")
    parser.add_argument("--toc", action="store_true", help="於題型總覽後另起獨立目錄頁")
    parser.add_argument("-o", "--output", type=Path, default=None, help="輸出 .tex 路徑（預設自動命名存於 output/）")
    parser.add_argument("--dry-run", action="store_true", help="僅預覽符合條件的題數與題型分布，不寫入檔案")
    parser.add_argument("--compile", action="store_true", help="匯出 .tex 後自動以 xelatex 編譯成 PDF")
    parser.add_argument("--keep-aux", action="store_true", help="編譯後保留 .aux/.log/.out/.toc 輔助檔")

    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not args.db.exists():
        raise SystemExit(f"錯誤：找不到資料庫檔案 {args.db}，請先執行 `python3 scripts/build_exam_db.py --build`。")

    with closing(sqlite3.connect(args.db)) as con:
        if args.list_filters:
            list_filters(con)
            return
        questions = query_questions(con, args)

    if not questions:
        raise SystemExit("查無符合條件的題目，請放寬篩選條件或使用 `--list-filters` 檢視可用資料。")

    type_counts = Counter(q["question_type"] for q in questions)
    print(f"共篩選出 {len(questions)} 道題目：")
    for qt in QUESTION_TYPES:
        if type_counts[qt]:
            print(f"  - {qt}: {type_counts[qt]} 題")

    if args.dry_run:
        print("\n（--dry-run 模式：未寫入檔案）")
        for q in questions[:15]:
            sol_mark = " [有詳解]" if q.get("solution_latex") else ""
            print(f"  [{q['subject']}/{q['question_type']}] {q['question_id']} | {q['unit_label_raw']}{sol_mark}")
        if len(questions) > 15:
            print(f"  ... 其餘 {len(questions) - 15} 題")
        return

    auto_title, auto_stem = default_title_and_filename(args)
    title = args.title.strip() or auto_title
    out_path = args.output if args.output is not None else (DEFAULT_OUTPUT_DIR / f"{auto_stem}.tex")
    if out_path.suffix != ".tex":
        out_path = out_path.with_suffix(".tex")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    filter_summary = build_filter_summary(args)
    tex_source = render_latex(questions, title, filter_summary, args, out_dir=out_path.parent)
    out_path.write_text(tex_source, encoding="utf-8")
    print(f"\n已產生 LaTeX：{out_path}")

    if args.compile:
        print("正在執行 xelatex 編譯 PDF...")
        pdf_path = compile_tex(out_path, passes=2, keep_aux=args.keep_aux)
        print(f"編譯成功！已輸出 PDF：{pdf_path}")


if __name__ == "__main__":
    main()
