# CLAUDE.md — Claude Code 專案指引

請先閱讀並完全遵守 [AGENTS.md](./AGENTS.md) 中的所有專案規範。

## Claude Code 專屬執行建議
- **Skills 自動載入**：`.claude/skills` 已以符號連結指向 `.agents/skills`（含 `mis-exam-transcriber`、`mis-exam-db-builder`、`mis-exam-tex-auditor`、`mis-exam-solution-writer` 與 `mis-mock-exam-generator`），請勿另外複製 Skill 檔案。
- **PDF 讀取方式**：Claude Code 的 `Read` 工具原生支援 PDF 視覺讀取，請直接逐頁讀取 `pdf/<學校>/<檔名>.pdf`（禁止使用純文字抽取工具取代看圖）。
- **平行 Subagents 分工**：
  - Stage 1 批次 PDF → `.tex` 轉錄：使用 `Agent` 工具平行派發 subagents（建議 **Sonnet**，每批 4～6 個，每個負責 2～3 份 PDF）。
  - Stage 2.5 `.tex` 轉錄品質稽核（原卷 PDF 比對、TikZ 視覺驗收、單元複核）／Stage 3 DS 證明與計算詳解／Stage 4 模擬考命題：建議選用 **Opus** 進行最終推理、數學驗算與消歧義。
- **Prompt 範本**：可直接複製 `prompts/01_pdf_to_tex_prompts.md`～`prompts/05_tex_audit_prompts.md` 中的 Claude Code 段落使用。
