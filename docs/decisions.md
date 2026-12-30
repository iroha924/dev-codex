# 判断の記録

この設定で何を採らないと決めたかと、その理由。**設定を足す・変える提案をする前に読む。**ここにある判断を覆すには、新しい実害の証拠が要る。

1 件ごとに、決めたことと理由、あれば見直す条件を短く書く。上書きした判断は残さず書き換える。2026-12-19 より前の書き方は `git show afa3024:README.md` で読める。

## フックを置く条件

Codex のフックで、コマンドを塞ぐものは置かない。このリポジトリの git hook（`pre-commit` など）は、この条件の対象外。

**理由:** `--no-verify` を弾くフックを置いたことがある。27 行だったものが、`bash -c` や `eval` の抜け道を塞ぐうちに 669 行のシェルパーサと 232 件のテストになり、廃止した。シェルの構文に終わりは無く、危険だった不具合は全部その複雑さから出た。コマンドを書くのはエージェントであって、フックを騙そうとする攻撃者ではない。

否定したのはフックという仕組みではなく、終わりの無い面を塞ぐ設計である。

| 置かない | 置いてよい（全部を満たすもの） |
|---|---|
| シェルの構文や任意の入力のように、終わりの無い面を塞ぐもの | 判定の対象が有限で、塞がずに情報を足すだけ |
| 実害の証拠が無いのに、特定の道具を使うよう促すだけのもの | 当たりすぎても無害で、当たらなければ今までどおりに戻る |
| | 毎回同じ結果で、短く、失敗しても作業を止めず、動作を確かめる手段がある |

**失敗したらツールの実行を止める設定（`onFailure: "block"`）も使わない（2026-12-23）。**検査が落ちただけで作業が止まり、上の「失敗しても作業を止めず」に反する。見直すのは、`AGENTS.md` の指示だけでは防げなかった実害が出て、判定の対象を有限にできるとき。

## コマンドの許可と禁止（rules）を配らない

`~/.codex/rules` は、このリポジトリから配らない。

- **`prompt`（確認）を置かない。**`npx`・`bunx`・`bun x` に置いたが、翌日に消した（2026-09-27）。全リポジトリで使うたびに確認が出て、邪魔なだけだった。当時の `codex exec` は承認を求めず、確認ではなく拒否になっていた。パッケージの来歴の確認は `AGENTS.md`「セキュリティ」が持つ
- **`forbidden`（禁止）も置かない。**対話の使い勝手が落ち、全プロジェクトに効くため

**承知している穴:** `~/.codex/rules/*.rules` の allow に当たるコマンドは、read-only のサンドボックスの外で走る（2026-09-27 に実測: `codex exec -s read-only` で `git add` が通った）。対話で「常に許可」した `git commit` や `git push` がそこに溜まり、サブエージェントの read-only も抜ける。許可済みのコマンドは、下の自動承認レビューにも原則回らない。**効いてほしくない allow は、各 PC で `~/.codex/rules/default.rules` から消す。**

## コマンドの自動承認レビュー

`workspace-write` のセッションでは、自動承認レビューを既定のまま使う。各 PC に `approvals_reviewer` は配らない。明示した設定や管理ポリシーがあればそちらに従う。

**根拠（2026-12-31 に確認）:** [公式の変更履歴](https://learn.chatgpt.com/docs/changelog)は自動レビューが既定と書き、[Auto-review のページ](https://learn.chatgpt.com/docs/sandboxing/auto-review)は CLI の既定を人の確認と書いていて、食い違う。手元の記録では、設定を書いていない対話の `workspace-write` はすべて自動レビューだった。`codex exec` も `workspace-write` なら自動レビューに回る。

サンドボックスの外でコマンドを実行するたびに人が確認する負担を減らすため。自動レビューが実行を許可しても、方針の Go、PR の最終レビュー、外部への投稿前に必要な承認は引き続き人が行う。判断の範囲は [AGENTS.md](../AGENTS.md) に従う。

見直すのは、既定が人の確認に戻って負担が増えたときか、自動レビューが通した操作で実害が出たとき。

会話検索の評価（`evals/session-search/agent_eval.py`）では使わない。サンドボックスの外の操作が通ると、方式の差を測れないため。

## スキルの説明文を一覧に載せる

各 PC の `config.toml` の `[features]` に `omit_skill_descriptions = false` を入れる（2026-12-31）。

**理由:** 既定では、最初に渡るスキルの一覧が名前と場所だけになる（[公式](https://learn.chatgpt.com/docs/build-skills)。手元の一覧でも確認）。ここのスキルは、使う場面と使わない場面を説明文に書いている。スキルの名前を変える案と、`AGENTS.md` に使う場面を並べる案は採らない。前者は `$名前` の呼び方が変わり、後者は同じ説明を 2 か所で持つことになる。

一覧は約 1,500 文字から約 9,000 文字に増える。見直すのは、説明文につられて関係ないスキルが動くようになったとき。

## Web 検索を live にする

各 PC の `config.toml` に `web_search = "live"` を入れる。

**理由:** 既定の `cached` は OpenAI の索引だけを引き、現行のドキュメントを取りに行かない。

**承知のうえで採ったリスク（2026-09-15）:** Codex の read-only のサンドボックスは読み取りを制限せず、リポジトリの外も読める（実測）。live にすると、Issue や Web の本文に仕込まれた指示で、読んだファイルの中身を検索ワードに乗せて外へ出す経路ができる。

## モデルと effort を書かない

`config.toml` の手順にも、スキルにも、agent にも書かない（2026-10-18、持ち主の判断）。そのときの既定の良いモデルを使う。

既定のモデルが変わっても固定しない（2026-12-23 に GPT-6.3 Astra への変更を受けて確認）。各 PC の `config.toml` に `model` や `model_reasoning_effort` が残っていると、既定の変更は届かない。

## 委任は 3 つの役だけにする

| 役 | 残す理由 |
|---|---|
| `prose-reviewer` | 文脈の分離。自分の下書きを新鮮な目では読めない |
| `researcher` | 外部の一次情報を大量に読み、結論だけを返す |
| `design-challenger` | 案を作った側の考えを知らない文脈で反論する |

**理由:** 起動回数を数えたところ、382 の会話で、ほかの役は一度も使われていなかった（2026-09-21）。**仕組みを足すと使った記録が残り、必要だった証拠に見える。**

**役の TOML では、書き込みも Web 検索も制限できない。**子は親のサンドボックス・承認・設定を継ぐ。役で効くのは `developer_instructions`、モデルと effort まわり、`features` と `skills` の無効化だけである（[role.rs](https://github.com/openai/codex/blob/d27764b82f7118f674371e6d6e76271d9d606edb/codex-rs/core/src/agent/role.rs) を 2026-10-09 に、[公式の subagents のページ](https://learn.chatgpt.com/docs/agent-configuration/subagents)を 2026-10-19 に確認）。ファイルを書き換えないことは、役の指示で頼んでいるだけである。効かないキーを書くと、テストが落とす。

## 常時載せるものを絞る

`AGENTS.md` には、最初の 1 手を打つ前に無いと取り返しがつかないものだけを置く。

- 作業の種類で決まるものはスキルに置く。Codex には、開いたファイルに合わせて読み込む仕組みが無いので、それ以外は CI やエージェント基盤の規範も含めて `AGENTS.md` に置く
- 消えると困る規定には `<!-- invariant: 名前 -->` の目印を付け、テストがちょうど 1 回あることを見る。**意味だけが変わる書き換えは見つけられない**
- 行数と byte 数に上限がある。上げるときは、上の基準に当たる理由を添える

## Claude と規範を共有しない

Claude Code の設定は `iroha924/dev-claude` に分け、2 つのリポジトリは互いを参照しない（2026-10-18）。同じ名前のスキルも別々に直す。同じ規範を両方に書いているが、突き合わせる検査は置かない。

**理由:** Codex を使わない PC があり、規範の読み込み方も違う。Claude は開いたファイルに合わせて読み込めるが、Codex はできない。

## 配り方

**agent だけコピーで配り、`AGENTS.md` とスキルは symlink にする。**Codex は symlink の agent を拒否する（2026-09-22 に確認。起動時に `agent type is currently not available` と出る）。スキルは [symlink を追うと公式に書かれている](https://learn.chatgpt.com/docs/build-skills)。1 つずつ張るのは、`npx skills` で入れた外部のスキルが同じ場所にあるため。

**`config.toml` は配らない。**Codex 自身が書き換えるので、symlink にすると git が常に汚れる。

**自分が配ったものだけを上書き・削除する。**目印は `~/.codex/.dev-codex-agents-manifest.json` の記録と、このリポジトリの中を指す symlink。同じ名前の別のものは `~/.dev-codex-backup/` へ移し、ほかはその場に残す。消したスキルの壊れたリンクは、次に配るときに片付ける。

**git hook は、メインの clone の中でだけ配る。**`core.hooksPath` を絶対パスにし、worktree の中では配らない（`pre-commit` の検査は走る）。bisect などで切り出した古いコミットの設定が全体へ配られるのを防ぐ。会社や他のツールが置いた `core.hooksPath` は変えない。

**このリポジトリで開いたときの二重読み込みは、`.codex/config.toml` の `project_doc_max_bytes = 0` で止める。**

## 会話のレポートに `codex exec --json` を使わない

`session-report` は、保存された会話の記録だけを読む（2026-12-23）。

**理由:** `--json` は、これから流す `codex exec` の出力で、終わった会話には使えない。レポートの対象は人との会話で、週のレポートは `codex exec` の実行を既定で除いている。見直すのは、保存された記録から必要な情報が取れなくなったとき。

## Cloud での利用を前提にしない

スキルは、手元の PC で使う前提で書く（2026-12-23）。`session-search` と `session-report` は手元の会話の記録を読むので、Cloud では手元の会話を扱えない。この 2 つと `prompt-lint` は、スクリプトを `~/.agents/skills/` のパスで呼ぶ。見直すのは、Cloud で使いたいスキルが出たとき。

## CI とテストの分け方

`tests/test_session_search.py` と `tests/test_session_report.py` は、commit のたびに流すには遅いので `pre-commit` に入れない。CI の権限は `contents: read` だけで、Action は commit SHA で固定する。

## Claude と Codex のバージョンを書かない

いつ確かめたかは日付で書く。どちらも常に最新にするので、番号はすぐ古くなる。テストが番号の形を止める。

## 会社の PC 用の設定集から取り込まなかったもの

`code-comments`、`review-triage`、`root-cause`、`writing-quality`、`grill`、`prompt-lint`、`session-search`、`session-report`、`design-challenger` は、会社の PC 用の設定集（dev-com）から写して個人用に直した。dev-com は 2026-12-19 に消したので、今はここが編集元になる。

| 取り込まなかったもの | 見直す条件 |
|---|---|
| ADO の業務のスキル（ado、sprint-report、work-item-ready、pr-evidence-pack、pr-review-assist、ci-failure-triage、pipeline-change-check、incident-report） | 無し。会社に固有 |
| prompt-regression、python-change-check | 要るプロジェクトが出たとき |
| change-risk-reviewer | 重なるレビューが無いとき |
| incident-evidence-analyst | 障害のログを読む用事が出たとき |
| 利用状況のフック、モデルと effort の案内 | 無し。個人では既定の良いモデルを使う |
