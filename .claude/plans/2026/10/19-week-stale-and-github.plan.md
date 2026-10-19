---
kind: plan
status: approved
codex_session: 01a151e8-00f8-7863-aac8-b992b1d16efe
codex_rounds: 2
approved_at: 2026-10-19
---

# 週次レポートで抽出後の記録の変化を検知し、session-report で GitHub の PR・issue と gh の操作を扱う

## 要点

- #2: 週（`build_week`）で、保存済みの report.json の `sources`（展開後の sha256・size）を今の元ファイルと照合する。違えば「記録が変わった」、照合できなければ新しい状態「記録を確かめられない」にして、警告なしの「追記あり」にしない
- #4: 成果物に GitHub の PR・Issue を足す。kind・repo・番号は URL から取る（stdout の URL と、gh の JSON の `url`）。鍵は (kind, repo, 番号)
- #4: gh の既知のサブコマンドを外部操作として分類する。`gh api` は読み取りの引数だけのときに「参照」、連結した文と分からない形は「不明」
- #4: 週の deliverables に `repo` と kind `Issue` を足し、check・表示・week-input・SKILL.md を合わせる。EXTRACT_VERSION を 2 に上げる
- 変えないもの: annotations.json・overrides.json・report.json の中身（週は読むだけ）、ADO の成果物の形と表示、週の会話の選び方（#7）、保存済み report の移行はしない

## 持ち主の決定

- issue #2・#4 の「採る案」で進める。見送る案（週ごとに追記をモデルで作り直す／コマンド名の create や #番号だけから推測する）は採らない
- #2〜#6 を 1 本の PR にまとめる（ブランチ fix/open-issues。#3・#5・#6 はこの計画の前に実装済み）
- ADO 用リポジトリ（dev-com）への実行時依存や共有コアは足さない

## 目的

- 抽出の後に元の会話へ書き足された週で、`week` の状態が「記録が変わった」になり、week-input と week.html の「追記あり以外」の一覧に出る
- `gh pr create` の出力の URL や `gh pr view --json` の結果から PR・Issue が成果物に入り、repo 付きで週の deliverables に載せて week-check と week-render が通る

## 対象外

- 週の会話の選び方（#7 の調査で扱う）
- github.com 以外のホスト（GitHub Enterprise）
- GitHub の Issue 番号を Work Item の候補へ足すこと（今は発言の #番号から出ている。SKILL.md:92）
- 保存済み report.json の自動の再抽出・移行。再抽出すると digest が変わり、追記は既存どおり「記録が変わった」になる
- evals/session-report の fixtures と gold への会話の追加（gold は追記を書くモデルの評価用の正解で、足すと既存の比較が全部変わる。検証は tests に置く）

## 前提

- `report["sources"]` は読んだファイルごとに {path, size, sha256, bytes}。sha256・size は展開後（read_rollout_bytes の結果）の値（session_report.py:457）。revert の前半はファイル全体の値に直してある（:474）
- 前半を読めなかった report は、前半を sources に入れずに `coverage.prefix_missing` を true にする（:470、:615）
- sources の path は伏せ字の対象（ID_KEYS に無い、:549・:563）。sha256 は対象外
- `_session_state(tid)` は report.json と annotations.json の digest しか見ず、`build_week` は元の会話のパスを渡していない（:2006、:2046）
- 週の check は「追記あり」と「記録が変わった」の会話をタスク必須にしている（:2149）
- 成果物は ADO の JSON と URL だけを拾い、鍵は (kind, 番号)（:1055、:1126）。一覧の JSON も要素ごとに拾う（:1062）
- 外部操作の分類は ado.ps1 と az だけ。連結した文は分類が付いたときだけ「不明」にする（:1019〜:1023）ので、先頭が分類外の連結は外部操作として落ちる
- digest は report 全体（extract_version を含む）の sha256（:1143）
- gh 2.102.0 で実測（2026-10-19、読み取りのみ）: `gh pr view 12 --json number,title,state,url` → `{"number":12,"state":"MERGED","title":"…","url":"https://github.com/iroha924/dev-codex/pull/12"}`。issue は url が `/issues/<n>`。`gh pr list --json number,url` は要素ごとに url がある list。`gh pr create --help`: 成功すると作った PR の URL を出す。`--dry-run` は作らずに詳細を出す（git の push はありうる）。`gh api --help`: `-f/--raw-field`・`-F/--field` を付けると既定の方法が POST になる

## 方針

### #2 記録の照合

- `week_sessions` は、選んだファイルの展開後の中身の sha256 と size も返す（既に読んでいるので読み直さない）
- 新しい関数 `_record_state(report, sha, size)` → "同じ" / "変わった" / "確かめられない"
  - `coverage.prefix_missing` が true、または sources が無い・形が違う → 確かめられない
  - sources の最後（選んだファイル）を、週で選んだファイルの sha256・size と比べる。.jsonl が .jsonl.zst に圧縮されても中身が同じなら「同じ」
  - それより前（revert の前半）は、保存されたパス、無ければ `<パス>.zst` を read_rollout_bytes で読み、全体の sha256・size と比べる。読めなければ「確かめられない」
- `_session_state` の判定の順序（上から最初に当たったもの）
  1. report.json が無い → 未抽出
  2. annotations.json が無い・JSON でない・digest 以外の違反がある → 追記なし（記録の照合はしない）
  3. 記録が「変わった」→ 記録が変わった（追記は古いまま材料に入れる）
  4. 記録が「確かめられない」→ 記録を確かめられない（追記は古いかもしれないまま入れる）
  5. 違反が digest だけ → 記録が変わった
  6. それ以外 → 追記あり
- 週の check がタスクに入れることを求めるのは「追記あり」「記録が変わった」「記録を確かめられない」
- week.html の一覧（week_template.html:302）の文言を、追記が無い・記録が変わった・記録を確かめられない会話を含む形に直す。SKILL.md:90 に新しい状態を足す
- annotations.json・overrides.json・report.json は読むだけで書かない

### #4 GitHub の成果物

- 鍵を (kind, repo, 番号) にする。`"repo": "owner/name"` は GitHub の成果物にだけ置き、ADO の成果物の形は変えない（鍵と照合では repo が無いものを null として扱う）
- kind: GitHub の PR は "PR"、issue は "Issue"（新規）。ADO は今のまま
- 拾うもの
  - URL: `https://github.com/<owner>/<repo>/(pull|issues)/<番号>` を出力全体から拾う（行の位置に頼らない）。後ろの `/files`・`#…` などは無視
  - gh の JSON: dict と list の要素のうち、`url` が上の形のもの。kind・repo・番号は URL から、title と state を JSON から取る。`number` だけで `url` の無いものは拾わない
- 表示のラベルは、成果物タブ（:1859）・タイムライン（:1696）・week-input（:2074）・週のラベル（:2202）の 4 か所で、GitHub なら `owner/name#42`、ADO は今のまま

### #4 gh の操作の分類（`_gh_purpose(words)`）

- 連結した文（既存の `_COMPOUND` に当たるもの）は、文のどこかに単語の `gh`（`gh.exe` を含む）があれば external=true・目的「不明」。下の除外より先に判定する。シェルの構文（引用符・コメント・コマンド置換）は解釈しないので、`echo 'gh …'` のような文字列も外部操作（不明）に数える
- `gh` の直後の 2 単語（group と sub）がどちらもフラグでないときだけ読む。それ以外の gh は「不明」
- pr: create→作成（`--dry-run` があれば不明）、comment・review→作成、edit・ready・merge・close・reopen→更新、view・list・status・diff・checks→参照、checkout→外部操作にしない
- issue: create・comment→作成、edit・close・reopen・transfer・pin・unpin・lock・unlock→更新、delete→削除、view・list・status→参照
- run・workflow・repo・release・label・search: view・list・watch・download→参照、それ以外→不明
- api: 認める引数は、位置引数の endpoint、`-H/--header`、`-q/--jq`、`-t/--template`、`--paginate`、`--slurp`、`-i/--include`、`--silent`、`--cache`、`--hostname`、`-X/--method GET`（`=` で結合した形も同じに読む）。これだけなら参照、一覧の外が 1 つでもあれば不明
- auth・config・alias・extension・help・completion と `gh --version` は外部操作にしない
- 上の表に無い group の gh は、外部操作として「不明」

### #4 週

- week.schema.json の deliverables に kind の値 "Issue" と、任意の `repo`（string|null）を足す。repo が任意なのは ADO のため
- week.json の sessions[].artifacts に repo を写す（GitHub のものだけ）
- check の照合は kind・id・repo（無ければ null）の 3 つの完全一致。合わなければ「GitHub の成果物は repo（owner/name）も写す」と案内する
- SKILL.md:94 の deliverables の説明に Issue と repo を足す
- EXTRACT_VERSION を "2" に上げる

## 採った案と棄却した案

- 採用: sources の展開後の sha256・size で照合。棄却: mtime で照合（コピー・圧縮で変わり、中身が同じでも違うと出る）
- 採用: 照合できない場合を新しい状態にする。棄却: 「記録が変わった」にまとめる（再抽出で直るのかが分からなくなる）
- 採用: kind・repo・番号を URL から取る。棄却: gh の JSON の number とコマンド名から推測（issue #4 の見送る案）
- 採用: repo を GitHub の成果物にだけ置く。棄却: 全成果物に repo: null を足す（ADO の report の形と digest を不要に変える）
- 採用: `gh api` は読み取りの引数の一覧で判定。棄却: `-X` が無ければ参照（`-f`・`-F`・`--raw-field`・`--field` で POST になる）
- 採用: deliverables の照合は kind・id・repo の完全一致。棄却: 候補が複数あるときだけ repo を求める（照合が 2 通りになる）
- 採用: EXTRACT_VERSION を 2 に上げる。棄却: 据え置き（抽出の結果が変わったことを report から読めない）
- 採用: GitHub の週の検証を tests に置く。棄却: fixtures と gold に会話を足す（モデルの評価用の正解が全部変わる）

## 手順

- S1: #2 の照合（week_sessions・_record_state・_session_state・週の check・week.html の文言・SKILL.md:90）
- S2: #4 の成果物（URL と gh の JSON、鍵の repo、kind の Issue、会話ごとの表示の 2 か所、EXTRACT_VERSION）
- S3: #4 の gh の操作の分類
- S4: #4 の週（schema・week.json・check・week-input・週のラベル・SKILL.md:94）と、GitHub の会話を通す週のテスト
- S5: README の「dev-com から取り込んだもの」の表（README.md:159・:160）に、session-search（#3 の読み取り専用の接続）と session-report（#2・#4）で個人用に変えたところを足す

## 完了条件

- A1: `python3.14 tests/test_session_report.py` → OK
- A2: `python3.14 evals/session-report/fixtures.py week --twice` → week-check 違反 0 件、2 回の week.html が同じ
- A3: `python3.14 tests/test_session_report.py WeekRecordStateTest` → OK。追記なし / 不正な追記 / digest だけの違反 / 正常な追記 と、記録の 同じ / 書き足し / 圧縮だけ / 前半を消す / 抽出時から prefix_missing の組み合わせが方針の順序どおりの状態になり、「追記あり」「記録が変わった」「記録を確かめられない」の会話をタスクから外すと week-check が落ちる
- A4: `python3.14 tests/test_session_report.py WeekRecordStateTest.test_week_does_not_write_saved_files` → OK。annotations.json・overrides.json・report.json の中身と mtime が week の前後で同じ
- A5: `python3.14 tests/test_session_report.py GitHubArtifactsTest` → OK。GitHub の PR の URL・Issue の URL・gh の JSON（dict と list）から (kind, repo, 番号) を返し、別 repo の同じ番号・ADO の同じ番号を別に数え、url の無い JSON を拾わない
- A6: `python3.14 tests/test_session_report.py GhPurposeTest` → OK。方針の gh の表の各行（`gh api` の `-f`・`--raw-field`・`-X POST`・`-X GET`、`gh pr create --dry-run`、`gh auth status && gh pr create`、`cd x && gh pr view`、`gh auth status`、`gh pr checkout`）が方針どおりの外部操作と目的になる
- A7: `python3 tests/test_install.py` → OK
- A8: `python3.14 tests/test_session_report.py GitHubWeekTest` → OK。GitHub の PR・Issue を含む会話を extract → week → week-check → week-render まで通し、別 repo の同番号・誤った repo・ADO との同番号・状態の取り違えを week-check が見分ける
- A9: `gh pr checks <PR の番号>` → 全ジョブが pass

## リスク

- 週を流すたびに revert の前半のファイルを読み直す → 前半があるのは revert した会話だけ。遅ければ前半の照合を size から先に比べる
- deliverables に repo を足すと、Codex が書く week-annotations の形が変わる → repo は任意にし、ADO だけの古い week-annotations はそのまま通る。GitHub の deliverables は check の文言で repo を案内する
- 再抽出で EXTRACT_VERSION が変わり、GitHub の操作が無い会話でも追記が「記録が変わった」になる → 再抽出は持ち主が明示して流すもので、既存の再抽出と同じ扱い。PR 本文に書く

## 未解決

なし

## 変更履歴
2026-10-19 / 連結した文の gh を「各部分の先頭の単語」から「文のどこかの単語」に変えた / 先頭を見る判定は、引用符・コメント・コマンド置換で取りこぼしと誤検知を直すたびに別の穴が開き、修正が新しい欠陥を生むのが 2 回続いた（T07・T09）。取りこぼしを無くし、誤検知は「不明」に数える / 持ち主が選んだ（Go 済み）
