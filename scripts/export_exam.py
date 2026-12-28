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
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "db/exams.sqlite"
DEFAULT_OUTPUT_DIR = ROOT / "output"
RESOURCES_DIR = ROOT / "resources/latex"

SUBJECTS = ("MIS", "ITC", "DS")
SUBJECT_ZH = {
    "MIS": "管理資訊系統",
    "ITC": "計算機概論",
    "DS": "資料結構與演算法",
}
SUBJECT_SHORT_ZH = {
    "MIS": "管理資訊系統",
    "ITC": "計算機概論",
    "DS": "資料結構",
}
GROUP_ZH = {
    "IM": "資管組",
    "TECH": "科技組",
}
QUESTION_TYPES = ("選擇題", "簡答（申論）題", "程式題", "題組")
DEFAULT_PER_PAGE_BY_TYPE: dict[str, int] = {}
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


PROTECTED_DIRS = ("pdf", "tex", "db", "resources", "scripts", "tests", "docs", ".agents", ".git")
PROTECTED_FILES = ("README.md", ".gitignore", "AGENTS.md", "CLAUDE.md")
VERBATIM_BLOCK_RE = re.compile(r"\\begin\{(lstlisting|verbatim)\}.*?\\end\{\1\}", re.S)


def _is_protected_path(candidate: Path, root_resolved: Path) -> str | None:
    """Return protected target label if candidate overlaps a protected project path."""
    cand_resolved = candidate.resolve()
    cand_parts_cf = tuple(p.casefold() for p in cand_resolved.parts)
    root_parts_cf = tuple(p.casefold() for p in root_resolved.parts)

    if cand_parts_cf[: len(root_parts_cf)] == root_parts_cf:
        rel_cf = cand_parts_cf[len(root_parts_cf) :]
        if rel_cf and rel_cf[0] in {d.casefold() for d in PROTECTED_DIRS}:
            return f"{rel_cf[0]}/"
        if len(rel_cf) == 1 and rel_cf[0] in {f.casefold() for f in PROTECTED_FILES}:
            return rel_cf[0]

    # Also verify via os.path.samefile() across existing ancestors (handles symlinks, firmlinks, case-insensitive FS).
    protected_targets = [
        (f"{d}/", root_resolved / d) for d in PROTECTED_DIRS
    ] + [
        (f, root_resolved / f) for f in PROTECTED_FILES
    ]
    existing_targets = [(lbl, p) for lbl, p in protected_targets if p.exists()]
    for probe in (candidate, cand_resolved):
        for anc in (probe, *probe.parents):
            if not anc.exists():
                continue
            for lbl, target in existing_targets:
                try:
                    if os.path.samefile(anc, target):
                        return lbl
                except OSError:
                    continue
    return None


def validate_output_path(out_path: Path, *, will_compile: bool = False) -> Path:
    """Resolve output .tex path and refuse overwriting project sources, DB, templates, or site."""
    base_tex = out_path.with_suffix(".tex")
    root_resolved = ROOT.resolve()
    # Always inspect the raw requested path, .tex, and .pdf (even before --compile),
    # plus auxiliary TeX outputs when compiling, resolving every path individually so
    # pre-existing symlinks or case-insensitive variants cannot bypass protection.
    exts = (".tex", ".pdf", ".aux", ".log", ".out", ".toc") if will_compile else (".tex", ".pdf")
    candidates = [out_path, *(base_tex.with_suffix(ext) for ext in exts)]
    for raw_cand in candidates:
        hit = _is_protected_path(raw_cand, root_resolved)
        if hit:
            raise SystemExit(
                f"錯誤：輸出路徑 {raw_cand.resolve()} 位於或指向受保護路徑 {hit}，禁止覆蓋原始試卷、題目、資料庫、程式或網站檔案。"
            )
    if base_tex.exists() and base_tex.is_dir():
        raise SystemExit(f"錯誤：輸出路徑 {base_tex.resolve()} 為既有目錄，請指定 .tex 檔案路徑。")
    return base_tex.resolve()


def strip_leading_qnum(latex_body: str, question_num: str) -> str:
    """Drop a leading「1.」or「4.」that merely repeats the question number shown by the container."""
    if not question_num:
        return latex_body
    return re.sub(rf"^\s*{re.escape(str(question_num))}\s*[.、．](?!\d)\s*", "", latex_body)


def strip_latex_comments(latex_body: str) -> str:
    """Remove internal LaTeX % comments outside lstlisting/verbatim while keeping TeX line-ending %."""
    held: list[str] = []

    def hold(m: re.Match[str]) -> str:
        held.append(m.group(0))
        return f"\x01VERBATIM{len(held) - 1}\x02"

    protected = VERBATIM_BLOCK_RE.sub(hold, latex_body)
    cleaned_lines: list[str] = []
    for line in protected.splitlines():
        if re.match(r"^[ \t]*%", line):
            continue
        # Strip inline comment text after an unescaped %, keeping bare EOL % intact.
        m = re.search(r"(?<!\\)((?:\\\\)*)(%.*)$", line)
        if m:
            comment = m.group(2)
            if comment == "%":
                cleaned_lines.append(line)
            else:
                prefix = line[: m.start(2)]
                if prefix.endswith((" ", "\t")):
                    cleaned_lines.append(prefix.rstrip(" \t"))
                else:
                    cleaned_lines.append(prefix + "%")
        else:
            cleaned_lines.append(line)
    restored = "\n".join(cleaned_lines)
    for idx, block in enumerate(held):
        restored = restored.replace(f"\x01VERBATIM{idx}\x02", block)
    return restored.strip()


def clean_export_body(latex_body: str, question_num: str) -> str:
    """Prepare a question body for standalone/reordered LaTeX export."""
    return strip_latex_comments(strip_leading_qnum(latex_body, question_num))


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

    if "exam_group" in {r[1] for r in cur.execute("PRAGMA table_info(exams)")}:
        group_rows = cur.execute(
            """
            SELECT e.exam_group, COUNT(DISTINCT e.exam_id), COUNT(q.question_id)
            FROM exams e
            LEFT JOIN questions q ON e.exam_id = q.exam_id
            WHERE e.exam_group != ''
            GROUP BY e.exam_group
            ORDER BY e.exam_group
            """
        ).fetchall()
        if group_rows:
            print("\n【組別 (--groups，支援中文組名或代碼如 IM、TECH)】")
            for grp, ecnt, qcnt in group_rows:
                print(f"  {grp}: {ecnt} 卷 / {qcnt} 題")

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


def shared_scenario(notes: str | None) -> tuple[str, tuple[int, int] | None] | None:
    """試卷開頭的共用情境 → (內文, 適用題號起迄)；只有大題標題時回傳 None。"""
    text = re.sub(r"\\subsection\*\{.*?\}[ \t]*$", "", notes or "", flags=re.M).strip()
    if not text:
        return None
    m = re.search(r"(\d+)\s*(?:—|–|--|-|~|to)\s*(\d+)", text)
    return text, (int(m[1]), int(m[2])) if m else None


def uses_scenario(q: dict, span: tuple[int, int] | None) -> bool:
    """情境只屬於第一大題；沒寫明題號時視為整個大題適用。"""
    if q["section_num"] != "I":
        return False
    return span is None or (q["question_num"].isdigit() and span[0] <= int(q["question_num"]) <= span[1])


def query_questions(con: sqlite3.Connection, args: argparse.Namespace) -> list[dict]:
    schools = split_csv_args(args.schools)
    years = parse_int_ranges(args.years)
    subjects = [s.upper() for s in split_csv_args(args.subjects)]
    groups_raw = split_csv_args(getattr(args, "groups", None))
    groups = [GROUP_ZH.get(g.upper(), g) for g in groups_raw]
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
    has_exam_group = "exam_group" in {r[1] for r in con.execute("PRAGMA table_info(exams)")}
    if subjects:
        where.append(f"e.subject IN ({','.join('?' * len(subjects))})")
        params.extend(subjects)
    if groups:
        if not has_exam_group:
            raise SystemExit("錯誤：目前資料庫尚未包含 exam_group 欄位，請先執行 `python3 scripts/build_exam_db.py --build`。")
        where.append(f"e.exam_group IN ({','.join('?' * len(groups))})")
        params.extend(groups)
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
            escaped = kw.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            where.append(r"(q.plain_text LIKE ? ESCAPE '\' OR q.latex_body LIKE ? ESCAPE '\')")
            like_pat = f"%{escaped}%"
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
        "year_desc": "e.year DESC, e.school ASC, CASE e.subject WHEN 'MIS' THEN 1 WHEN 'ITC' THEN 2 ELSE 3 END, e.exam_id ASC, q.seq_in_exam ASC",
        "year_asc": "e.year ASC, e.school ASC, CASE e.subject WHEN 'MIS' THEN 1 WHEN 'ITC' THEN 2 ELSE 3 END, e.exam_id ASC, q.seq_in_exam ASC",
        "school": "e.school ASC, e.year DESC, CASE e.subject WHEN 'MIS' THEN 1 WHEN 'ITC' THEN 2 ELSE 3 END, e.exam_id ASC, q.seq_in_exam ASC",
        "subject": "CASE e.subject WHEN 'MIS' THEN 1 WHEN 'ITC' THEN 2 ELSE 3 END, e.year DESC, e.school ASC, e.exam_id ASC, q.seq_in_exam ASC",
        "exam": "e.exam_id ASC, q.seq_in_exam ASC",
    }
    effective_order = args.order or ("school" if args.group_by == "exam" else "year_desc")
    order_clause = order_map[effective_order]

    # Older standalone databases predate the optional section heading and exam_group.
    section_field = ("q.section_instructions" if "section_instructions" in
                     {r[1] for r in con.execute("PRAGMA table_info(questions)")}
                     else "'' AS section_instructions")
    group_field = "e.exam_group" if has_exam_group else "'' AS exam_group"
    sql = f"""
        SELECT
            q.question_id, q.exam_id, q.seq_in_exam, q.question_type,
            q.section_num, {section_field}, q.question_num, q.original_qnum, q.problem_label,
            q.latex_body, q.unit_label_raw, q.has_tikz, q.has_unclear_fig, q.has_table, q.has_code,
            e.year, e.school, e.school_code, e.subject, {group_field}, e.reference_notes,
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

    rng = random.Random(args.seed) if args.shuffle else None
    ordered_rows: list[dict] = []

    if args.group_by == "exam":
        grouped_exam: dict[str, list[dict]] = {}
        for row in rows:
            grouped_exam.setdefault(row["exam_id"], []).append(row)
        for items in grouped_exam.values():
            if rng is not None:
                rng.shuffle(items)
            if args.per_type_limit and args.per_type_limit > 0:
                items = items[: args.per_type_limit]
            ordered_rows.extend(items)
    else:
        grouped: dict[str, list[dict]] = defaultdict(list)
        for row in rows:
            grouped[row["question_type"]].append(row)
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
    if getattr(args, "groups", None):
        grps = [GROUP_ZH.get(g.upper(), g) for g in split_csv_args(args.groups)]
        summary.append(("組別", "、".join(grps)))
    if args.schools:
        summary.append(("學校", "、".join(split_csv_args(args.schools))))
    if args.years:
        summary.append(("年度", "、".join(split_csv_args(args.years))))
    if args.units and not args.hide_units:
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
    if not summary and args.hide_units and args.units:
        summary.append(("篩選條件", "專題選題"))
    return summary


def default_title_and_filename(args: argparse.Namespace) -> tuple[str, str]:
    parts: list[str] = []
    if args.subjects:
        parts.append("_".join(s.upper() for s in split_csv_args(args.subjects)))
    if getattr(args, "groups", None):
        grps = [GROUP_ZH.get(g.upper(), g) for g in split_csv_args(args.groups)]
        parts.append("、".join(grps))
    if args.schools:
        s = split_csv_args(args.schools)
        parts.append("、".join(s[:2]) + (f"等{len(s)}校" if len(s) > 2 else ""))
    if args.years:
        parts.append("、".join(split_csv_args(args.years)) + "學年")
    title_parts = parts.copy() if args.hide_units else parts
    if args.units:
        u = split_csv_args(args.units)
        parts.append("、".join(u[:2]) + (f"等{len(u)}單元" if len(u) > 2 else ""))

    group_suffix = "_依試卷" if getattr(args, "group_by", "type") == "exam" else ""
    sol_suffix = "_含詳解" if args.with_solutions else ""
    suffix = group_suffix + sol_suffix
    title = "資管所考古題精選：" + "｜".join(title_parts) if title_parts else "資管所考古題精選試題卷"
    if args.with_solutions:
        title += "（含詳解）"
    stem = sanitize_filename("_".join(parts) + suffix) if parts else "exam_export" + suffix
    return title, stem


def portable_preamble():
    """Keep the shared packages and supply fallbacks for legacy fixed-font templates."""
    source = (RESOURCES_DIR / "preamble.tex").read_text(encoding="utf-8")
    if r"\IfFontExistsTF{LiSongPro}" not in source:
        source = source.replace(r"\setCJKmainfont{LiSongPro}", r"""\IfFontExistsTF{LiSongPro}{\setCJKmainfont{LiSongPro}}{%
  \IfFontExistsTF{Songti TC}{\setCJKmainfont{Songti TC}}{%
    \IfFontExistsTF{Noto Serif CJK TC}{\setCJKmainfont{Noto Serif CJK TC}}{%
      \setCJKmainfont{FandolSong-Regular.otf}}}}""")
    if r"\IfFontExistsTF{BiauKaiTC-Regular}" not in source:
        source = source.replace(r"\setCJKfamilyfont{kai}{BiauKaiTC-Regular}", r"""\IfFontExistsTF{BiauKaiTC-Regular}{\setCJKfamilyfont{kai}{BiauKaiTC-Regular}}{%
  \IfFontExistsTF{Kaiti TC}{\setCJKfamilyfont{kai}{Kaiti TC}}{%
    \setCJKfamilyfont{kai}{FandolKai-Regular.otf}}}""")
    return source


def render_latex(
    questions: list[dict],
    title: str,
    filter_summary: list[tuple[str, str]],
    args: argparse.Namespace,
    out_dir: Path | None = None,
) -> str:
    group_by = getattr(args, "group_by", "type")
    # Each group tuple: (exam ID or type, section title, items)
    groups: list[tuple[str, str, list[dict]]] = []

    if group_by == "exam":
        by_exam: dict[str, list[dict]] = {}
        for q in questions:
            by_exam.setdefault(q["exam_id"], []).append(q)
        for exam_id, items in by_exam.items():
            q0 = items[0]
            subj_zh = SUBJECT_SHORT_ZH.get(q0["subject"], q0["subject"])
            grp_suffix = f"（{q0['exam_group']}）" if q0.get("exam_group") else ""
            sec_title = f"{q0['school']}-{q0['year']}年-{subj_zh}{grp_suffix}"
            groups.append((exam_id, sec_title, items))
        overview_label = "試卷總覽："
        overview_items = [
            f"{escape_latex(sec_title)}（{len(items)} 題）"
            for _, sec_title, items in groups
        ]
    else:
        by_type: dict[str, list[dict]] = defaultdict(list)
        for q in questions:
            by_type[q["question_type"]].append(q)
        for qt in QUESTION_TYPES:
            if by_type.get(qt):
                sec_num = ZH_NUMS[len(groups)] if len(groups) < len(ZH_NUMS) else str(len(groups) + 1)
                sec_title = f"{sec_num}、{qt}（共 {len(by_type[qt])} 題）"
                groups.append((qt, sec_title, by_type[qt]))
        overview_label = "題型總覽："
        overview_items = [
            f"{ZH_NUMS[idx]}、{qt}（{len(items)} 題）"
            for idx, (qt, _, items) in enumerate(groups)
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
        "../resources/latex/",
        "resources/latex/",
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
        r"\usepackage[titles]{tocloft}",
        r"",
        portable_preamble(),
        r"\input{exam_style.tex}",
        r"\pgfplotsset{compat=1.18}",
        r"",
        r"\setlength{\headheight}{15pt}",
        r"\setlength{\parindent}{0pt}",
        r"\renewcommand{\baselinestretch}{1.35}",
        r"\renewcommand{\contentsname}{Table of Problems}",
        r"\setcounter{tocdepth}{2}",
        r"\renewcommand{\cftsecleader}{\cftdotfill{\cftdotsep}}",
        r"\setlength{\cftbeforesecskip}{6pt}",
        r"\setlength{\cftbeforesubsecskip}{1.5pt}",
        r"\setlength{\cftsecindent}{0em}",
        r"\setlength{\cftsubsecindent}{1.8em}",
        r"\hypersetup{bookmarks=true, bookmarksopen=true, bookmarksopenlevel=1}",
        r"\newcommand{\currentproblem}{}",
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

    has_toc = not getattr(args, "no_toc", False)
    lhead_text = (
        f"\\hyperlink{{tocpage}}{{{escape_latex(title)}}}"
        if has_toc
        else escape_latex(title)
    )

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
        r"\fancyfoot{}",
        f"\\lhead{{\\small {lhead_text}}}",
        r"\rhead{\small \currentproblem}",
        r"\cfoot{\small 第 \thepage\ 頁}",
        r"",
        r"% =========================================================================",
        r"% 第一頁：標題、考科／篩選條件、總覽",
        r"% =========================================================================",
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
        f"    {{\\footnotesize\\sffamily \\textbf{{{overview_label}}}{overview_line}}}",
        r"\end{tcolorbox}",
        r"\clearpage",
    ])

    if has_toc:
        lines.extend([
            r"% =========================================================================",
            r"% 第二頁起：Table of Problems（題型或試卷為 section、題目小標為 subsection）",
            r"% =========================================================================",
            r"\gdef\currentproblem{Table of Problems}",
            r"\phantomsection",
            r"\hypertarget{tocpage}{}",
            r"\pdfbookmark[1]{Table of Problems}{tocpage}",
            r"\begingroup",
            r"\renewcommand{\baselinestretch}{1.15}\small",
            r"\tableofcontents",
            r"\endgroup",
            r"\clearpage",
        ])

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

    number = 0
    scenario_at: dict[str, int] = {}  # exam_id → 印出共用情境的題號
    for g_idx, (_, sec_title, items) in enumerate(groups):
        if g_idx > 0:
            lines.append(r"\clearpage")

        page_count = 0
        sec_title_tex = escape_latex(sec_title)

        first_q = items[0]
        first_label = first_q.get("problem_label") or f"{first_q['school']}-{first_q['year']}-{first_q['subject']}-{first_q['original_qnum']}"
        lines.extend([
            "",
            f"\\gdef\\currentproblem{{{escape_latex(first_label)}}}",
            r"\phantomsection",
            f"\\section*{{{sec_title_tex}}}",
            f"\\addcontentsline{{toc}}{{section}}{{{sec_title_tex}}}",
            r"\vspace{-2mm}",
        ])

        if args.reset_numbering_per_type:
            lines.append(r"\makeatletter\setcounter{tcb@cnt@myexer}{0}\makeatother")
            number = 0
            scenario_at.clear()  # 題號重新起算，「情境同第 X 題」不能跨大題

        for i, q in enumerate(items):
            units_str = "" if args.hide_units else escape_latex(q["unit_label_raw"])
            qnum_str = escape_latex(str(q["original_qnum"]))
            school_str = escape_latex(q["school"])
            qtype_str = escape_latex(q["question_type"])
            prob_label = q.get("problem_label") or f"{q['school']}-{q['year']}-{q['subject']}-{q['original_qnum']}"
            prob_label_tex = escape_latex(prob_label)

            lines.append("")
            if not args.hide_tag:
                lines.append(f"% --- {q['question_id']} ({prob_label}) ---")
            lines.append(f"\\gdef\\currentproblem{{{prob_label_tex}}}")
            lines.append(r"\phantomsection")
            lines.append(f"\\addcontentsline{{toc}}{{subsection}}{{{prob_label_tex}}}")
            number += 1
            same_as = 0
            scenario = shared_scenario(q.get("reference_notes"))
            if scenario and uses_scenario(q, scenario[1]):
                same_as = scenario_at.get(q["exam_id"], 0)
                if not same_as:
                    scenario_at[q["exam_id"]] = number
                    lines.extend([r"\par\medskip", scenario[0], r"\par\medskip"])
            if not args.hide_tag:
                subj_tag = f"{q['subject']}（{escape_latex(q['exam_group'])}）" if q.get("exam_group") else q["subject"]
                lines.append(
                    f"\\begin{{examtag}}{{{q['year']}}}{{{school_str}}}{{{subj_tag}}}"
                    f"{{{qtype_str}}}{{{qnum_str}}}{{{units_str}}}"
                )
                lines.append(r"\end{examtag}")

            lines.append(r"\begin{exercise}")
            if same_as:
                lines.append(f"{{\\small 情境同第 {same_as} 題。\\par}}\\smallskip")
            if q.get("section_instructions"):
                lines.append(r"{\small\bfseries " + q["section_instructions"] + r"\par}\smallskip")
            lines.append(clean_export_body(q["latex_body"], q.get("question_num", "")))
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
            page_count += 1
            per_page = per_page_by_type.get(q["question_type"], default_per_page)
            if not args.with_solutions:
                lines.append(r"\vfill")
            if not is_last_in_group:
                next_limit = per_page_by_type.get(items[i + 1]["question_type"], default_per_page)
                if args.with_solutions or page_count >= per_page or next_limit != per_page:
                    lines.append(r"\clearpage")
                    page_count = 0

    lines.extend(["", r"\end{document}", ""])
    return "\n".join(lines)


def tex_tool(name: str) -> str:
    """TeX 執行檔路徑；從 GUI 或排程啟動時 PATH 常缺少 MacTeX，改用預設位置。"""
    path = shutil.which(name) or f"/Library/TeX/texbin/{name}"
    if not Path(path).exists():
        raise SystemExit(f"錯誤：找不到 {name}，請確認已安裝 TeX Live / MacTeX。")
    return path


def _safe_replace_file(src: Path, dst: Path) -> None:
    """Copy src into dst.parent and atomically replace dst without following a symlink at dst."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dst.parent, prefix=f".{dst.name}.", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        shutil.copyfile(src, tmp_path)
        tmp_path.replace(dst)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def compile_tex(tex_path: Path, passes: int = 3, keep_aux: bool = False) -> Path:
    xelatex = tex_tool("xelatex")

    tex_path = validate_output_path(tex_path, will_compile=True)
    out_dir = tex_path.parent
    env = os.environ.copy()
    # A missing optional font is expected during fallback probing.
    env.setdefault("MISSFONT_LOG", os.devnull)
    res_dir_str = RESOURCES_DIR.resolve().as_posix()
    existing_texinputs = env.get("TEXINPUTS", "")
    env["TEXINPUTS"] = f"{res_dir_str}:{existing_texinputs}" if existing_texinputs else f"{res_dir_str}:"

    with tempfile.TemporaryDirectory(prefix="mis-export-compile-") as work_dir_str:
        work_dir = Path(work_dir_str)
        toc_file = work_dir / f"{tex_path.stem}.toc"
        cmd = [
            xelatex,
            "-interaction=nonstopmode",
            "-halt-on-error",
            f"-output-directory={work_dir}",
            str(tex_path),
        ]
        prev_toc = None
        for p in range(1, max(passes, 3) + 1):
            proc = subprocess.run(cmd, cwd=str(out_dir), env=env, capture_output=True, text=True)
            if proc.returncode != 0:
                tmp_log = work_dir / f"{tex_path.stem}.log"
                log_dst = tex_path.with_suffix(".log")
                if tmp_log.exists():
                    _safe_replace_file(tmp_log, log_dst)
                log_tail = "\n".join(proc.stdout.splitlines()[-35:])
                raise SystemExit(
                    f"xelatex 第 {p} 次編譯失敗（exit {proc.returncode}）。\n"
                    f"請檢查日誌：{log_dst}\n"
                    f"--- 錯誤尾段 ---\n{log_tail}"
                )
            cur_toc = toc_file.read_text(encoding="utf-8", errors="ignore") if toc_file.exists() else ""
            if p >= 2 and cur_toc == prev_toc:
                break
            prev_toc = cur_toc

        # Re-verify destination paths right before moving artifacts out of the temporary directory.
        tex_path = validate_output_path(tex_path, will_compile=True)
        pdf_path = tex_path.with_suffix(".pdf")
        _safe_replace_file(work_dir / f"{tex_path.stem}.pdf", pdf_path)
        if keep_aux:
            for ext in (".aux", ".log", ".out", ".toc"):
                aux_src = work_dir / f"{tex_path.stem}{ext}"
                if aux_src.exists():
                    _safe_replace_file(aux_src, tex_path.with_suffix(ext))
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
    parser.add_argument("--group", "--groups", dest="groups", action="append", help="試卷組別（如 資管組,科技組 或 IM,TECH，逗號分隔）")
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
    parser.add_argument(
        "--group-by",
        choices=("type", "exam"),
        default="type",
        help="分組與目錄 section 方式：type＝依題型分組（預設）、exam＝依學校+年份+考科分組（如 成功大學-115年-資料結構）",
    )
    parser.add_argument(
        "--order",
        choices=("year_desc", "year_asc", "school", "subject", "exam"),
        default=None,
        help="排序方式（--group-by type 預設 year_desc；--group-by exam 預設 school）",
    )
    parser.add_argument("--shuffle", action="store_true", help="於各分組內部隨機抽題排序")
    parser.add_argument("--seed", type=int, default=42, help="搭配 --shuffle 使用之隨機種子（預設：42）")
    parser.add_argument("--per-type-limit", "--per-group-limit", dest="per_type_limit", type=int, default=0, help="每個分組最多收錄題數（0 表示不限）")
    parser.add_argument("--limit", type=int, default=0, help="整份試卷最多收錄總題數（0 表示不限）")

    # Layout & output
    parser.add_argument("--per-page", type=int, default=1, help="每頁題數（預設：1，所有題型皆為 1 題 1 頁）")
    parser.add_argument("--per-page-type", action="append", help="覆寫特定題型每頁題數（如 選擇題=2）")
    parser.add_argument("--title", type=str, default="", help="自訂卷頭標題（留空自動生成）")
    parser.add_argument("--hide-units", action="store_true", help="隱藏題目、封面與自動標題的單元，自訂標題照原文顯示")
    parser.add_argument("--hide-tag", action="store_true", help="完全隱藏題目上方 Tag 欄")
    parser.add_argument("--reset-numbering-per-type", "--reset-numbering-per-group", dest="reset_numbering_per_type", action="store_true", help="切換分組時將題目編號重置為「題目 1」")
    parser.add_argument("--toc", action="store_true", help="（相容參數，預設已於第 2 頁起輸出 Table of Problems）")
    parser.add_argument("--no-toc", action="store_true", help="略過 Table of Problems 目錄頁")
    parser.add_argument("-o", "--output", type=Path, default=None, help="輸出 .tex 路徑（預設自動命名存於 output/）")
    parser.add_argument("--dry-run", action="store_true", help="僅預覽符合條件的題數與題型分布，不寫入檔案")
    parser.add_argument("--compile", action="store_true", help="匯出 .tex 後自動以 xelatex 編譯成 PDF")
    parser.add_argument("--keep-aux", action="store_true", help="編譯後保留 .aux/.log/.out/.toc 輔助檔")

    parser.add_argument("--from-tex", type=Path, help="直接驗證並原序匯出單份 tex/<學校>/*.tex，略過 SQLite，僅搭配 -o、--compile、--keep-aux")
    args = parser.parse_args()
    if args.from_tex:
        allowed = {"from_tex", "output", "compile", "keep_aux"}
        used = [key for key, val in vars(args).items()
                if key not in allowed and val != parser.get_default(key)]
        if used:
            parser.error("--from-tex 僅接受 -o、--compile、--keep-aux，不支援資料庫篩選或重新排版")
    return args


def export_source(args):
    """Compile a snapshot of the actual fragment, including all out-of-block content."""
    if __package__:
        from . import build_exam_db as builder
    else:
        import build_exam_db as builder
    path = args.from_tex.resolve()
    if path.parent.parent != ROOT / "tex" or path.suffix != ".tex" or not path.is_file():
        raise SystemExit("請指定專案內的 tex/<學校>/<exam_id>.tex")
    out = validate_output_path(args.output or DEFAULT_OUTPUT_DIR / f"audit_{path.stem}.tex", will_compile=args.compile)
    source = path.read_text(encoding="utf-8-sig")
    issues = []
    _, blocks = builder.read_exam(path, builder.curriculum_catalog(), issues, source=source)
    for rel, line, kind, msg in issues:
        print(f"{rel}:{line}: {kind}: {msg}")
    if any(issue[2] == "error" for issue in issues):
        raise SystemExit("原始試卷驗證失敗")
    template = (RESOURCES_DIR / "main_template.tex").read_text(encoding="utf-8")
    prefix, end = template.rsplit(r"\end{document}", 1)
    prefix = prefix.replace(r"\input{preamble.tex}", portable_preamble())
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(prefix + "\n" + source + "\n" + r"\end{document}" + end, encoding="utf-8")
    print(f"已直接匯出 {path.name} 原序 {len(blocks)} 題至 {out}")
    if args.compile:
        print(f"編譯成功！已輸出 PDF：{compile_tex(out, keep_aux=args.keep_aux)}")


def main() -> None:
    args = parse_args()
    if args.from_tex:
        return export_source(args)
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
    raw_out = args.output if args.output is not None else (DEFAULT_OUTPUT_DIR / f"{auto_stem}.tex")
    out_path = validate_output_path(raw_out, will_compile=args.compile)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    filter_summary = build_filter_summary(args)
    tex_source = render_latex(questions, title, filter_summary, args, out_dir=out_path.parent)
    out_path.write_text(tex_source, encoding="utf-8")
    print(f"\n已產生 LaTeX：{out_path}")

    if args.compile:
        print("正在執行 xelatex 編譯 PDF...")
        pdf_path = compile_tex(out_path, passes=3, keep_aux=args.keep_aux)
        print(f"編譯成功！已輸出 PDF：{pdf_path}")


if __name__ == "__main__":
    main()
