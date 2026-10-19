# dev-codex

個人の Codex のグローバル設定（規範・skill・custom agent）の編集元。`~/.codex` と `~/.agents/skills` から参照させる。

Claude Code の設定は dev-claude、会社の PC の Codex の設定は dev-com にある。3 つは互いを参照せず、それぞれ単独で入れられる。共通の skill も、それぞれのリポジトリに別のファイルとして持つ（Codex を使わない PC もあるため）。

## セットアップ

```bash
git clone https://github.com/iroha924/dev-codex.git ~/Projects/dev-codex
~/Projects/dev-codex/install.py
```

Codex を先に一度起動して `~/.codex` を作っておく（無いと止まる）。`install.py` は何度流してもよい。

| リポジトリ側 | 配る先 | 配り方 |
| --- | --- | --- |
| `AGENTS.md` | `~/.codex/AGENTS.md` | symlink |
| `skills/<名前>/` | `~/.agents/skills/<名前>` | symlink（skill ごと） |
| `agents/<名前>.toml` | `~/.codex/agents/<名前>.toml` | 実ファイルでコピー |
| `.codex/config.toml` | 配らない | このリポジトリで Codex を開いたとき、`~/.codex/AGENTS.md` と直下の `AGENTS.md` が二重に載るのを `project_doc_max_bytes = 0` で止める |

- Codex がユーザーの skill を探すのは `~/.agents/skills` で、[symlink を追うと公式に書かれている](https://learn.chatgpt.com/docs/build-skills)。skill ごとに張るのは、Skills CLI（`npx skills`）で入れた外部の skill が同じ場所にあるため
- agent 定義は、Codex が symlink を拒否する（2026-09-22 に確認。起動時のエラーは `agent type is currently not available`）のでコピーする。コピーは生成物で、`~/.codex/.dev-codex-agents-manifest.json` の hash でデプロイ先の編集を見つけると止まる（捨ててよいなら `--force`）
- `~/.codex/config.toml` は配らない。Codex 自身が書き換えるので、symlink にすると git が常に汚れる
- 配る先に元からあった、このリポジトリのものでないもの（外を指す symlink、記録の無い同名のファイル）は、消さずに `~/.dev-codex-backup/<日時>/` へ移す。要らなくなったら手で消す

`install.py` は `core.hooksPath` をこの clone の `githooks/` の絶対パスへ向ける。`git pull`・commit・ブランチの切り替えの後に `install.py --deploy-only` が流れて配り直し、`pre-commit` が `tests/test_install.py` を流す（落ちると commit できない）。linked worktree の中では配らない。clone を別の場所へ移したら、`git config --unset core.hooksPath` で古い設定を外してから `install.py` を流し直す。会社や他のツールが `core.hooksPath` を置いている PC では変えずに hook を入れないので、`git pull` の後に `install.py --deploy-only` を手で流す。

### PC ごとに手で入れる設定

各 PC の `~/.codex/config.toml` に、最初の `[...]` の表より前に書く（末尾に足すと直前の表のキーとして読まれる）。

```toml
web_search = "live"
```

- `web_search` の既定の `cached` は OpenAI の索引だけを引き、現行のドキュメントを取りに行かない
- **承知の上で採ったリスク（2026-09-15）:** Codex の read-only の sandbox は読み取りを制限しない（実測でリポジトリの外も読めた）。live にすると、Issue や Web の本文に仕込まれた指示で、読んだファイルの中身を検索クエリに乗せて外へ出す経路ができる
- モデルと effort は、ここにも skill と agent にも書かない（2026-10-18、持ち主の判断）。そのときの既定の良いモデルを使う

## 更新の流れ

編集はこのリポジトリ側で行う。`~/.codex` と `~/.agents` 側は symlink か生成物である。

```bash
cd ~/Projects/dev-codex
$EDITOR AGENTS.md
git add -A && git commit -m "docs: 規範を更新" && git push
```

hook を入れた PC では `git pull` で反映される。skill を消した後は、ほかの PC でも `install.py` を流す（このリポジトリを指す壊れたリンクだけを片付ける）。

`.github/workflows/test.yml` は、`main` への push と PR で、Python 3.14 で `tests/` の 4 本（`test_install.py`・`test_scripts.py`・`test_session_search.py`・`test_session_report.py`）を流す。権限は `contents: read` だけで、使う Action は `actions/checkout` と `actions/setup-python` の 2 つを commit SHA で固定している。

Codex のバージョンは文書に書かない（常に最新に追従するので、書いた番号はすぐ古くなる）。いつ確かめたかは日付で書く。`tests/test_install.py` の `VersionPinTest` が番号を落とす。

## 構成

```
AGENTS.md          規範（~/.codex/AGENTS.md の元）
agents/            custom agent（researcher、prose-reviewer、design-challenger）
skills/            skill
evals/             session-search と session-report の評価（モデルを呼ぶものは手で流す）
install.py         配る
githooks/          install.py が生成する git hook
tests/             install.py・規範・スクリプトの検査
```

| skill | いつ使うか |
| --- | --- |
| `agent-config` | Codex の設定を評価・変更するとき。この README を先に読む |
| `code-comments` | コードのコメントを書く・直すとき |
| `review-triage` | 受け取ったレビューの指摘の採否を決めるとき |
| `root-cause` | git bisect で原因のコミットを探すとき |
| `writing-quality` | 人に読まれる文章を書く・直す・レビューするとき |
| `grill` | 要件や設計を `design-challenger` と議論して詰めるとき。戻しにくい領域に触れる変更は、実装の前に Codex が自分で始める（始める前に 1 行伝える）。それ以外は `$grill` と名前で呼ぶ |
| `prompt-lint` | プロンプトのファイル（md / txt / json / jsonl）を直した後の機械の検査 |
| `session-search` | 過去の Codex の会話の中身を聞かれたとき |
| `session-report` | 1 つの会話（と 1 週間分）のレポートを HTML にするとき |
| `deep-latest` | 実行したリポジトリの Codex の設定を、前回以降の公式アップデート（changelog・OpenAI のニュース・Codex CLI のリリース）と突き合わせるとき。`$deep-latest` と名前で呼んだときだけ動く。記録は `~/.codex/deep-latest/<名前>-<hash>.json` にリポジトリごとに持ち、全体の突き合わせを終えた記録が無いリポジトリでは全体を見る |

テストは `python3 tests/test_install.py` と `python3 tests/test_scripts.py` を commit の前に hook が流し、`tests/test_session_search.py` と `tests/test_session_report.py` は時間がかかるので CI でだけ流す（手元では `python3.14` で流す）。

### 会話の検索の索引

session-search と session-report は `~/.local/share/dev-codex/` に索引とレポートを置く（`DEV_CODEX_DATA` で変えられる）。Codex の記録は 9 日より古いものが `.jsonl.zst` に圧縮されるので、`python3.14` で流す（`compression.zstd` を使う）。3.14 でない Python で流すと、圧縮された記録は「読めなかった」と数えるだけで、3.14 で流し直すと読み直す。

索引は作業フォルダの外にあるので、Codex のサンドボックスからは書けないことがある。そのときは前の索引で検索し、「索引を更新できなかった」と出る。書けるようにするには、`~/.codex/config.toml` に足す。

```toml
[sandbox_workspace_write]
writable_roots = ["/Users/<ユーザー名>/.local/share/dev-codex"]
```

## 規範の書き方

- `AGENTS.md` には「最初の 1 手を打つ前に無いと取り返しがつかないもの」だけを置く。Codex にはファイルで条件ロードする機構が無いので、作業の種類で決まるもの以外（CI とエージェント基盤の規範を含む）はここに置く
- 失うと取り返しがつかない規範には `<!-- invariant: 名前 -->` を付け、`tests/test_install.py` がちょうど 1 回あることを見る。**名前の一致は文意の一致を保証しない**
- 常時ロードの量（非空行と byte 数）に天井を置く。上げるときは、上の基準に当たる理由を添える
- 開発者がふだん使わない硬い言葉は `tests/test_install.py` の `UNCOMMON_TERMS` が落とす

## 委任の役

| 役 | 残す理由 |
| --- | --- |
| `prose-reviewer` | 文脈の分離。自分の下書きを自分で新鮮な目では読めない。`writing-quality` の Step 5 段 2 が使う |
| `researcher` | 外部の一次情報を大量に読み、結論だけを返す |
| `design-challenger` | `grill` の議論の相手。叩き台を作った側の考えを知らない文脈で反論する |

2026-09-21 に、記録から起動回数を数えて役を絞った（382 session 中、ほかの役の起動は 0 回）。**構造を足すと、その構造を使った記録が残り、それが必要だった証拠に見える。**

**役の TOML では、書き込みも Web 検索も制限できない。**子は親の sandbox・承認・設定を継ぎ、ロールで効くのは `developer_instructions`・モデルと effort まわり・`features` と `skills` の無効化だけである（[role.rs](https://github.com/openai/codex/blob/d27764b82f7118f674371e6d6e76271d9d606edb/codex-rs/core/src/agent/role.rs)、2026-10-09 に確認。[公式の subagents のページ](https://learn.chatgpt.com/docs/agent-configuration/subagents)も、役の TOML の `sandbox_mode` などは親を上書きしないと書いている（2026-10-19 に確認））。効くキーの外は `tests/test_install.py` の `CodexAgentKeysTest` が落とす。書き換えないことは役の指示で頼んでいるだけである。

**read-only は `~/.codex/rules/*.rules` の allow に当たるコマンドには効かない**（実測 2026-09-27: `codex exec -s read-only` で `git add` が通った）。対話で「常に許可」した `git commit`・`git push` などがそこに溜まり、サブエージェントの read-only も抜ける。効いてほしくない allow は各 PC で `~/.codex/rules/default.rules` から消す。forbidden を配って塞ぐことはしない（対話の使い勝手を落とし、全プロジェクトに効くため）。

## 採らないと決めた機構

### コマンドを塞ぐフック

`--no-verify` を弾くフックは、元は 27 行だった。「`bash -c` 経由なら抜ける」「`eval` なら抜ける」を塞ぐうちに 669 行のシェルパーサになり、回帰テストが 232 件まで膨らんで廃止した。**シェル構文は実質無限なので、この方向に終端がない。**実際に危険だったバグは全部、その複雑さ自体が原因だった。ここでコマンドを書くのはエージェントであって、フックを騙そうとする攻撃者ではない。

置かない:

- 開かれた面（シェル構文、任意入力）を**塞ぐ**もの
- 実害の証拠が無いのに機構で促すだけのもの

置いてよい:

- 判定対象が有限で、**塞がずに情報を足すだけ**のもの
- 過剰マッチが無害で、過小マッチが現状維持へ戻るだけのもの
- 決定的・短く・fail-open で、プローブを伴うもの

### パッケージの実行の確認（prefix_rule）

2026-09-26 に `npx`・`bunx`・`bun x` を `prefix_rule` で `prompt` にしたが、2026-09-27 に消した。グローバルの設定は全リポジトリに効き、使うたびに確認が出て邪魔なだけだった。`codex exec` は承認を求めないので、当たると確認ではなく拒否になっていた。パッケージの来歴の確認は、`AGENTS.md`「セキュリティ」の「新しく足す依存は install 前に来歴を確かめる」が持つ。

### 規範を Claude と共有する

2026-09-22 に Claude と Codex の規範を 1 本の共有コアにし、2026-09-23 にホスト別の 2 本へ分けた。Claude は `paths` 付きの rule で条件ロードでき、Codex はできないので、載せ方が違う。2026-10-18 に設定集そのものを分けた（Claude は dev-claude）。同じ規範を両方に書いているが、突き合わせる検査は置かない。

## dev-com から取り込んだもの

dev-com（会社の PC の Codex の設定集）で直したものを、ここへ選んで取り込む。dev-com が変わったら、表の「確かめた commit」からの差分を見て、取り込むか、見送る理由を書いてから commit を進める。

```bash
git -C ~/Projects/dev-com diff <確かめた commit>..main -- <dev-com のパス>
```

| ここのパス | dev-com のパス | 確かめた commit | 個人用に変えたところ |
| --- | --- | --- | --- |
| `skills/code-comments/` | `skills/code-comments/` | 6d030b1 | 推奨の設定を外した。プロンプトのファイルの除外を外した |
| `skills/review-triage/` | `skills/review-triage/` | 6d030b1 | ADO のスレッドを GitHub の PR に、Work Item を issue にした。推奨の設定を外した |
| `skills/root-cause/` | `skills/root-cause/` | 6d030b1 | PowerShell の判定を bash に、Windows の注意を外した。推奨の設定を外した |
| `skills/writing-quality/` | `skills/writing-quality/` | 6d030b1 | ADO・Teams・Work Item・手順書を GitHub・Slack・issue・リリースノートに戻した。PR を作る例外（Go を出した依頼）を残した。`evals/` はこちらにだけある |
| `skills/grill/` | `skills/grill/` | de23b0b | Work Item を issue にした。推奨の設定と `reasoning_effort` を外した。戻しにくい領域の計画では自動で起動する（dev-com は手動のまま） |
| `agents/design-challenger.toml` | `agents/design-challenger.toml` | 6d030b1 | ADO と社内の固有名の扱いを外した |
| `skills/prompt-lint/` | `skills/prompt-lint/` | 6d030b1 | 起動を bash に、prompt-regression への案内を外した。推奨の設定を外した |
| `skills/session-search/` | `skills/session-search/` | 6d030b1 | 圧縮された記録を読む（`read_rollout_bytes`、`zstd_available`、読み直しの条件）。setup を 3.14 に（エラーとヘルプも）。読み取り専用の接続のパスを `as_uri` で URI にした（`#` や `?` を含むパス）。保存先と環境変数を `dev-codex` に |
| `skills/session-report/` | `skills/session-report/` | 6d030b1 | 文言と既定の保存先。推奨の設定を外した。週で report の sources を元の会話と照合する（記録が変わった・記録を確かめられない）。GitHub の PR・Issue を repo 付きの成果物にし、gh の操作を分類する（EXTRACT_VERSION 2）。週は期間に持ち主が発言した会話を選び、追記の項目と成果物を期間に出たものに絞る |
| `evals/session-search/`、`evals/session-report/` | 同じ | 6d030b1 | 名前を `dev-codex` に |
| `tests/test_session_search.py`、`tests/test_session_report.py` | 同じ | 6d030b1 | 圧縮された記録のテストを足した。上の変更のテストを足した |
| `tests/test_scripts.py` | `tests/test_scripts.py` | 6d030b1 | prompt-lint の分だけ |

`skills/deep-latest/` だけは向きが逆で、ここが元になる。スクリプトは dev-claude の `claude/skills/deep-latest/scripts/fetch_updates.py`（Claude 用）から、ソースを Codex の 3 本に、記録先を `~/.codex/deep-latest/` に、既定のホストを `codex` に変え、使わない Atom と sitemap の読み取りを消して作った。テスト（`tests/test_scripts.py` の deep-latest の分）も dev-claude から写した。dev-com へは `scripts/fetch_updates.py` とテストをそのまま写し、SKILL.md だけを会社向けに変える。ここで直したら dev-com にも写す。

取り込まないと決めたもの: ADO の業務の skill（ado、sprint-report、work-item-ready、pr-evidence-pack、pr-review-assist、ci-failure-triage、pipeline-change-check、incident-report）、prompt-regression と python-change-check（要るプロジェクトが出たら）、change-risk-reviewer と incident-evidence-analyst（重なるレビューが無いか、障害のログを読む用事が出たら）、利用状況のフックと、モデルと effort の案内（個人ではそのときの既定の良いモデルを使う）。
