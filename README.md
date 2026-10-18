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
model_reasoning_effort = "medium"
```

- `web_search` の既定の `cached` は OpenAI の索引だけを引き、現行のドキュメントを取りに行かない
- **承知の上で採ったリスク（2026-09-15）:** Codex の read-only の sandbox は読み取りを制限しない（実測でリポジトリの外も読めた）。live にすると、Issue や Web の本文に仕込まれた指示で、読んだファイルの中身を検索クエリに乗せて外へ出す経路ができる
- `model_reasoning_effort` を書かないとモデルの既定で動き、gpt-6.1-sol ではそれが `low` になる（2026-10-02 に確認）

## 更新の流れ

編集はこのリポジトリ側で行う。`~/.codex` と `~/.agents` 側は symlink か生成物である。

```bash
cd ~/Projects/dev-codex
$EDITOR AGENTS.md
git add -A && git commit -m "docs: 規範を更新" && git push
```

hook を入れた PC では `git pull` で反映される。skill を消した後は、ほかの PC でも `install.py` を流す（このリポジトリを指す壊れたリンクだけを片付ける）。

`.github/workflows/test.yml` は、`main` への push と PR で `tests/test_install.py` を流す。権限は `contents: read` だけで、使う Action は `actions/checkout` だけを commit SHA で固定している。

Codex のバージョンは文書に書かない（常に最新に追従するので、書いた番号はすぐ古くなる）。いつ確かめたかは日付で書く。`tests/test_install.py` の `VersionPinTest` が番号を落とす。

## 構成

```
AGENTS.md          規範（~/.codex/AGENTS.md の元）
agents/            custom agent（researcher、prose-reviewer）
skills/            skill
install.py         配る
githooks/          install.py が生成する git hook
tests/             install.py と規範の検査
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

2026-09-21 に、記録から起動回数を数えて役を絞った（382 session 中、ほかの役の起動は 0 回）。**構造を足すと、その構造を使った記録が残り、それが必要だった証拠に見える。**

**役の TOML では、書き込みも Web 検索も制限できない。**子は親の sandbox・承認・設定を継ぎ、ロールで効くのは `developer_instructions`・モデルと effort まわり・`features` と `skills` の無効化だけである（[role.rs](https://github.com/openai/codex/blob/d27764b82f7118f674371e6d6e76271d9d606edb/codex-rs/core/src/agent/role.rs)、2026-10-09 に確認。公式の subagents のページは `sandbox_mode` を書けると説明しており、ソースと食い違う）。効くキーの外は `tests/test_install.py` の `CodexAgentKeysTest` が落とす。書き換えないことは役の指示で頼んでいるだけである。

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
