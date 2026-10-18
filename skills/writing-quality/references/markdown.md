# Markdown とテキストの文章

PR・issue・設計文書など、Markdown（`.md` / `.markdown`）とテキスト（`.txt`）で書く文章の、テンプレートの探し方と機械の検査。

## テンプレートと規約を探す

見つけたものを使い、見出しを勝手に足さない。

| 場面 | 探す場所 |
|---|---|
| PR | `pull_request_template.md` と `PULL_REQUEST_TEMPLATE/` を**リポジトリ直下・`docs/`・`.github/` の 3 箇所すべて**で。GitHub はこの 3 つを認識し、ファイル名の大文字小文字を区別しない |
| issue | `.github/ISSUE_TEMPLATE/`、`.gitlab/issue_templates/` |
| コミット | `AGENTS.md` / `CLAUDE.md` / `rules/` の規約 |
| 全般 | プロジェクトの `CONTRIBUTING.md` |

```bash
find . docs .github -maxdepth 1 -iname "pull_request_template.md" -o -maxdepth 1 -iname "PULL_REQUEST_TEMPLATE" 2>/dev/null
ls .github/ISSUE_TEMPLATE/ 2>/dev/null
```

**`.github/` だけを見て「テンプレートは無い」と判断しない。**直下や `docs/` に置くリポジトリがある。

## 機械の検査

外形上の契約だけを見る。**文章の意味は見ない**（それは SKILL.md の基準で判定する）。
対応する形式は Markdown とテキストだけで、見出しの検査は Markdown の下書きと Markdown のテンプレートの組でだけ行う。

**スクリプトの置き場所の指し方はホストで違う。**片方だけ書くともう片方で壊れる
（`${CLAUDE_SKILL_DIR}` は Codex では空に展開され、`/scripts/...` を探しにいく）。

```bash
# Claude Code
python3 ${CLAUDE_SKILL_DIR}/scripts/check_draft_constraints.py <下書きのパス> \
  [--template <テンプレートのパス>] [--max-chars <数>]

# Codex（このスキルのディレクトリからの相対パス）
python3 scripts/check_draft_constraints.py <下書きのパス> \
  [--template <テンプレートのパス>] [--max-chars <数>]
```

| 終了コード | 意味 |
|---|---|
| 0 | 契約を満たしている（警告は出ていることがある） |
| 1 | 下書きが空、テンプレートの見出しが欠けている、明示された字数を超えている |
| 2 | **検査は走っていない。**ファイルが無い、未対応の形式（HTML など）、UTF-8 で読めない、テキストの下書きにテンプレートを渡した |

終了コード 2 は「問題なし」ではない。報告では、機械の検査を未検証と書く。

**警告（未記入マーカー、逐語的重複）は意図的なことがある**ので終了コードを変えない。該当箇所を見て、意図的なら残す。

**この検査に項目を足すときは、`evals/cases.json` に欠陥を仕込んだ fixture を先に置く。**
fixture の無い検査は、次のバージョンで黙って落ちても気付けない。`python3 evals/run.py` で全件通ることを確認してから足す。
