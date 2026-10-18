---
kind: plan
status: approved
codex_session: 01a14d67-8037-75f3-be63-8ad42a168af6
codex_rounds: 4
approved_at: 2026-10-18
---

# Codex 用の deep-latest を足し、実行したリポジトリの Codex の設定を公式アップデートと突き合わせる

## 要点

- `skills/deep-latest/`（SKILL.md、`agents/openai.yaml`、`scripts/fetch_updates.py`）を足し、`install.py` が `~/.agents/skills` に配る。`$deep-latest` と名前で呼んだときだけ動く
- 相手は実行したディレクトリの git ルート。その下の Codex の設定を、形で集めてホストで分類したものだけを突き合わせる
- 見るソースは Codex / OpenAI の 3 本。既読の記録はリポジトリごとに `~/.codex/deep-latest/` に持ち、初回は自動で全体の突き合わせにする
- 別の AI を起動せず、反証は `design-challenger`、戻しにくい変更は `grill` に渡す。PR を作るかは返答の最後に聞いてターンを終える
- dev-com にも同じスクリプトを写す（dev-com の `.claude/plans/2026/10/18-global-deep-latest.plan.md`）。この skill だけは dev-codex が元
- 変えないもの: `install.py`、既存の skill と agent、AGENTS.md

## 持ち主の決定

- deep-latest を dev-codex と dev-com にも持たせ、Codex 側で動く skill にする（2026-10-18）
- 3 つともグローバルにする。どのプロジェクトで実行しても、その配下の設定が対象になる（2026-10-18、議論の 1 往復目の後に持ち主が追加）

## 目的

- どのリポジトリで Codex を開いても `$deep-latest` で、そのリポジトリの Codex の設定について前回以降の公式アップデートで直すものが一覧で出て、PR を作るかを聞かれる
- 同じ PC で 2 つのリポジトリを回しても、片方の記録が進んだせいでもう片方が項目を見落とさない
- 初めて回すリポジトリでは、直近 7 日の外の変更も全体の突き合わせで拾われる

## 対象外

- Claude の設定の突き合わせ（dev-claude の Claude 用の役目）
- Claude のソース（Claude Code の Atom、Claude Platform、Claude Code のドキュメント）
- 暗黙の起動（重い監査なので名前で呼んだときだけ）

## 前提

- 元にする Claude 用と、合意した仕様の全体は dev-claude の `.claude/plans/2026/10/18-global-deep-latest.plan.md`（同じ Codex の会話で 4 往復して合意した）。スクリプトの仕様はそこの「fetch_updates.py」と同じで、違いはこの plan の方針に書く
- Codex は `$HOME/.agents/skills` と、cwd からリポジトリのルートまでの `.agents/skills` から skill を読む。`agents/openai.yaml` の `policy.allow_implicit_invocation: false` で暗黙の起動を止める（https://learn.chatgpt.com/docs/build-skills 、2026-10-18 に確認）
- `install.py:255-256` は `skills/` の下を 1 つずつ `~/.agents/skills` に symlink で張る。既存の skill はスクリプトを配る先の絶対パスで呼ぶ（`skills/session-search/SKILL.md:12`）
- AGENTS.md「止まるとき」は別の AI（`claude`、`codex exec`）を起動しない。「人が決める」は戻しにくい領域に触れる変更を Go の前に `grill` で詰める。別の文脈の相手は `design-challenger`（`spawn_agent` で `fork_turns: "none"`、`skills/grill/SKILL.md`）
- 文書にツールのバージョンを書かない（`tests/test_install.py` の `VersionPinTest`）。skill と agent にモデルと effort を書かない（README「PC ごとに手で入れる設定」）
- CI は `tests/test_install.py`・`test_scripts.py`・`test_session_search.py`・`test_session_report.py` を流す（`.github/workflows/test.yml:26-30`）
- Codex のドキュメント本体に更新日時の取れる sitemap は無い（https://learn.chatgpt.com/sitemap.xml と /docs/sitemap.xml が 404、2026-10-18 に確認）。通常の実行は部分監査になる
- 未検証: Codex に、選択肢付きで聞いてその場で答えを受け取る道具が通常のモードであるか。無い前提で、返答の最後に聞いてターンを終える

## 方針

### ファイル

- `skills/deep-latest/SKILL.md`: description は「Codex の公式アップデート（changelog、OpenAI のニュース、Codex CLI のリリース）を前回以降だけ拾い、実行したリポジトリの Codex の設定（AGENTS.md・skill・custom agent・config.toml・hooks）の直すものを探す。`--full` で全体を突き合わせる。$deep-latest と名前で呼ばれたときに使う」の趣旨。`metadata.short-description` を付ける
- `skills/deep-latest/agents/openai.yaml`: `policy.allow_implicit_invocation: false`
- `skills/deep-latest/scripts/fetch_updates.py`: dev-claude の Claude 用と同じ作り。違いは次だけ
  - ソースは `codex`（changelog の RSS）、`openai-news`（RSS）、`codex-cli`（`git ls-remote` のタグ）の 3 本
  - 記録先は `~/.codex/deep-latest/<名前>-<hash>.json`
  - `targets` の `--host` の既定は `codex`
  - ファイルと subprocess の encoding は全部 `utf-8`。dev-com と同じファイルにする（違いを作らない）
- 呼び方は `python3 ~/.agents/skills/deep-latest/scripts/fetch_updates.py`。相手は `--repo "$(git rev-parse --show-toplevel)"`、結果は `--out <一時ディレクトリ>/updates.json`

### SKILL.md の手順（Claude 用との違い）

- 0: 相手を決める。git の外なら止めて聞く。`git status --short` が空でなければ止めて聞く
- 1: `check`。`full_required` が `true` なら `--full` の扱いにし、報告に初回と書く。結果はこのセッション専用の一時ディレクトリに置き、パスを返答に書く
- 2: 一次情報は https://learn.chatgpt.com/docs と手元の `codex --help`・`~/.codex/`。資料どうしが食い違えば、別の AI に聞かず未確認として報告に残す
- 3 の対象: `targets --host codex` の `classified` と、`unclassified` のうち相手の install のスクリプトか README が `~/.codex` か `~/.agents` に配ると書いているもの、内容が Codex 固有（隣に `agents/openai.yaml`、`developer_instructions`、`metadata.short-description`）のもの。分類できないものは名前だけ報告し、提案を作らない
- 3 の読む範囲とモデル名・バージョンの扱いは Claude 用と同じ（通常は拾った項目の参照先だけ、`--full` は全設定を起点に。書くかどうかは相手の README と指示ファイルの決まりに従う）
- 4 の敵対的セルフレビュー: `design-challenger` を `spawn_agent` で `agent_type: "design-challenger"`、`fork_turns: "none"` で起動し、指摘ごとに「対象のファイルと行・出典の URL と引用・変更の中身・相手のリポジトリの既存の方針」を渡して反論させる。耐えたものだけ残す。agent か `spawn_agent` が使えなければ「敵対的セルフレビュー未実施」と書き、反映しない
- 5: 耐えた指摘の一覧と選択肢（PR を作る / 作業ツリーに残す / 何もしない）を返答の最後に書いてターンを終える。記録はまだ進めない
  - PR を作る: 検査のコマンドを相手の README・指示ファイル・CI の workflow から探し、見つからなければこの選択肢を出さない。戻しにくい領域に触れる変更は先に `grill`。PR 本文はそのホストの規範の外への送信の手順に従う
- 6: 返事が来たら 1 の結果から続ける。「選ばれた処理を完了 → `commit` → 最終報告」の順。全体の突き合わせ・根拠のページの取得・敵対的セルフレビューを終えた回だけ `--full-done`。`commit` が失敗したら、記録を進められなかったことと次回に同じ項目が出ることを報告に書く。返事が来ないまま終わった回は記録を進めない

### テストと文書

- `tests/test_scripts.py` に、dev-claude の `FetchUpdatesTest`・`CodexCliTagsTest` を写したものと、足した仕様のテスト（記録先の計算、`state_path` の食い違いで止まる、`full_done_at`、`targets` の分類、日本語と空白を含むパス、同じ名前の別の clone、symlink を通したパス）を足す。ネットワークには出ない
- README の skill の表に `deep-latest` の行と、記録の場所を書く
- README「dev-com から取り込んだもの」の表に行を足し、この skill は dev-codex が元で dev-com へ写すことを書く

## 採った案と棄却した案

- 採用: グローバルの skill。棄却: 各リポジトリの `.agents/skills` に専用で置く（持ち主の決定）
- 採用: 反証は `design-challenger`。棄却: `codex exec` や `claude` で別の会話を立てる（AGENTS.md「止まるとき」）
- 採用: 返答の最後に聞いてターンを終え、記録は選ばれた処理の後に進める。棄却: 聞く前に記録を進める（途中で止まると項目を見たことになる）
- 採用: dev-com とスクリプトを同じにする。棄却: dev-com だけ Windows 向けに書く（2 つが少しずつずれる）

## 手順

- S1: `fetch_updates.py` を足し、テストを足す
- S2: SKILL.md と `agents/openai.yaml` を足す
- S3: README を直す

## 完了条件

- A1: `python3 tests/test_install.py && python3 tests/test_scripts.py` → どちらも OK
- A2: `python3 skills/deep-latest/scripts/fetch_updates.py check --repo . --state <一時>/s.json --out <一時>/r.json` → codex・openai-news の `since_from` が `7 days`、codex-cli が `記録なし（大きい順に 5 件）`、全ソース `ok: true`、`full_required: true`。続けて `commit <一時>/r.json --state <一時>/s.json --full-done` → 終了コード 0 で `full_done_at` が入る
- A3: `python3 skills/deep-latest/scripts/fetch_updates.py targets --repo ~/Projects/dev-claude --host codex` → `classified` が空、`other_host` に `claude/CLAUDE.md` が入る
- A4: `python3 install.py && ls -l ~/.agents/skills/deep-latest` → このリポジトリの `skills/deep-latest` を指す symlink
- A5: （持ち主が対話で流す）`cd ~/Projects/dev-claude/claude && codex` で `$deep-latest` → 相手が `~/Projects/dev-claude` になり、Codex の設定が無いことと `unclassified` の扱いが報告に出て、選択肢で止まる
- A6: `gh pr checks <PR の番号>` → test が pass

## リスク

- `design-challenger` が起動できない環境 → 反映しないで報告に書く。提案は一覧で残る
- 返事が来ないまま会話が終わる → 記録は進まず、次の回に同じ項目が出る
- dev-com と少しずつずれる → 取り込みの表に確かめた commit を持ち、`fetch_updates.py` は同じファイルにする

## 未解決

なし

## 変更履歴
