# dev-codex

Codex の個人設定をまとめたリポジトリ。ここを編集し、`install.py` で `~/.codex` と `~/.agents/skills` へ配って、どの PC でも同じ設定を使う。

- なぜこの形なのか、何を採らないと決めたかは [docs/decisions.md](docs/decisions.md)
- Claude Code の設定は別のリポジトリ（`iroha924/dev-claude`）にある

## セットアップ

1. Codex を一度起動し、`~/.codex` を作る
2. clone して `install.py` を流す。何度流しても安全

```bash
git clone https://github.com/iroha924/dev-codex.git ~/Projects/dev-codex
~/Projects/dev-codex/install.py
```

3. 下の「PC ごとに手で入れる設定」を入れ、Codex を再起動する

配るものと同じ名前の設定が元からあれば、消さずに `~/.dev-codex-backup/<日時>/` へ移す。ほかの設定はそのまま残る。

### PC ごとに手で入れる設定

`~/.codex/config.toml` は Codex 自身が書き換えるので配らない。各 PC で、最初の `[...]` の表より前に書く（末尾に足すと、直前の表のキーとして読まれる）。

```toml
web_search = "live"
```

`[features]` の表には次を足す（表が無ければ作る）。

```toml
[features]
omit_skill_descriptions = false
```

`web_search` は、既定のままだと現行のドキュメントを取りに行かない。live には情報が外へ出るリスクがあり、承知のうえで使っている（[docs/decisions.md](docs/decisions.md) の「Web 検索を live にする」）。

`omit_skill_descriptions` は、既定のままだとスキルの名前しか Codex に渡らず、下の表の「動くきっかけ」が伝わらない（[docs/decisions.md](docs/decisions.md) の「スキルの説明文を一覧に載せる」）。

`model` と `model_reasoning_effort` の行があれば消す。残っていると、既定のモデルが変わっても古いモデルのまま動く（[docs/decisions.md](docs/decisions.md) の「モデルと effort を書かない」）。

コマンドの承認は、既定の自動レビューに任せる。`approvals_reviewer` の追記は不要（[docs/decisions.md](docs/decisions.md) の「コマンドの自動承認レビュー」）。

## 設定を変える

**編集するのはこのリポジトリの中のファイル。**main は PR でしか変えられず、CI の `test` が通らないと merge できない。毎週月曜に、公式資料と突き合わせた変更の PR が届くことがある（[docs/decisions.md](docs/decisions.md) の「設定の点検は週に 1 回、クラウドで行う」）。

| 変えたもの | 反映されるとき |
|---|---|
| `AGENTS.md`、既存のスキル | 保存して、Codex を開き直したとき（symlink で直接見ている） |
| `agents/` | commit・merge・rebase・ブランチの切り替えをして、Codex を開き直したとき（コピーを配り直す） |
| 新しく足した・消したスキル | 同上（リンクを張り直す） |

他の PC では `git pull` で反映される。`~/.codex/agents/` 側で直すと、次に配るときに止まって反映されない。

## スキル

会話の内容に合わせて Codex が自分で選ぶ。`$スキル名` と打って呼ぶこともできる。

| スキル | できること | 動くきっかけ |
|---|---|---|
| `writing-quality` | 人に読まれる文章を書く・直す・レビューする | PR や issue を作る直前、「返信の文面を考えて」「この文章を書き直して」 |
| `code-comments` | コードのコメントを、後から読む人に必要なことだけに絞る | コメントを書く・直すとき |
| `review-triage` | 受け取ったレビュー指摘を、直すものと見送るものに分ける | 「レビューが来た」「この指摘どうする」 |
| `root-cause` | `git bisect` で、壊れた原因のコミットを探す | bisect を始める前、「いつから壊れた？」 |
| `grill` | 要件や設計を `design-challenger` と議論して詰める。実装はしない | 戻しにくい変更の計画を立てるとき（Codex が 1 行断ってから始める）。ほかは `$grill` と呼んだときだけ |
| `prompt-lint` | プロンプトのファイルの文字コードや JSON の構文を点検する | `.md`・`.txt`・`.json`・`.jsonl` のプロンプトを直した後 |
| `session-search` | 過去の Codex の会話を探して答える | 「前に何て言ってた？」「前回どうしたっけ」 |
| `session-report` | 1 つの会話や 1 週間分の会話を、振り返り用の HTML にする | 「このセッションのレポートを作って」「今週の振り返りのレポート」 |
| `agent-config` | 設定を変える前に、過去の判断と編集する場所を確かめる | 「スキルを作りたい」「hook を入れたい」、設定が効かないとき |

戻しにくい変更とは、schema・マイグレーション・データの書き込み・権限・公開契約・リリース・セキュリティに触れるもの。

## agent

Codex が別の文脈で作業させる相手。ふだんは Codex が自分で進め、次の場面だけ振る。

| agent | できること | 動くきっかけ |
|---|---|---|
| `researcher` | 公式ドキュメントなど、リポジトリの外を調べる | 大量に読む調べものがあるとき |
| `prose-reviewer` | 書いた本人ではない目で文章をレビューする | `writing-quality` で、長い文章や重要な文章を書いたとき |
| `design-challenger` | 要件や設計の案に反論する | `grill` の議論の相手 |

## 規範

`AGENTS.md` に、人が決めること、止まる条件、外へ送る前の承認、報告の書き方などがある。**毎回、全部読み込まれる。**Codex には、開いたファイルに合わせて読み込む仕組みが無いため。

## 自動で動くもの

| もの | 動くとき | すること |
|---|---|---|
| git hook `pre-commit` | このリポジトリで commit する前 | `tests/test_install.py` と `tests/test_scripts.py` を流す。**落ちると commit できない** |
| git hook `post-commit` `post-merge` `post-rewrite` `post-checkout` | commit・merge・rebase・ブランチの切り替えの後 | `~/.codex` と `~/.agents/skills` へ配り直す |
| CI（`.github/workflows/test.yml`） | PR と main への push | `pre-commit` と同じ 2 本に、会話の検索とレポートのテストを足して流す。**落ちると merge できない** |

**Codex のフックは置いていない。**理由と、置いてよい条件は [docs/decisions.md](docs/decisions.md) の「フックを置く条件」。

## 会話の検索の索引

`session-search` と `session-report` には Python 3.14 が要る（9 日より古い会話の記録が圧縮されていて、それより前の Python では読めない）。索引とレポートは `~/.local/share/dev-codex/` に置く。場所は環境変数 `DEV_CODEX_DATA` で変えられる。

「索引を更新できなかった」と出たら、前の索引で検索していて、新しい会話は入っていない。多くは、Codex のサンドボックスがそこへの書き込みを止めているためで、`~/.codex/config.toml` に足すと書けるようになる。

```toml
[sandbox_workspace_write]
writable_roots = ["/Users/<ユーザー名>/.local/share/dev-codex"]
```

## フォルダ構成

| 場所 | 中身 | 配るか |
|---|---|---|
| `AGENTS.md` | 規範 | `~/.codex/AGENTS.md` へ symlink |
| `skills/` | スキル | `~/.agents/skills/` へ 1 つずつ symlink |
| `agents/` | agent の定義 | `~/.codex/agents/` へコピー |
| `.codex/` | ここで Codex を開いたとき、規範が 2 回載るのを止める設定 | 配らない |
| `install.py`、`githooks/` | 配る仕組み。`githooks/` は `install.py` が書き出す | 配らない |
| `tests/` | commit と CI で流すテスト | 配らない |
| `evals/` | 会話の検索とレポートの評価。モデルを呼ぶものは手で流す | 配らない |
| `docs/` | 判断の記録 | 配らない |

## 困ったとき

| 症状 | すること |
|---|---|
| `install.py` が「編集されている」と言って止まる | `~/.codex/agents/` 側の編集をこのリポジトリへ移す。捨ててよければ `--force` を付ける |
| commit できない | 出ているテストの失敗を直し、`git add` し直す（`git add` 済みの内容を検査している）。手で流すなら `python3 tests/test_install.py` と `python3 tests/test_scripts.py` |
| 手元で通ったのに CI で落ちる | `tests/` の 4 本を `python3.14` で直接流す。会話の検索とレポートのテストと、git hook のテストは、commit の前には流れない |
| clone を別の場所へ移した | `git config --unset core.hooksPath` の後に `install.py` を流す |
| 会社のツールが `core.hooksPath` を使っている PC | hook は入らない。`git pull` の後に `install.py --deploy-only` を流す |
| 配る前の設定を使いたい | `~/.dev-codex-backup/<日時>/` にある。同じ場所へ戻すと次に配るときにまた退避されるか止まるので、要る中身をこのリポジトリへ写す。溜まったら手で消す |
