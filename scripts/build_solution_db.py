#!/usr/bin/env python3
"""Validate per-exam worked solutions under solutions/<學校>/*_sol.json and import into db/exams.sqlite."""

import argparse
from collections import Counter
from contextlib import closing, contextmanager
from datetime import datetime, timezone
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
DEFAULT_DB = ROOT / "db/exams.sqlite"
SOLUTIONS_DIR = ROOT / "solutions"


@contextmanager
def db_write_lock(db_dir: Path):
    """Share the same cross-process lock file as build_exam_db.py."""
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

TOKEN = re.compile(r"\\(begin|end)\s*\{([A-Za-z0-9*]+)\}|\\[A-Za-z@]+|\\[^\n]|[{}]")
LSTLISTING = re.compile(r"\\begin\s*\{lstlisting\}(?:\[[^\]]*\])?.*?\\end\s*\{lstlisting\}", re.S)
VALID_STATUSES = {"draft", "verified", "flagged"}


def mask_comments_and_listings(text: str) -> str:
    masked = re.sub(
        r"\\[^\n]|%[^\n]*",
        lambda m: " " * len(m[0]) if m[0].startswith("%") else m[0],
        text,
    )
    return LSTLISTING.sub(lambda m: re.sub(r"[^\n]", " ", m[0]), masked)


def check_latex_balance(latex: str) -> list[str]:
    errors = []
    active = mask_comments_and_listings(latex)
    if re.search(r"\\(?:documentclass|usepackage)\b|\\begin\s*\{document\}", active):
        errors.append("solution_latex 不可包含 \\documentclass / \\begin{document}")
    braces, envs = [], []
    for tok in TOKEN.finditer(active):
        if tok[0] == "{":
            braces.append(tok.start())
        elif tok[0] == "}":
            if braces:
                braces.pop()
            else:
                errors.append("多餘的右大括號")
        elif tok[1]:
            action, env = tok.groups()
            if action == "begin":
                envs.append(env)
            elif envs and envs[-1] == env:
                envs.pop()
            else:
                errors.append(f"環境 {env} 未成對閉合")
    if braces:
        errors.append(f"共有 {len(braces)} 個左大括號未閉合")
    if envs:
        errors.append(f"未閉合環境：{', '.join(envs)}")
    return errors


def load_and_validate(db_path: Path):
    if not db_path.is_file():
        raise SystemExit(f"錯誤：找不到資料庫 {db_path}，請先執行 `python3 scripts/build_exam_db.py --build`。")

    with closing(sqlite3.connect(db_path)) as con:
        con.row_factory = sqlite3.Row
        exams_by_id = {r["exam_id"]: dict(r) for r in con.execute("SELECT * FROM exams")}
        qs_by_id = {r["question_id"]: dict(r) for r in con.execute("SELECT * FROM questions")}
        qs_by_exam: dict[str, set[str]] = {}
        for qid, q in qs_by_id.items():
            qs_by_exam.setdefault(q["exam_id"], set()).add(qid)

    sol_files = sorted(SOLUTIONS_DIR.glob("*/*_sol.json"))
    if not sol_files:
        raise SystemExit("未找到 solutions/<學校>/*_sol.json（請先使用 Stage 3 mis-exam-solution-writer 撰寫詳解）。")

    errors: list[str] = []
    warnings: list[str] = []
    rows_to_upsert: list[dict] = []
    updated = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")

    for path in sol_files:
        rel = path.relative_to(ROOT).as_posix()
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{rel}: JSON 讀取錯誤：{exc}")
            continue

        exam_id = data.get("exam_id", "")
        if exam_id not in exams_by_id:
            errors.append(f"{rel}: exam_id {exam_id!r} 不存在於 db/exams.sqlite")
            continue

        sol_list = data.get("solutions")
        if not isinstance(sol_list, list) or not sol_list:
            errors.append(f"{rel}: solutions 必須為非空陣列")
            continue

        seen_qids = set()
        for idx, item in enumerate(sol_list, 1):
            qid = item.get("question_id", "")
            if qid in seen_qids:
                errors.append(f"{rel} #{idx}: question_id {qid!r} 重複")
                continue
            seen_qids.add(qid)

            qrow = qs_by_id.get(qid)
            if not qrow:
                errors.append(f"{rel} #{idx}: question_id {qid!r} 不存在於 questions 表")
                continue
            if qrow["exam_id"] != exam_id:
                errors.append(f"{rel} #{idx}: question_id {qid!r} 不屬於 exam_id {exam_id!r}")
            if item.get("question_type") and item["question_type"] != qrow["question_type"]:
                errors.append(
                    f"{rel} {qid}: question_type {item['question_type']!r} 與題庫 {qrow['question_type']!r} 不符"
                )
            if item.get("original_qnum") is not None and str(item["original_qnum"]) != str(qrow["original_qnum"]):
                errors.append(
                    f"{rel} {qid}: original_qnum {item['original_qnum']!r} 與題庫 {qrow['original_qnum']!r} 不符"
                )

            sol_latex = (item.get("solution_latex") or "").strip()
            if not sol_latex:
                errors.append(f"{rel} {qid}: solution_latex 不可為空")
            else:
                for lerr in check_latex_balance(sol_latex):
                    errors.append(f"{rel} {qid}: LaTeX 檢查失敗 — {lerr}")

            status = item.get("verification_status", "draft")
            if status not in VALID_STATUSES:
                errors.append(f"{rel} {qid}: verification_status 須為 {VALID_STATUSES}，收到 {status!r}")

            concepts = item.get("key_concepts", [])
            if not isinstance(concepts, list):
                errors.append(f"{rel} {qid}: key_concepts 必須為字串陣列")
                concepts = []

            rows_to_upsert.append({
                "question_id": qid,
                "exam_id": exam_id,
                "final_answer_latex": (item.get("final_answer_latex") or "").strip(),
                "key_concepts_json": json.dumps(concepts, ensure_ascii=False),
                "solution_latex": sol_latex,
                "common_pitfalls": (item.get("common_pitfalls") or "").strip(),
                "verification_status": status,
                "notes": (item.get("notes") or "").strip(),
                "updated_at": updated,
            })

        missing_qids = sorted(qs_by_exam.get(exam_id, set()) - seen_qids)
        if missing_qids:
            warnings.append(f"{rel}: 尚缺 {len(missing_qids)} 題詳解：{', '.join(missing_qids[:8])}")

    return sol_files, rows_to_upsert, errors, warnings, updated


def import_solutions(db_path: Path, rows: list[dict], updated: str) -> None:
    db_dir = db_path.parent
    with db_write_lock(db_dir):
        with closing(sqlite3.connect(db_path, timeout=5.0)) as con:
            con.execute("PRAGMA foreign_keys = ON")
            with con:
                con.executemany(
                    """
                    INSERT INTO solutions (
                        question_id, exam_id, final_answer_latex, key_concepts_json,
                        solution_latex, common_pitfalls, verification_status, notes, updated_at
                    ) VALUES (
                        :question_id, :exam_id, :final_answer_latex, :key_concepts_json,
                        :solution_latex, :common_pitfalls, :verification_status, :notes, :updated_at
                    )
                    ON CONFLICT(question_id) DO UPDATE SET
                        exam_id = excluded.exam_id,
                        final_answer_latex = excluded.final_answer_latex,
                        key_concepts_json = excluded.key_concepts_json,
                        solution_latex = excluded.solution_latex,
                        common_pitfalls = excluded.common_pitfalls,
                        verification_status = excluded.verification_status,
                        notes = excluded.notes,
                        updated_at = excluded.updated_at
                    """,
                    rows,
                )
                if con.execute("PRAGMA foreign_key_check").fetchone():
                    raise RuntimeError("SQLite 外鍵驗證失敗")

            con.row_factory = sqlite3.Row
            exported = []
            for r in con.execute(
                """
                SELECT s.*, e.school, e.year, e.subject, q.question_type, q.section_num, q.question_num, q.original_qnum, q.problem_label, q.unit_label_raw
                FROM solutions s
                JOIN questions q ON s.question_id = q.question_id
                JOIN exams e ON s.exam_id = e.exam_id
                ORDER BY e.subject, e.year DESC, e.school, q.seq_in_exam
                """
            ):
                item = dict(r)
                item["key_concepts"] = json.loads(item.pop("key_concepts_json"))
                exported.append(item)

            coverage = con.execute(
                """
                SELECT e.exam_id, e.subject, COUNT(q.question_id) AS total, COUNT(s.question_id) AS solved
                FROM exams e
                JOIN questions q ON e.exam_id = q.exam_id
                LEFT JOIN solutions s ON q.question_id = s.question_id
                GROUP BY e.exam_id
                HAVING solved > 0
                ORDER BY e.subject, e.year DESC, e.school
                """
            ).fetchall()

        out_json = db_dir / "solutions.json"
        with tempfile.TemporaryDirectory(prefix=".sol-build-", dir=db_dir) as tmp:
            stage_json = Path(tmp) / "solutions.json"
            stage_json.write_text(
                json.dumps(
                    {
                        "schema_version": "1.0",
                        "generated_at": updated,
                        "total_solutions": len(exported),
                        "solutions": exported,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            stage_json.replace(out_json)
    print(f"已匯入 {len(rows)} 筆詳解至 {db_path}，並輸出 {out_json}。")
    print("\n【已建立詳解之試卷覆蓋率】")
    for eid, subj, total, solved in coverage:
        print(f"  [{subj}] {eid}: {solved}/{total} 題")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="SQLite 資料庫路徑（預設：db/exams.sqlite）")
    parser.add_argument("--build", action="store_true", help="驗證通過後寫入 db/exams.sqlite 並匯出 db/solutions.json")
    args = parser.parse_args()

    sol_files, rows, errors, warnings, updated = load_and_validate(args.db)

    for w in warnings:
        print(f"WARNING: {w}")
    for e in errors:
        print(f"ERROR: {e}")

    status_counts = Counter(r["verification_status"] for r in rows)
    print(
        f"驗證 {len(sol_files)} 份詳解 JSON、共 {len(rows)} 題"
        f"（verified={status_counts['verified']}, draft={status_counts['draft']}, flagged={status_counts['flagged']}），"
        f"{len(errors)} 筆錯誤，{len(warnings)} 筆提醒。"
    )
    if errors:
        return 1
    if args.build:
        import_solutions(args.db, rows, updated)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
