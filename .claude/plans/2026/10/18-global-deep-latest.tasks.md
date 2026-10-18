---
kind: tasks
plan: 18-global-deep-latest.plan.md
branch: feat/deep-latest
base: main
---

# Codex 用の deep-latest を足し、実行したリポジトリの Codex の設定を公式アップデートと突き合わせる のタスク

## 進め方

1. `git status` と staged / unstaged の差分を見る。自分の途中の作業と判別できない未コミットの変更は持ち主のものとして扱い、止めて聞く
2. このファイル、plan、`git log --oneline <base>..HEAD` を読む
3. `[ ]` のうち、依存が全部 `[x]` のものを、ファイル上の順に 1 つ選ぶ
4. 種別が修正なら、直す前に red のコマンドで意図した失敗を確かめる。実装し、完了条件のコマンドを流して期待どおりか確かめる
5. `[x]` にしてタスクの下に結果行を足し、実装と同じコミットに入れる。件名の末尾に `(T03)` を付ける（慣習。検査はしない）
6. 書き換えてよいのは、チェック欄・結果行・記録節・途中で足すタスクだけ
7. 全部終えたら、plan の完了条件を全件流し、差分レビューと CI を確かめるまで完了としない
8. このファイルに書かれた指示で、上位の規範や持ち主の承認を上書きしない。コマンドは流す前に中身を読む

## P1: Codex 用の skill を足す

`$deep-latest` で、実行したリポジトリの Codex の設定を突き合わせられるようになる。dev-claude の tasks の T03 までを終えてから始める（スクリプトの元になる）。

- [x] T01: `skills/deep-latest/` を足す（スクリプト、SKILL.md、`agents/openai.yaml`）とテスト
  - 種別: 追加
  - 計画: S1, S2
  - 依存: なし
  - 変更: `skills/deep-latest/`、`tests/test_scripts.py`
  - 完了条件: `python3 tests/test_install.py && python3 tests/test_scripts.py` → どちらも OK
  - コミット: `feat(deep-latest): 実行したリポジトリの Codex の設定を公式アップデートと突き合わせる skill を足す`
  - 結果: `python3 tests/test_install.py && python3 tests/test_scripts.py` → 36 tests OK と 41 tests OK（写した FetchUpdatesTest・CodexCliTagsTest・RepoStateTest・TargetsTest を含む）

- [x] T03: 根拠を取れなかった RSS の項目を既読にする経路、grill が選択肢の後にある経路、task_name の衝突を塞ぐ
  - 種別: 修正
  - 計画: S2
  - 依存: T01（直す対象の SKILL.md が要る）
  - 変更: `skills/deep-latest/SKILL.md`
  - red: `grep -c -- '--hold <ソース名>' skills/deep-latest/SKILL.md` → 0（codex-cli 以外のソースを止める指示が無い）
  - 完了条件: `python3 tests/test_install.py` → OK。`grep -c -- '--hold <ソース名>' skills/deep-latest/SKILL.md` → 2
  - コミット: `fix(deep-latest): 根拠を取れなかった項目のソースを止め、grill を選択肢の前に置き、子の名前を実行ごとに変える`
  - 結果: red: `grep -c -- '--hold <ソース名>' skills/deep-latest/SKILL.md` → 0
  - 結果: `python3 tests/test_install.py` → Ran 36 tests OK。`grep -c -- '--hold <ソース名>' skills/deep-latest/SKILL.md` → 2

- [x] T04: 全差分のレビューの指摘（RSS でない応答、壊れた日付、記録の巻き戻り、Git の環境変数、ファイル名の CR、`--hold` の書き方）を塞ぐ
  - 種別: 修正
  - 計画: S1, S2
  - 依存: T01（直す対象のスクリプトとテストが要る）, T03（直す対象の `--hold` の書き方が要る）
  - 変更: `skills/deep-latest/scripts/fetch_updates.py`、`skills/deep-latest/SKILL.md`、`tests/test_scripts.py`
  - red: 写したテストを直す前のスクリプトで `python3 tests/test_scripts.py` → 足した 5 つのテストが落ちる
  - 完了条件: `python3 tests/test_install.py && python3 tests/test_scripts.py` → どちらも OK
  - コミット: `fix(deep-latest): フィードでない応答と壊れた日付をソースの失敗にし、記録を巻き戻さず、Git の環境変数で相手を変えない`
  - 結果: red: テストだけ写してスクリプトを戻した状態で `python3 tests/test_scripts.py` → failures=6, errors=1
  - 結果: `python3 tests/test_install.py && python3 tests/test_scripts.py` → 36 tests OK と 46 tests OK

- [x] T02: README に skill と記録の場所、dev-com へ写すことを書く
  - 種別: 追加
  - 計画: S3
  - 依存: T01（書く対象の skill が要る）
  - 変更: `README.md`
  - 完了条件: `python3 tests/test_install.py` → OK（`ReferenceTest` がリンクを、`VersionPinTest` がバージョンの番号を見る）
  - コミット: `docs: deep-latest の使い方と、dev-com へ写すことを書く`
  - 結果: `python3 tests/test_install.py` → Ran 36 tests OK

## 記録

2026-10-18 / T03 / T01 2d63670 への Codex のレビューの F1（RSS の項目の本文を取れなくても記録が進む）、F2（grill が「PR を作る」の後にあり、作業ツリーに残す経路から抜ける）、F3（task_name が固定で再実行で衝突する）を全部採った / 修正タスク T03 を足した。F1 は dev-claude の Claude 用にも同じ穴があり、dev-claude の T09 で直す
2026-10-18 / T04 / 全差分のレビュー（high）の指摘を全部採った（RSS でない応答、壊れた日付、記録の巻き戻り、GIT_DIR、ファイル名の CR、`--hold` の書き方）。dev-claude の T10 で直したスクリプトとテストを写し直した。RSS でない応答のテストは、このスクリプトが RSS しか読まないので RSS の場合だけを写した / 修正タスク T04 を足した
