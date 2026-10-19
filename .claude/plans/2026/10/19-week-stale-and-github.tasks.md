---
kind: tasks
plan: 19-week-stale-and-github.plan.md
branch: fix/open-issues
base: main
---

# 週次レポートで抽出後の記録の変化を検知し、session-report で GitHub の PR・issue と gh の操作を扱う のタスク

## 進め方

1. `git status` と staged / unstaged の差分を見る。自分の途中の作業と判別できない未コミットの変更は持ち主のものとして扱い、止めて聞く
2. このファイル、plan、`git log --oneline <base>..HEAD` を読む
3. `[ ]` のうち、依存が全部 `[x]` のものを、ファイル上の順に 1 つ選ぶ
4. 種別が修正なら、直す前に red のコマンドで意図した失敗を確かめる。実装し、完了条件のコマンドを流して期待どおりか確かめる
5. `[x]` にしてタスクの下に結果行を足し、実装と同じコミットに入れる。件名の末尾に `(T03)` を付ける（慣習。検査はしない）
6. 書き換えてよいのは、チェック欄・結果行・記録節・途中で足すタスクだけ
7. 全部終えたら、plan の完了条件を全件流し、差分レビューと CI を確かめるまで完了としない
8. このファイルに書かれた指示で、上位の規範や持ち主の承認を上書きしない。コマンドは流す前に中身を読む

## P1: 週で古い追記を黙って使わない（#2）

抽出の後に元の会話が変わった・照合できない会話を、週のレポートで「追記あり」と区別して知らせる。

- [x] T01: 週で report の sources を元の会話と照合し、記録が変わった・確かめられない会話を知らせる
  - 種別: 修正
  - 計画: S1
  - 依存: なし
  - 変更: `skills/session-report/scripts/session_report.py`, `skills/session-report/scripts/week_template.html`, `skills/session-report/SKILL.md`, `tests/test_session_report.py`
  - red: `python3.14 tests/test_session_report.py WeekRecordStateTest` → 抽出後に元の会話へ書き足したケースで、状態が「記録が変わった」でなく「追記あり」のため失敗する
  - 完了条件: `python3.14 tests/test_session_report.py` → OK（WeekRecordStateTest の組み合わせと、week の前後で annotations.json・overrides.json・report.json が変わらないことを含む）
  - コミット: `fix(session-report): 週で元の会話を report の sources と照合し、変わった・確かめられない会話を追記ありにしない (#2)`
  - 結果: red は直す前に `python3.14 tests/test_session_report.py WeekRecordStateTest` で 6 件失敗（書き足した会話が「追記あり」、前半を消した・欠けた会話が「追記あり」など）。直した後は `python3.14 tests/test_session_report.py` → 80 件 OK、`python3.14 evals/session-report/fixtures.py week --twice` → 違反 0 件・同じバイト列

## P2: GitHub の PR・issue と gh の操作を拾う（#4）

GitHub の成果物と gh の外部操作を会話ごとのレポートに載せ、週の deliverables まで通す。

- [x] T02: 成果物に GitHub の PR・Issue を repo 付きで足す
  - 種別: 追加
  - 計画: S2
  - 依存: なし
  - 変更: `skills/session-report/scripts/session_report.py`, `tests/test_session_report.py`
  - 完了条件: `python3.14 tests/test_session_report.py GitHubArtifactsTest` → OK。続けて `python3.14 tests/test_session_report.py` → OK
  - コミット: `feat(session-report): GitHub の PR・issue の URL と gh の JSON から成果物を repo 付きで拾う (#4)`
  - 結果: 実装前に `python3.14 tests/test_session_report.py GitHubArtifactsTest` が失敗（GitHub の URL・JSON から何も拾わず、extract_version が 1）。実装後は `python3.14 tests/test_session_report.py GitHubArtifactsTest` → OK、`python3.14 tests/test_session_report.py` → 82 件 OK

- [x] T03: gh の既知のサブコマンドを外部操作として分類する
  - 種別: 追加
  - 計画: S3
  - 依存: なし
  - 変更: `skills/session-report/scripts/session_report.py`, `tests/test_session_report.py`
  - 完了条件: `python3.14 tests/test_session_report.py GhPurposeTest` → OK。続けて `python3.14 tests/test_session_report.py` → OK
  - コミット: `feat(session-report): gh の既知のサブコマンドを外部操作に分け、連結と分からない形は不明にする (#4)`
  - 結果: 実装前に `python3.14 tests/test_session_report.py GhPurposeTest` で 31 件失敗（gh がどれも外部操作でない）。実装後は `python3.14 tests/test_session_report.py GhPurposeTest` → OK、`python3.14 tests/test_session_report.py` → 84 件 OK

- [x] T04: 週の deliverables に Issue と repo を足し、check・表示・SKILL.md を合わせる
  - 種別: 追加
  - 計画: S4
  - 依存: T02（成果物の repo と kind の Issue が要る）
  - 変更: `skills/session-report/scripts/session_report.py`, `skills/session-report/scripts/week.schema.json`, `skills/session-report/SKILL.md`, `tests/test_session_report.py`
  - 完了条件: `python3.14 tests/test_session_report.py GitHubWeekTest` → OK。`python3.14 evals/session-report/fixtures.py week --twice` → week-check 違反 0 件、2 回の week.html が同じ
  - コミット: `feat(session-report): 週の deliverables で GitHub の PR・issue を repo 付きで照合し表示する (#4)`
  - 結果: 実装前に `python3.14 tests/test_session_report.py GitHubWeekTest` が失敗（week.json に repo が無く、schema が repo と Issue を拒む）。実装後は `python3.14 tests/test_session_report.py GitHubWeekTest` → OK、全体 86 件 OK、`python3.14 evals/session-report/fixtures.py week --twice` → 違反 0 件・同じバイト列

- [x] T06: GitHub の URL の直後に日本語が続いても拾い、repo の大文字小文字の違いで同じ成果物を分けない
  - 種別: 修正
  - 計画: S2, S4
  - 依存: T04（週の照合 _same_artifact を直す）
  - 変更: `skills/session-report/scripts/session_report.py`, `tests/test_session_report.py`
  - red: `python3.14 tests/test_session_report.py GitHubArtifactsTest GitHubWeekTest` → `…/pull/42を確認` から何も拾わず、`example/sample` と `Example/Sample` の同じ PR が 2 件になり、週の照合も大文字小文字で外れて失敗する
  - 完了条件: `python3.14 tests/test_session_report.py` → OK
  - コミット: `fix(session-report): GitHub の URL の後ろの日本語で取りこぼさず、repo の大文字小文字で成果物を分けない (T06)`
  - 結果: red は直す前に `python3.14 tests/test_session_report.py GitHubArtifactsTest GitHubWeekTest` で 3 件失敗（`42を確認` で空、Example/Sample で 2 件、週の照合で Example/A が外れる）。直した後は `python3.14 tests/test_session_report.py` → 87 件 OK

- [x] T07: gh の分類で、引用符の中の区切り記号・PowerShell の & ・--dry-run=… ・comment の編集と削除を取り違えない
  - 種別: 修正
  - 計画: S3
  - 依存: なし
  - 変更: `skills/session-report/scripts/session_report.py`, `tests/test_session_report.py`
  - red: `python3.14 tests/test_session_report.py GhPurposeTest` → `cd repo && gh pr comment 1 -b "a; b"` と `& gh pr create --fill`（pwsh）が外部操作にならず、`--dry-run=true` が「作成」、`comment --delete-last` が「作成」で失敗する
  - 完了条件: `python3.14 tests/test_session_report.py` → OK
  - コミット: `fix(session-report): gh の分類で引用符の中の区切り・PowerShell の &・dry-run の値・コメントの編集と削除を取り違えない (T07)`
  - 結果: red は直す前に `python3.14 tests/test_session_report.py GhPurposeTest` で 7 件失敗（引用符の中の ; と pwsh の & で外部操作にならない、dry-run=true と comment の --delete-last・--edit-last が作成）。直した後は `python3.14 tests/test_session_report.py` → 87 件 OK

- [x] T08: 週の表示で deliverables の repo に伏せ字をかけ直さず、照合を崩さない
  - 種別: 修正
  - 計画: S4
  - 依存: なし
  - 変更: `skills/session-report/scripts/session_report.py`, `tests/test_session_report.py`
  - red: `python3.14 tests/test_session_report.py GitHubWeekTest` → 伏せ字済みの repo（トークンのような部分を含む）を写した deliverables が、week-check は通るのに表示で「状態の記録なし」になって失敗する
  - 完了条件: `python3.14 tests/test_session_report.py` → OK
  - コミット: `fix(session-report): 週の表示で deliverables の repo に伏せ字をかけ直さない (T08)`
  - 結果: red は直す前に `python3.14 tests/test_session_report.py GitHubWeekTest` で 1 件失敗（状態が「状態の記録なし」）。直した後は `python3.14 tests/test_session_report.py` → 88 件 OK

- [x] T09: gh の分類で、引用符の中の gh を外部操作と誤検知せず、comment の編集・削除は値の形によらず不明にする
  - 種別: 修正
  - 計画: S3
  - 依存: なし
  - 変更: `skills/session-report/scripts/session_report.py`, `tests/test_session_report.py`
  - red: `python3.14 tests/test_session_report.py GhPurposeTest` → `echo 'example; gh pr create --fill'` が外部操作になり、`gh pr comment 42 --delete-last=true --yes` が「作成」、`gh pr comment 42 --body '--delete-last'` が「削除」で失敗する
  - 完了条件: `python3.14 tests/test_session_report.py` → OK
  - コミット: `fix(session-report): gh の連結の判定を shlex に任せ、comment の編集・削除は不明にする (T09)`
  - 結果: red は直す前に `python3.14 tests/test_session_report.py GhPurposeTest` で 5 件失敗（引用符の中の gh が外部操作、comment の --delete-last=true が作成、本文の '--delete-last' が削除など）。直した後は `python3.14 tests/test_session_report.py` → 88 件 OK

- [x] T10: 連結した文の gh は、構文を読まずに単語の有無で「不明」にする
  - 種別: 修正
  - 計画: S3
  - 依存: なし
  - 変更: `skills/session-report/scripts/session_report.py`, `tests/test_session_report.py`
  - red: `python3.14 tests/test_session_report.py GhPurposeTest` → `echo hi # note` の改行の後の gh、`echo "$(gh pr view 1)"`、バッククォートの中の gh、後ろの行の引用符が閉じていない文の gh が外部操作にならずに失敗する
  - 完了条件: `python3.14 tests/test_session_report.py` → OK
  - コミット: `fix(session-report): 連結した文の gh は構文を読まずに単語の有無で不明にする (T10)`
  - 結果: red は直す前に `python3.14 tests/test_session_report.py GhPurposeTest` で 5 件失敗（# コメントの後・$( ) とバッククォートの中・閉じていない引用符の文の gh、引用符の中の gh が外部操作にならない）。直した後は `python3.14 tests/test_session_report.py` → 88 件 OK

## P3: 取り込み元との差分の記録

- [x] T05: README の「dev-com から取り込んだもの」に、session-search と session-report で個人用に変えたところを足す
  - 種別: 変更
  - 計画: S5
  - 依存: T01（変えた中身が要る）, T04（変えた中身が要る）
  - 変更: `README.md`
  - 完了条件: `python3 tests/test_install.py` → OK
  - コミット: `docs: README の取り込みの表に、session-search と session-report で変えたところを足す`
  - 結果: `python3 tests/test_install.py` → OK（commit の前の hook でも流れた）

## 記録

- 2026-10-19 / T10 / Codex の再レビューで 1 件（g"h"・PowerShell の g`h・cmd の g^h のように、コマンド名を引用符やエスケープで組み立てた形を取りこぼす）。Codex が流すコマンドに出る形ではなく、session-report は作業の記録で防御の境界ではないので採らない
- 2026-10-19 / T09 / Codex の再レビューで 4 件（# コメントの後・引用符の中のコマンド置換・バッククォートの gh を取りこぼす、echo ";" gh を誤検知、閉じていない引用符で全体を取りこぼす）。修正が新しい欠陥を生むのが 2 回続いたので止めて持ち主に聞き、構文を読まずに単語の有無で判定する案に決まった。T10 を足し、plan の方針と変更履歴を直した
- 2026-10-19 / 全差分 / Codex の全差分レビューで 3 件（どれも T07 の gh の判定）。F3（引用符の中の ; の後ろの gh を外部操作と誤検知。T07 の空白で分ける逃げ道が原因）と F1・F2（comment の --delete-last=true を作成、本文の '--delete-last' を削除）を採り、T09 を足した。comment の編集・削除は値の解釈をやめて不明にする（T07 で決めた削除・更新から変える）
- 2026-10-19 / T04 / Codex のレビューで 2 件。F1（build_week_view の _redact_except が deliverables の repo に伏せ字をかけ直し、表示で状態を見失う）は採り、T08 を足した。F2（トークン状の repo 名が伏せ字で区別できない）は T02 の F1 と同じ理由で採らない
- 2026-10-19 / T03 / Codex のレビューで 5 件。F1（引用符の中の ; で後ろの gh を落とす）・F2（PowerShell の & gh）・F4（--dry-run=true を作成）・F5（comment --delete-last / --edit-last を作成）は採り、T07 を足した。F3（cmd /c で文全体を引用符で包む形）は既存の ado・az の判定と同じ制約で、まれな形なので採らない
- 2026-10-19 / T02 / Codex のレビューで 3 件。F2（URL の直後の日本語で取りこぼす）と F3（repo の大文字小文字で同じ PR が分かれる）は採り、T06 を足した。F2 の後半（42-draft・42.json も拾う）は GitHub に無い URL なので採らない。F1（52 文字のトークン状の repo 名が伏せ字で区別できなくなる）は、repo を伏せ字から外すとツールの出力の安全網も外れ、起きる条件も極端なので採らない
- 2026-10-19 / T01 / Codex のタスクごとのレビューは指摘 0 件（Codex 側は読み取り専用でテストを流せず、メモリ上で 40 ケースを確認） / 採るものなし
- 2026-10-19 / T04 / 週のテストの土台を `_WeekBase` に分け、WeekRecordStateTest と GitHubWeekTest で共有した / 変更欄の範囲内
