#!/usr/bin/env python3
"""Validate transcribed MIS/ITC/DS exams, or rebuild SQLite, JSON, stats, and unclear_figures.md."""

import argparse
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / ".agents/skills"
CURRICULUM = SKILLS / "mis-exam-transcriber/references/curriculum_units.md"
SCHEMA = SKILLS / "mis-exam-db-builder/references/db_schema.md"

FILENAME = re.compile(r"([A-Z0-9]+)_(\d{3})_(MIS|ITC|DS)")
UNIT_CODE = re.compile(r"(MIS|ITC|DS)-(?:\d{2}|APP)")
SUBJECTS = ("MIS", "ITC", "DS")
SUBJECT_ZH = {
    "MIS": "管理資訊系統",
    "ITC": "計算機概論",
    "DS": "資料結構與演算法",
}
TYPES = ("選擇題", "簡答（申論）題", "程式題", "題組")

TOKEN = re.compile(r"\\(begin|end)\s*\{([A-Za-z0-9*]+)\}|\\[A-Za-z@]+|\\[^\n]|[{}]")
TAG_FIELDS = re.compile(r"\s*" + r"\{([^{}\n]*)\}\s*" * 6)
LSTLISTING = re.compile(r"\\begin\s*\{lstlisting\}(?:\[[^\]]*\])?.*?\\end\s*\{lstlisting\}", re.S)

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
    if len(names) != len(set(names)) or meta.keys() != set(names):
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


def mask_comments_and_listings(text):
    """Mask % comments and lstlisting verbatim code bodies while preserving byte offsets."""
    masked = re.sub(
        r"\\[^\n]|%[^\n]*",
        lambda m: " " * len(m[0]) if m[0].startswith("%") else m[0],
        text,
    )

    def _blank_listing(match):
        raw = match[0]
        # Replace contents with spaces/newlines (preserving line numbers) so braces inside code are ignored
        return re.sub(r"[^\n]", " ", raw)

    return LSTLISTING.sub(_blank_listing, masked)


def extract_unclear_figs(text):
    """Extract all \\unclearfig{loc}{desc} occurrences with balanced-brace parsing."""
    results = []
    pattern = re.compile(r"\\unclearfig\s*\{")
    pos = 0
    while True:
        m = pattern.search(text, pos)
        if not m:
            break
        args = []
        idx = m.end() - 1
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
        if ok and len(args) == 2:
            results.append({"location": args[0], "description": args[1]})
            pos = idx
        else:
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


def read_exam(path, catalog, issues):
    relative = path.relative_to(ROOT).as_posix()

    def report(offset, kind, message):
        issues.append((relative, source.count("\n", 0, offset) + 1, kind, message))

    try:
        source = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        issues.append((relative, 1, "error", str(error)))
        return None, []

    stem = FILENAME.fullmatch(path.stem)
    if not stem:
        report(0, "error", "檔名須符合 <學校代碼>_<年度>_<MIS|ITC|DS>.tex（例如 NCKU_114_MIS.tex）")
        return None, []

    school_code, year, subject = stem.groups()
    school = path.parent.name
    expected = (year, school, subject)

    active = mask_comments_and_listings(source)
    markers = scan_structure(active, report)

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
            report(tag.start(), "error", "examtag 必須有且僅有 6 個參數：{年度}{學校}{考科}{題型}{原始題號}{單元}")
            continue
        if active[tag_end.end() : exercise.start()].strip():
            report(tag.start(), "error", "examtag 與 exercise 之間含有其他內容")
        if fields.groups()[:3] != expected:
            report(tag.start(), "error", f"前三欄為 {fields.groups()[:3]!r}，與路徑/檔名 {expected!r} 不符")

        question_type, original_qnum, raw_units = fields.groups()[3:]
        if question_type not in TYPES:
            report(tag.start(), "error", f"非標準題型 {question_type!r}，允許：{TYPES}")
        if not original_qnum or original_qnum != original_qnum.strip():
            report(tag.start(), "error", f"原始題號格式有誤 {original_qnum!r}")

        units = raw_units.split(", ")
        unknown = [name for name in units if name not in catalog]
        if unknown:
            report(tag.start(), "error", f"空白或非白名單單元 {unknown!r}，請用半形逗號加單一空格分隔")
        if len(set(units)) != len(units):
            report(tag.start(), "error", f"單元重複 {raw_units!r}")
        if not unknown:
            sorted_units = sorted(units, key=lambda name: catalog[name]["sort_order"])
            if units != sorted_units:
                report(tag.start(), "error", f"單元排序須依考科與章節順序調整：{raw_units} → {', '.join(sorted_units)}")

        body_raw = source[exercise.end() : exercise_end.start()].strip()
        active_body = active[exercise.end() : exercise_end.start()].strip()
        scan_structure(
            active[exercise.end() : exercise_end.start()],
            lambda offset, kind, msg: report(exercise.end() + offset, kind, msg),
        )
        if not body_raw:
            report(exercise.start(), "error", "exercise 題幹為空")

        seq = len(questions) + 1
        question_id = f"{path.stem}__{seq:02d}"
        unclear_figs = extract_unclear_figs(body_raw)

        audit_notes = []
        if len(units) > 3 and question_type != "題組":
            audit_notes.append(f"共有 {len(units)} 個單元")
        for name in units:
            if name in catalog and catalog[name]["subject"] != subject:
                audit_notes.append(f"跨科單元 {name} ({catalog[name]['unit_code']})")
        if unclear_figs:
            audit_notes.append(f"含 {len(unclear_figs)} 處無法清楚辨識圖表")
        for note in audit_notes:
            report(tag.start(), "review", f"{question_id}　{note}")

        questions.append({
            "question_id": question_id,
            "exam_id": path.stem,
            "seq_in_exam": seq,
            "question_type": question_type,
            "original_qnum": original_qnum,
            "latex_body": body_raw,
            "plain_text": plain_text(body_raw),
            "has_tikz": int(bool(re.search(r"\\begin\s*\{tikzpicture\}", active_body))),
            "has_unclear_fig": int(bool(unclear_figs)),
            "unclear_fig_json": json.dumps(unclear_figs, ensure_ascii=False),
            "has_table": int(bool(re.search(r"\\begin\s*\{tabular(?:\*|x)?\}", active_body))),
            "has_code": int(bool(LSTLISTING.search(body_raw))),
            "unit_label_raw": raw_units,
            "source_line": source.count("\n", 0, tag.start()) + 1,
            "audit_status": "flagged" if audit_notes else "unverified",
            "audit_note": "、".join(audit_notes),
        })

    if not questions:
        report(0, "error", "未找到完整的試題區塊")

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
        lines.append(
            f"| [ ] | `{q['question_id']}` | {e['year']} | {e['school']} | {e['subject']} "
            f"| {q['original_qnum']} | `{loc}` | {tex_ref} | {desc} |"
        )
    lines.append("")
    return "\n".join(lines)


def make_stats_report(db, dataset, repairs):
    exams = dataset["exams"]
    questions = dataset["questions"]
    pdfs = sorted(p for p in (ROOT / "pdf").glob("*/*.pdf") if FILENAME.fullmatch(p.stem))
    done_ids = {e["exam_id"] for e in exams}
    matched = [p for p in pdfs if p.stem in done_ids]

    lines = [
        "# 資管所考古題資料庫統計報告（MIS / ITC / DS）",
        "",
        f"共 **{len(exams)}** 份已轉錄試卷、**{len(questions)}** 道試題區塊（題組以單一區塊計）。",
        f"原始 PDF 已轉錄 **{len(matched)} / {len(pdfs)}** 份，整體進度 **{len(matched) / max(1, len(pdfs)):.1%}**。",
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
    if cross_rows:
        table(
            f"跨科單元標註待複核（{len(cross_rows)} 筆）",
            ("題目 ID", "試卷考科", "單元所屬考科", "單元編碼", "單元名稱", "LaTeX 來源"),
            cross_rows,
        )
    else:
        lines.extend(["", "## 跨科單元標註待複核", "", "0 筆。"])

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
            f"TikZ 繪製題目抽檢清單（{len(tikz_qs)} 題）",
            ("題目 ID", "LaTeX 來源", "原題號", "單元"),
            (
                (q["question_id"], f"{q['tex_path']}:{q['source_line']}", q["original_qnum"], q["unit_label_raw"])
                for q in tikz_qs
            ),
        )

    if repairs and repairs.is_file():
        lines.extend(["", "## 本次驗證修正紀錄", "", repairs.read_text(encoding="utf-8").strip()])

    return "\n".join(lines) + "\n"


def preserve_existing_solutions(existing_db_path, valid_qids):
    """Carry over previously imported Stage 3 solutions when rebuilding db/exams.sqlite."""
    if not existing_db_path.is_file():
        return []
    try:
        with closing(sqlite3.connect(existing_db_path)) as old_db:
            exists = old_db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='solutions'"
            ).fetchone()
            if not exists:
                return []
            old_db.row_factory = sqlite3.Row
            rows = [dict(r) for r in old_db.execute("SELECT * FROM solutions")]
            return [r for r in rows if r["question_id"] in valid_qids]
    except sqlite3.Error:
        return []


def build(exams, questions, catalog, repairs):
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
            "seq_in_exam": q["seq_in_exam"],
            "question_type": q["question_type"],
            "original_qnum": q["original_qnum"],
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

            stats_md = make_stats_report(db, dataset, repairs)

        unclear_md = make_unclear_figures_report(exams, questions)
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
    parser.add_argument("--repair-log", type=Path, help="將修正紀錄 Markdown 附加於 stats_report.md")
    args = parser.parse_args()

    catalog = curriculum_catalog()
    paths = sorted((ROOT / "tex").glob("*/*.tex"))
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

    if args.sync_unclear_report:
        (ROOT / "reports").mkdir(exist_ok=True)
        (ROOT / "reports/unclear_figures.md").write_text(
            make_unclear_figures_report(exams, questions), encoding="utf-8"
        )
        print("已同步更新 reports/unclear_figures.md。")

    if counts["error"]:
        return 1

    if args.build:
        build(exams, questions, catalog, args.repair_log)
        print("已產生 db/exams.sqlite、db/questions.json、db/stats_report.md、reports/unclear_figures.md。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
