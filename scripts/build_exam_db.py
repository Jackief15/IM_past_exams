#!/usr/bin/env python3
"""Validate transcribed MIS/ITC/DS exams, or rebuild SQLite, JSON, stats, and unclear_figures.md."""

import argparse
from collections import Counter
from contextlib import closing, contextmanager
from datetime import date, datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
import tempfile

try:
    import fcntl
except ImportError:  # pragma: no cover - non-POSIX fallback
    fcntl = None

ROOT = Path(__file__).resolve().parents[1]
RESOURCES = ROOT / "resources"
CURRICULUM = RESOURCES / "curriculum_units.md"
SCHEMA = RESOURCES / "db_schema.md"

FILENAME = re.compile(r"([A-Z0-9]+)_(\d{3})_(MIS|ITC|DS)(?:_([A-Z0-9]+))?")
UNIT_CODE = re.compile(r"(MIS|ITC|DS)-(?:\d{2}|APP)")
SUBJECTS = ("MIS", "ITC", "DS")
SUBJECT_ZH = {
    "MIS": "管理資訊系統",
    "ITC": "計算機概論",
    "DS": "資料結構與演算法",
}
GROUP_ZH = {
    "IM": "資管組",
    "TECH": "科技組",
}
TYPES = ("選擇題", "簡答（申論）題", "程式題", "題組")
QNUM_PATTERN = re.compile(r"^([IVXLCDM]+)-((?:[A-Za-z0-9]+(?:\.[A-Za-z0-9]+)*|\([A-Za-z0-9]+\))(?:\([A-Za-z0-9]+\))*(?:--[A-Za-z0-9]+)?)$")
AUDITED_HEADER_RE = re.compile(
    r"[ \t]*%[ \t]*Audited:[ \t]*(\d{4}-\d{2}-\d{2})[ \t]*\|"
    r"[ \t]*([^|<>\r\n]+?)[ \t]*\|[ \t]*PDF\+TikZ\+Compile verified[ \t]*"
)
AUDIT_OK_RE = re.compile(r"[ \t]*%[ \t]*\[Audit-OK\][ \t]*")
DB_EXCLUDE_RE = re.compile(r"[ \t]*%[ \t]*\[DB-Exclude\][ \t]*(\S.*?)[ \t]*")
SECTION_TITLE = re.compile(r"(?m)^[ \t]*\\subsection\*\{(.+)\}[ \t]*$")


def audited_header(source):
    """Only the leading comment block can certify a file."""
    if re.search(r"(?m)^[ \t]*%[ \t]*TODO-TEXT:", LSTLISTING.sub("", source)):
        return False
    stamps = []
    for line in source.splitlines():
        if line.strip() and not line.lstrip().startswith("%"):
            break
        if re.match(r"^\s*%\s*Audited:", line):
            stamps.append(line)
    match = AUDITED_HEADER_RE.fullmatch(stamps[0]) if len(stamps) == 1 else None
    if not match or not match[2].strip() or match[2].strip().lower() in {"pending", "todo"}:
        return False
    try:
        date.fromisoformat(match[1])
    except ValueError:
        return False
    return True


def db_exclude_reason(source, line_start):
    """Reason given by a % [DB-Exclude] line in the comment lines directly above a tag."""
    for line in reversed(source[:line_start].splitlines()):
        if not line.lstrip().startswith("%"):
            break
        match = DB_EXCLUDE_RE.fullmatch(line)
        if match:
            return match[1]
    return ""


def roman_section(n):
    result = ""
    for value, symbol in ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
                          (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
                          (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        count, n = divmod(n, value)
        result += symbol * count
    return result


TOKEN = re.compile(r"\\(begin|end)\s*\{([A-Za-z0-9*]+)\}|\\[A-Za-z@]+|\\[^\n]|[{}]")
TAG_FIELDS = re.compile(r"\s*" + r"\{([^{}\n]*)\}\s*" * 6)
LSTLISTING = re.compile(r"\\begin\s*\{lstlisting\}(?:\[[^\]]*\])?(.*?)\\end\s*\{lstlisting\}", re.S)

LEAK = re.compile(
    r"參考\s*答案|參考\s*簡答|標準解答|完整詳解|答案\s*[卷卡]"
    r"|\\begin\s*\{(?:answer|solution|solutionbox)s?\}"
    r"|(?:[占佔]|每小?題(?:各|得)?)\s*\d+\s*分(?![鐘貝比之])"
    r"|\(\s*\d+\s*(?:%|pts?|points?)(?:\s+in\s+total)?\s*\)"
    r"|\[\s*\d+\s*(?:%|pts?|points?)(?:,\s*[^\]]+)?\s*\]"
    r"|（\s*(?:[占佔]?\s*)?\d+\s*分\s*）",
    re.I,
)


def curriculum_catalog():
    """Parse the 64 canonical MIS/ITC/DS units from curriculum_units.md."""
    reference = CURRICULUM.read_text(encoding="utf-8")
    whitelist = re.search(r"^\x60{3}text\n(.*?)^\x60{3}$", reference, re.M | re.S)
    if not whitelist:
        raise ValueError("curriculum_units.md 缺少白名單區塊")
    names = [line.strip() for line in whitelist[1].splitlines() if line.strip()]
    rows = re.findall(r"^\| \x60([^|]+)\x60 \| \x60([^|]+)\x60 \| ([^|]+) \|", reference, re.M)
    meta = {}
    for code, name, en_title in rows:
        code = code.strip()
        name = name.strip()
        en_title = en_title.strip()
        if UNIT_CODE.fullmatch(code):
            if name in meta:
                raise ValueError(f"單元名稱重複：{name}")
            meta[name] = (code, en_title)
    if len(names) != 64 or len(set(names)) != 64 or meta.keys() != set(names):
        missing = set(names) - set(meta)
        extra = set(meta) - set(names)
        raise ValueError(f"白名單與單元總表不一致：missing={missing}, extra={extra}")

    catalog = {}
    for order, name in enumerate(names, 1):
        code, en_title = meta[name]
        subject = UNIT_CODE.fullmatch(code).group(1)
        catalog[name] = {
            "unit_name": name,
            "unit_code": code,
            "subject": subject,
            "english_title": en_title,
            "sort_order": order,
        }
    return catalog


def mask_comments(text):
    return re.sub(
        r"\\[^\n]|%[^\n]*",
        lambda m: " " * len(m[0]) if m[0].startswith("%") else m[0],
        text,
    )


def mask_comments_and_listings(text):
    """Keep character offsets and line numbers intact."""
    masked = mask_comments(text)

    def _blank_listing(match):
        raw = match[0]
        # Replace contents with spaces/newlines (preserving line numbers) so braces inside code are ignored
        return re.sub(r"[^\n]", " ", raw)

    return LSTLISTING.sub(_blank_listing, masked)


def extract_unclear_figs(text, report=None):
    """Extract all \\unclearfig{loc}{desc} occurrences with balanced-brace parsing."""
    text = mask_comments_and_listings(text)
    results = []
    pattern = re.compile(r"\\unclearfig\b")
    pos = 0
    while True:
        m = pattern.search(text, pos)
        if not m:
            break
        args = []
        idx = m.end()
        ok = True
        for _ in range(2):
            while idx < len(text) and text[idx].isspace():
                idx += 1
            if idx >= len(text) or text[idx] != "{":
                ok = False
                break
            depth = 0
            start = idx + 1
            while idx < len(text):
                ch = text[idx]
                if ch == "\\" and idx + 1 < len(text):
                    idx += 2
                    continue
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        args.append(text[start:idx].strip())
                        idx += 1
                        break
                idx += 1
            else:
                ok = False
                break
        if ok and len(args) == 2 and all(args):
            results.append({"location": args[0], "description": args[1]})
            pos = idx
        else:
            if report:
                report(m.start(), "error", r"\unclearfig 須有兩個非空參數（位置、描述）")
            pos = m.end()
    return results


def plain_text(latex):
    latex = re.sub(r"\\(?:begin|end)\s*\{[^{}]+\}", " ", latex)
    latex = re.sub(r"\\[A-Za-z@]+|\\[,\s!;]", " ", latex)
    latex = re.sub(r"\\([%&#_$])", r"\1", latex)
    return " ".join(re.sub(r"[{}$]|\\[\\()[\]]", " ", latex).split())


def scan_structure(active, report):
    braces, environments, markers = [], [], []
    for token in TOKEN.finditer(active):
        if token[0] == "{":
            braces.append(token.start())
        elif token[0] == "}":
            if braces:
                braces.pop()
            else:
                report(token.start(), "error", "多餘的右大括號")
        elif token[1]:
            action, env = token.groups()
            if env in {"examtag", "exercise"}:
                markers.append(token)
            if action == "begin":
                environments.append(token)
            elif environments and environments[-1][2] == env:
                environments.pop()
            else:
                report(token.start(), "error", f"環境 {env} 的結尾未與開頭配對")
    for offset in braces:
        report(offset, "error", "左大括號未閉合")
    for token in environments:
        report(token.start(), "error", f"環境 {token[2]} 未閉合")
    return markers


def read_exam(path, catalog, issues, *, source=None):
    relative = path.relative_to(ROOT).as_posix()

    def report(offset, kind, message):
        issues.append((relative, source.count("\n", 0, offset) + 1, kind, message))

    try:
        if source is None:
            source = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        issues.append((relative, 1, "error", str(error)))
        return None, []

    stem = FILENAME.fullmatch(path.stem)
    if not stem:
        report(0, "error", "檔名須符合 <學校代碼>_<年度>_<MIS|ITC|DS>[_<組別代碼>].tex（例如 NCKU_114_MIS.tex、NCCU_114_ITC_TECH.tex）")
        return None, []

    school_code, year, subject, group_code = stem.groups()
    if group_code is not None and group_code not in GROUP_ZH:
        allowed = "、".join(f"{k}({v})" for k, v in GROUP_ZH.items())
        report(0, "error", f"未知的組別代碼 {group_code!r}，允許：{allowed}")
        return None, []
    exam_group = GROUP_ZH.get(group_code, "")
    school = path.parent.name
    expected = (year, school, subject)

    active = mask_comments_and_listings(source)
    markers = scan_structure(active, report)
    is_audited_file = audited_header(source)
    if not is_audited_file and re.search(r"(?m)^[ \t]*%[ \t]*Audited:", LSTLISTING.sub("", source)):
        report(0, "error", "文字缺漏未補齊不得簽註。稽核戳記須在檔頭且唯一，格式為 % Audited: YYYY-MM-DD | Agent | PDF+TikZ+Compile verified")
    seen_numbers = set()
    section_index = previous_end = 0
    section_instructions = ""
    last_section = None

    for hit in re.finditer(r"\\(?:documentclass|usepackage)\b|\\begin\s*\{document\}", active):
        report(hit.start(), "error", "試卷片段含有獨立文件的前言命令")
    for hit in LEAK.finditer(active):
        report(hit.start(), "error", f"疑似殘留配分或答案文字 {hit[0]!r}")

    questions = []
    i = 0
    while i < len(markers):
        tag = markers[i]
        if tag.groups() != ("begin", "examtag"):
            report(tag.start(), "error", f"無對應題目區塊的 {tag[0]}")
            i += 1
            continue
        block = markers[i + 1 : i + 4]
        if [t.groups() for t in block] != [
            ("end", "examtag"),
            ("begin", "exercise"),
            ("end", "exercise"),
        ]:
            report(tag.start(), "error", "examtag 後須緊接一個完整 exercise")
            i += 1
            continue
        tag_end, exercise, exercise_end = block
        i += 4

        fields = TAG_FIELDS.fullmatch(active[tag.end() : tag_end.start()])
        if not fields:
            report(tag.start(), "error", "examtag 必須有且僅有 6 個參數：{年度}{學校}{考科}{題型}{大題-題號}{單元}")
            continue
        if active[tag_end.end() : exercise.start()].strip():
            report(tag.start(), "error", "examtag 與 exercise 之間含有其他內容")
        if fields.groups()[:3] != expected:
            report(tag.start(), "error", f"前三欄為 {fields.groups()[:3]!r}，與路徑/檔名 {expected!r} 不符")

        question_type, original_qnum, raw_units = fields.groups()[3:]
        if question_type not in TYPES:
            report(tag.start(), "error", f"非標準題型 {question_type!r}，允許：{TYPES}")
        qnum_match = QNUM_PATTERN.fullmatch(original_qnum)
        if not qnum_match:
            report(tag.start(), "error", f"題號須符合統一格式 <羅馬大題>-<題號>（如 I-3、II-2），收到 {original_qnum!r}")
            section_num, question_num = "", original_qnum
        else:
            section_num, question_num = qnum_match.groups()
            if original_qnum in seen_numbers:
                report(tag.start(), "error", f"同卷題號重複：{original_qnum}")
            seen_numbers.add(original_qnum)
            if section_num != last_section:
                section_index += 1
                expected_section = roman_section(section_index)
                if section_num != expected_section:
                    report(tag.start(), "error", f"羅馬大題須從 I 依序排列，預期 {expected_section}，收到 {section_num}")
                section_instructions = ""
                last_section = section_num

        # Carry the original heading only within its own Roman section.
        headings = SECTION_TITLE.findall(active[previous_end:tag.start()])
        if headings:
            section_instructions = headings[-1].strip()
        previous_end = exercise_end.end()

        units = raw_units.split(", ")
        unknown = [name for name in units if name not in catalog]
        if unknown:
            report(tag.start(), "error", f"空白或非白名單單元 {unknown!r}，請用半形逗號加單一空格分隔")
        if len(set(units)) != len(units):
            report(tag.start(), "error", f"單元重複 {raw_units!r}")
        if len(units) > 4:
            report(tag.start(), "error", f"單題最多 4 個單元，收到 {len(units)} 個")
        if not unknown:
            sorted_units = sorted(units, key=lambda name: catalog[name]["sort_order"])
            if units != sorted_units:
                report(tag.start(), "error", f"單元排序須依考科與章節順序調整：{raw_units} → {', '.join(sorted_units)}")

        body_raw = source[exercise.end() : exercise_end.start()].strip()
        active_body = active[exercise.end():exercise_end.start()]

        def body_issue(offset, kind, message):
            report(exercise.end() + offset, kind, message)

        scan_structure(active_body, body_issue)
        # Preserve code-only questions, but not comments or empty listings.
        listings = list(LSTLISTING.finditer(mask_comments(body_raw)))
        if not active_body.strip() and not any(body_raw[m.start(1):m.end(1)].strip() for m in listings):
            report(exercise.start(), "error", "exercise 題幹為空")
        opened = None
        for marker in re.finditer(r"\\[^\n]|\${1,2}", active_body):
            if not marker[0].startswith("$"):
                continue
            if opened is None:
                opened = marker
            elif marker[0] == opened[0]:
                opened = None
            else:
                body_issue(marker.start(), "error", "數學模式 $ 與 $$ 不匹配")
                opened = None
        if opened is not None:
            body_issue(opened.start(), "error", f"數學模式 {opened[0]} 未成對")
        seq = len(questions) + 1
        question_id = f"{path.stem}__{seq:02d}"
        unclear_figs = extract_unclear_figs(source[exercise.end():exercise_end.start()], body_issue)
        line_start = source.rfind("\n", 0, tag.start()) + 1
        prev_line = source[:line_start].splitlines()[-1:] if line_start else []
        is_audit_ok = bool(prev_line and AUDIT_OK_RE.fullmatch(prev_line[0])
                           and not source[line_start:tag.start()].strip())
        exclude_reason = db_exclude_reason(source, line_start)
        soft_notes = []
        if len(units) == 4:
            soft_notes.append(f"共有 {len(units)} 個單元")
        for name in units:
            if name in catalog and catalog[name]["subject"] != subject:
                soft_notes.append(f"跨科單元 {name} ({catalog[name]['unit_code']})")

        hard_flag_notes = []
        if re.search(r"(?m)^[ \t]*%[ \t]*TODO-TEXT:", LSTLISTING.sub("", body_raw)):
            hard_flag_notes.append("文字尚未完成轉錄")
        if unclear_figs:
            hard_flag_notes.append(f"含 {len(unclear_figs)} 處無法清楚辨識圖表")

        audit_notes = ([] if is_audit_ok else soft_notes) + hard_flag_notes
        for note in audit_notes:
            report(tag.start(), "review", f"{question_id}　{note}")

        if audit_notes:
            audit_status = "flagged"
        elif is_audited_file:
            audit_status = "verified"
        else:
            audit_status = "unverified"

        subject_label = f"{subject}（{exam_group}）" if exam_group else subject
        questions.append({
            "question_id": question_id,
            "exam_id": path.stem,
            "seq_in_exam": seq,
            "question_type": question_type,
            "section_num": section_num,
            "section_instructions": section_instructions,
            "question_num": question_num,
            "original_qnum": original_qnum,
            "problem_label": f"{school}-{year}-{subject_label}-{original_qnum}",
            "latex_body": body_raw,
            "plain_text": plain_text(body_raw),
            "has_tikz": int(bool(re.search(r"\\begin\s*\{tikzpicture\}", active_body))),
            "has_unclear_fig": int(bool(unclear_figs)),
            "unclear_fig_json": json.dumps(unclear_figs, ensure_ascii=False),
            "has_table": int(bool(re.search(r"\\begin\s*\{tabular(?:\*|x)?\}", active_body))),
            "has_code": int(bool(listings)),
            "unit_label_raw": raw_units,
            "source_line": source.count("\n", 0, tag.start()) + 1,
            "audit_status": audit_status,
            "audit_note": "、".join(audit_notes),
            "db_exclude": exclude_reason,
        })

    if not questions:
        report(0, "error", "未找到完整的試題區塊")
    exclude_marks = len(re.findall(r"(?m)^[ \t]*%[ \t]*\[DB-Exclude\]", LSTLISTING.sub("", source)))
    if exclude_marks != sum(bool(q["db_exclude"]) for q in questions):
        report(0, "error", "% [DB-Exclude] 須附原因，且每題一行，寫在該題 examtag 正上方的連續註解內")

    header = active[: markers[0].start()] if markers else ""
    header = re.sub(r"(?m)^[ \t]*\\(?:section\*|addcontentsline)[^\n]*$", "", header)
    pdf_path = Path("pdf", school, path.with_suffix(".pdf").name)
    if not (ROOT / pdf_path).is_file():
        report(0, "review", f"找不到同名原始 PDF：{pdf_path.as_posix()}")

    return {
        "exam_id": path.stem,
        "school_code": school_code,
        "school": school,
        "year": int(year),
        "subject": subject,
        "exam_group": exam_group,
        "pdf_path": pdf_path.as_posix(),
        "tex_path": relative,
        "reference_notes": "\n".join(line.rstrip() for line in header.splitlines()).strip(),
        "question_count": len(questions),
    }, questions


def make_unclear_figures_report(exams, questions):
    """Generate dedicated reports/unclear_figures.md listing every \\unclearfig entry."""
    exam_map = {e["exam_id"]: e for e in exams}
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    entries = []
    for q in questions:
        figs = json.loads(q["unclear_fig_json"])
        if not figs:
            continue
        e = exam_map[q["exam_id"]]
        for fig in figs:
            entries.append((e, q, fig))

    lines = [
        "# 無法清楚辨識圖表彙整清單（`\\unclearfig`）",
        "",
        f"> 自動同步時間：{now}｜共收錄 **{len(entries)}** 處待人工核對／截圖替換之圖表。",
        "> 本檔由 `scripts/build_exam_db.py` 自動掃描 `tex/<學校>/*.tex` 中所有 `\\unclearfig{...}{...}` 標註彙整生成；修正原 `.tex` 並重跑建庫後會自動更新。",
        "",
    ]

    if not entries:
        lines.append("目前所有已轉錄之 `.tex` 檔案中皆無標註為無法清楚辨識之圖表（0 筆）。")
        return "\n".join(lines) + "\n"

    lines.extend([
        "| 狀態 | 題目 ID | 年度 | 學校 | 考科 | 原題號 | PDF 與頁碼標註 | LaTeX 來源 | 無法辨識原因與圖表描述 |",
        "| :---: | :--- | :---: | :--- | :---: | :--- | :--- | :--- | :--- |",
    ])
    for e, q, fig in entries:
        loc = fig["location"].replace("|", "\\|")
        desc = fig["description"].replace("|", "\\|").replace("\n", " ")
        tex_ref = f"`{e['tex_path']}:{q['source_line']}`"
        subj_disp = f"{e['subject']}（{e['exam_group']}）" if e.get("exam_group") else e["subject"]
        lines.append(
            f"| [ ] | `{q['question_id']}` | {e['year']} | {e['school']} | {subj_disp} "
            f"| {q['original_qnum']} | `{loc}` | {tex_ref} | {desc} |"
        )
    lines.append("")
    return "\n".join(lines)


def make_stats_report(db, dataset, repairs, excluded=()):
    exams = dataset["exams"]
    questions = dataset["questions"]
    pdfs = sorted(p for p in (ROOT / "pdf").glob("*/*.pdf") if FILENAME.fullmatch(p.stem))
    done_paths = {ROOT / e["pdf_path"] for e in exams}
    matched = [p for p in pdfs if p in done_paths]

    verified_qs = sum(q["audit_status"] == "verified" for q in questions)
    flagged_qs = sum(q["audit_status"] == "flagged" for q in questions)
    audited_exams = sum(
        audited_header((ROOT / e["tex_path"]).read_text(encoding="utf-8-sig"))
        for e in exams
        if (ROOT / e["tex_path"]).is_file()
    )

    lines = [
        "# 資管所考古題資料庫統計報告（MIS / ITC / DS）",
        "",
        f"共 **{len(exams)}** 份已轉錄試卷、**{len(questions)}** 道試題區塊（題組以單一區塊計）。",
        f"標準路徑與檔名的 PDF 已轉錄 **{len(matched)} / {len(pdfs)}** 份，整體進度 **{len(matched) / max(1, len(pdfs)):.1%}**。",
        f"轉錄稽核進度（`% Audited:`）：**{audited_exams} / {len(exams)}** 份試卷已稽核；題目狀態 `verified={verified_qs}`、`unverified={len(questions) - verified_qs - flagged_qs}`、`flagged={flagged_qs}`。",
    ]

    def table(title, columns, rows):
        lines.extend([
            "",
            f"## {title}",
            "",
            "| " + " | ".join(columns) + " |",
            "| " + " | ".join("---" for _ in columns) + " |",
        ])
        lines.extend("| " + " | ".join(str(v) for v in row) + " |" for row in rows)

    for title, label, key in (
        ("各校轉錄進度", "學校", lambda p: p.parent.name),
        ("各年度轉錄進度", "年度", lambda p: p.stem.split("_")[1]),
        ("各考科轉錄進度", "考科", lambda p: p.stem.split("_")[2]),
    ):
        total, done = Counter(map(key, pdfs)), Counter(map(key, matched))
        table(
            title,
            (label, "原始 PDF", "已轉錄", "待轉錄", "進度"),
            (
                (name, total[name], done[name], total[name] - done[name], f"{done[name] / total[name]:.1%}")
                for name in sorted(total)
            ),
        )

    table(
        "各題型題數分布",
        ("題型", "題數"),
        ((t, sum(q["question_type"] == t for q in questions)) for t in TYPES),
    )

    unit_rows = db.execute("""
        SELECT u.subject, u.unit_code, u.unit_name, COUNT(qu.question_id)
        FROM units u
        LEFT JOIN question_units qu USING (unit_name)
        GROUP BY u.unit_name
        ORDER BY u.sort_order
    """).fetchall()
    table(
        "64 個標準單元題數分布（MIS / ITC / DS）",
        ("考科", "單元編碼", "標準單元小標", "題數", "收錄狀態"),
        ((*row, "未收錄" if row[-1] == 0 else "1–3 題" if row[-1] <= 3 else "") for row in unit_rows),
    )
    lines.extend(["", "註：一題可對應多個單元，單元題數合計會包含多單元重複計數。"])

    cross_rows = db.execute("""
        SELECT q.question_id, e.subject, qu.unit_subject, qu.unit_code, qu.unit_name, e.tex_path || ':' || q.source_line
        FROM questions q
        JOIN exams e USING (exam_id)
        JOIN question_units qu USING (question_id)
        WHERE qu.unit_subject != e.subject
        ORDER BY q.question_id, qu.unit_rank
    """).fetchall()
    notes = {q["question_id"]: q["audit_note"] for q in questions}
    for pending, label in ((True, "待複核"), (False, "已確認例外")):
        selected = [r for r in cross_rows if ("跨科單元" in notes[r[0]]) == pending]
        table(
            f"跨科單元標註{label}（{len(selected)} 筆）",
            ("題目 ID", "試卷考科", "單元所屬考科", "單元編碼", "單元名稱", "LaTeX 來源"),
            selected,
        )
    for reason in ("共有 4 個單元", "文字尚未完成轉錄"):
        selected = [q for q in questions if reason in q["audit_note"]]
        table(f"{reason}（{len(selected)} 題待複核）", ("題目 ID", "原題號", "LaTeX 來源"),
              ((q["question_id"], q["original_qnum"], f"{q['tex_path']}:{q['source_line']}") for q in selected))

    if excluded:
        tex_paths = {e["exam_id"]: e["tex_path"] for e in exams}
        table(f"保留於 tex、未收錄資料庫的題目（{len(excluded)} 題）", ("題目 ID", "原題號", "原因", "LaTeX 來源"),
              ((q["question_id"], q["original_qnum"], q["db_exclude"], f"{tex_paths[q['exam_id']]}:{q['source_line']}")
               for q in excluded))

    unclear_qs = [q for q in questions if q["has_unclear_fig"]]
    tikz_qs = [q for q in questions if q["has_tikz"]]
    lines.extend([
        "",
        "## 圖表處理摘要",
        "",
        f"- **TikZ 重繪題數**：{len(tikz_qs)} 題",
        f"- **無法清楚辨識圖表（`\\unclearfig`）題數**：{len(unclear_qs)} 題（完整清單見 `reports/unclear_figures.md`）",
    ])
    if tikz_qs:
        table(
            f"TikZ 繪製題目清單（{len(tikz_qs)} 題）",
            ("題目 ID", "LaTeX 來源", "原題號", "單元"),
            (
                (q["question_id"], f"{q['tex_path']}:{q['source_line']}", q["original_qnum"], q["unit_label_raw"])
                for q in tikz_qs
            ),
        )

    if repairs and repairs.is_file():
        lines.extend(["", "## 本次驗證修正紀錄", "", repairs.read_text(encoding="utf-8").strip()])

    return "\n".join(lines) + "\n"


@contextmanager
def db_write_lock(db_dir: Path):
    """Serialize concurrent writers (build_exam_db.py and build_solution_db.py) via flock."""
    db_dir.mkdir(parents=True, exist_ok=True)
    lock_path = db_dir / ".db.lock"
    with open(lock_path, "a+", encoding="utf-8") as lock_file:
        if fcntl is not None:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            if fcntl is not None:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def preserve_existing_solutions(existing_db_path, valid_qids, *, timeout=5.0):
    """Carry over previously imported Stage 3 solutions when rebuilding db/exams.sqlite.

    Raises RuntimeError if the existing database cannot be read (e.g. locked or corrupted),
    so callers abort instead of silently wiping imported solutions.
    """
    if not existing_db_path.is_file():
        return []
    try:
        with closing(sqlite3.connect(existing_db_path, timeout=timeout)) as old_db:
            exists = old_db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='solutions'"
            ).fetchone()
            if not exists:
                return []
            old_db.row_factory = sqlite3.Row
            rows = [dict(r) for r in old_db.execute("SELECT * FROM solutions")]
            return [r for r in rows if r["question_id"] in valid_qids]
    except sqlite3.Error as exc:
        raise RuntimeError(
            f"無法讀取既有資料庫 {existing_db_path} 以保留詳解（可能被其他程序鎖定或檔案損壞）：{exc}；"
            "已中止重建以免遺失既有詳解。"
        ) from exc


def build(exams, questions, catalog, repairs):
    # Excluded blocks stay in tex/ and are still validated, but never reach the database.
    all_questions = questions
    excluded = [q for q in all_questions if q["db_exclude"]]
    questions = [{k: v for k, v in q.items() if k != "db_exclude"}
                 for q in all_questions if not q["db_exclude"]]
    counts = Counter(q["exam_id"] for q in questions)
    exams = [{**e, "question_count": counts[e["exam_id"]]} for e in exams]

    db_dir = ROOT / "db"
    reports_dir = ROOT / "reports"
    db_dir.mkdir(exist_ok=True)
    reports_dir.mkdir(exist_ok=True)

    updated = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    lookup = {e["exam_id"]: e for e in exams}
    for e in exams:
        e["updated_at"] = updated

    schema_text = SCHEMA.read_text(encoding="utf-8")
    ddl = re.search(r"^\x60{3}sql\n(.*?)^\x60{3}", schema_text, re.M | re.S)[1]

    unit_links = [
        (q["question_id"], name, catalog[name]["unit_code"], catalog[name]["subject"], rank)
        for q in questions
        for rank, name in enumerate(q["unit_label_raw"].split(", "), 1)
    ]

    exported_qs = []
    for q in questions:
        e = lookup[q["exam_id"]]
        units = q["unit_label_raw"].split(", ")
        exported_qs.append({
            "question_id": q["question_id"],
            "exam_id": q["exam_id"],
            "school_code": e["school_code"],
            "school": e["school"],
            "year": e["year"],
            "subject": e["subject"],
            "exam_group": e.get("exam_group", ""),
            "seq_in_exam": q["seq_in_exam"],
            "question_type": q["question_type"],
            "section_num": q["section_num"],
            "section_instructions": q["section_instructions"],
            "question_num": q["question_num"],
            "original_qnum": q["original_qnum"],
            "problem_label": q["problem_label"],
            "units": units,
            "unit_codes": [catalog[name]["unit_code"] for name in units],
            "has_tikz": bool(q["has_tikz"]),
            "has_unclear_fig": bool(q["has_unclear_fig"]),
            "unclear_figures": json.loads(q["unclear_fig_json"]),
            "has_table": bool(q["has_table"]),
            "has_code": bool(q["has_code"]),
            "pdf_path": e["pdf_path"],
            "tex_path": e["tex_path"],
            "source_line": q["source_line"],
            "unit_label_raw": q["unit_label_raw"],
            "audit_status": q["audit_status"],
            "audit_note": q["audit_note"],
            "latex_body": q["latex_body"],
        })

    dataset = {
        "schema_version": "1.0",
        "generated_at": updated,
        "total_exams": len(exams),
        "total_questions": len(questions),
        "exams": exams,
        "questions": exported_qs,
    }

    with db_write_lock(db_dir):
        preserved_solutions = preserve_existing_solutions(
            db_dir / "exams.sqlite", {q["question_id"] for q in questions}
        )

        with tempfile.TemporaryDirectory(prefix=".exam-build-", dir=db_dir) as temporary:
            stage = Path(temporary)
            sqlite_path = stage / "exams.sqlite.tmp"
            with closing(sqlite3.connect(sqlite_path)) as db:
                db.execute("PRAGMA foreign_keys = ON")
                with db:
                    db.executescript("BEGIN;\n" + ddl)
                    # Allow builds against the earlier 1.0 DDL as well.
                    if "exam_group" not in {r[1] for r in db.execute("PRAGMA table_info(exams)")}:
                        db.execute("ALTER TABLE exams ADD COLUMN exam_group TEXT NOT NULL DEFAULT ''")
                    if "section_instructions" not in {r[1] for r in db.execute("PRAGMA table_info(questions)")}:
                        db.execute("ALTER TABLE questions ADD COLUMN section_instructions TEXT NOT NULL DEFAULT ''")
                    for table_name, rows in (
                        ("exams", exams),
                        ("questions", questions),
                        ("units", list(catalog.values())),
                    ):
                        if not rows:
                            continue
                        cols = ", ".join(rows[0].keys())
                        placeholders = ", ".join(":" + c for c in rows[0].keys())
                        db.executemany(
                            f"INSERT INTO {table_name} ({cols}) VALUES ({placeholders})", rows
                        )
                    if unit_links:
                        db.executemany(
                            "INSERT INTO question_units (question_id, unit_name, unit_code, unit_subject, unit_rank) "
                            "VALUES (?, ?, ?, ?, ?)",
                            unit_links,
                        )
                    if preserved_solutions:
                        cols = ", ".join(preserved_solutions[0].keys())
                        placeholders = ", ".join(":" + c for c in preserved_solutions[0].keys())
                        db.executemany(
                            f"INSERT INTO solutions ({cols}) VALUES ({placeholders})",
                            preserved_solutions,
                        )
                    db.execute(
                        "INSERT INTO questions_fts (question_id, plain_text, unit_label_raw) "
                        "SELECT question_id, plain_text, unit_label_raw FROM questions"
                    )
                    db.execute("INSERT INTO questions_fts (questions_fts) VALUES ('integrity-check')")
                    if db.execute("PRAGMA foreign_key_check").fetchone():
                        raise RuntimeError("SQLite 外鍵驗證失敗")

                stats_md = make_stats_report(db, dataset, repairs, excluded)

            unclear_md = make_unclear_figures_report(exams, all_questions)
            (stage / "questions.json").write_text(
                json.dumps(dataset, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            (stage / "stats_report.md").write_text(stats_md, encoding="utf-8")

            sqlite_path.replace(db_dir / "exams.sqlite")
            (stage / "questions.json").replace(db_dir / "questions.json")
            (stage / "stats_report.md").replace(db_dir / "stats_report.md")
            (reports_dir / "unclear_figures.md").write_text(unclear_md, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="驗證通過後建立／更新 db/ 與 reports/unclear_figures.md")
    parser.add_argument("--sync-unclear-report", action="store_true", help="僅同步更新 reports/unclear_figures.md（不重建 SQLite）")
    parser.add_argument("--list-unaudited", action="store_true", help="列出尚未加上 `%% Audited:` 有效稽核戳記的 tex/ 檔案清單")
    parser.add_argument("--repair-log", type=Path, help="將修正紀錄 Markdown 附加於 stats_report.md")
    args = parser.parse_args()

    catalog = curriculum_catalog()
    paths = sorted((ROOT / "tex").glob("*/*.tex"))
    if args.list_unaudited:
        unaudited = []
        audited = []
        for p in paths:
            head = p.read_text(encoding="utf-8-sig")
            rel = p.relative_to(ROOT).as_posix()
            if audited_header(head):
                audited.append(rel)
            else:
                unaudited.append(rel)
        print(f"已稽核：{len(audited)} / {len(paths)} 份；待稽核：{len(unaudited)} 份")
        for rel in unaudited:
            print(f"  - {rel}")
        return 0
    if not paths:
        if args.sync_unclear_report:
            (ROOT / "reports").mkdir(exist_ok=True)
            (ROOT / "reports/unclear_figures.md").write_text(
                make_unclear_figures_report([], []), encoding="utf-8"
            )
            print("目前 tex/ 尚無試卷，已初始化 reports/unclear_figures.md。")
            return 0
        parser.exit(1, "未找到 tex/<學校>/*.tex（請先完成 Stage 1 PDF 轉錄）。\n")

    exams, questions, issues = [], [], []
    for path in paths:
        exam, blocks = read_exam(path, catalog, issues)
        if exam:
            exams.append(exam)
            questions.extend(blocks)

    for rel, line, kind, msg in sorted(issues):
        print(f"{rel}:{line}: {kind}: {msg}")

    counts = Counter(issue[2] for issue in issues)
    print(
        f"驗證 {len(paths)} 份 LaTeX、{len(questions)} 個試題區塊，"
        f"{counts['error']} 筆錯誤，{counts['review']} 筆待複核。"
    )
    excluded = [q["question_id"] for q in questions if q["db_exclude"]]
    if excluded:
        print(f"其中 {len(excluded)} 題標記 % [DB-Exclude]，不收錄資料庫：{'、'.join(excluded)}")

    if counts["error"]:
        return 1

    if args.sync_unclear_report:
        (ROOT / "reports").mkdir(exist_ok=True)
        (ROOT / "reports/unclear_figures.md").write_text(
            make_unclear_figures_report(exams, questions), encoding="utf-8"
        )
        print("已同步更新 reports/unclear_figures.md。")

    if args.build:
        build(exams, questions, catalog, args.repair_log)
        print("已產生 db/exams.sqlite、db/questions.json、db/stats_report.md、reports/unclear_figures.md。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
