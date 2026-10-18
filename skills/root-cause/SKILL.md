---
name: root-cause
description: git bisect で、不具合や CI の失敗を持ち込んだコミットを特定する。共有の作業ツリーで走らせると並行の作業が壊れるので、使い捨ての worktree で回す手順と、good / bad を誤判定しないための準備を持つ。「いつから壊れたか分からない」「どのコミットで落ちるようになったか」を調べるとき、bisect を始める前に読む。再現やログの追加だけで原因が分かる調査には使わない。
metadata:
  short-description: git bisect で原因のコミットを特定する
---

# root-cause

## bisect は共有の作業ツリーで走らせない

HEAD が過去のコミットへ動くので、**並行に走っている他の作業（エディタ、別の Codex）が別のバージョンのコードを読む。**
一時ディレクトリに worktree を作り、その中で回す。

**以下の `/tmp/bisect-1` は、最初に決めた実際のパスに置き換えて、どのコマンドにもそのまま書く。**コマンドごとに新しいシェルで走るので、変数に入れても次のコマンドには残らない。
判定のスクリプトと差分のファイルは、worktree の外の同じ場所に `/tmp/bisect-1.judge.sh`、`/tmp/bisect-1.patch` の名前で置く。

```bash
git worktree add --detach /tmp/bisect-1 HEAD
git -C /tmp/bisect-1 bisect start <bad のコミット> <good のコミット>
git -C /tmp/bisect-1 bisect run bash /tmp/bisect-1.judge.sh
git -C /tmp/bisect-1 bisect log
git -C /tmp/bisect-1 bisect reset
git worktree remove --force /tmp/bisect-1
```

使い捨てなので、ログや持ち込んだ差分で汚れていても `--force` で消してよい。**消す前に、報告に要る観測（`bisect log`、判定の出力）を取り終えておく。**

## 判定はスクリプトに書く

- 終了コードの意味: 0 は good、1〜127（125 を除く）は bad、**125 は「このコミットは判定できない」で飛ばされる**、128 以上は bisect そのものが止まる。
- **判定に使うコマンドが見つからないときは、128 で止める。**シェルはコマンドが無いと 127 を返し、bisect はそれを bad と読む。全部のコミットが bad になり、誤った結果を返す。

```bash
# /tmp/bisect-1.judge.sh の例: テストが通れば good、落ちれば bad
command -v python3 >/dev/null || exit 128
python3 -m pytest tests/test_retry.py -q
```

## good / bad を誤判定しない

- worktree には**追跡されていないファイルが無い**（仮想環境、`node_modules`、`.env`）。判定の前に用意する。
- **最初の good と bad の 2 点で、症状そのもので通る・落ちることを確かめてから進める。**環境の理由で落ちるコミットを bad と判定すると、無関係なコミットを原因として返すことになる。
  worktree の中へ移ってから流す。`git -C` は呼び出した側の場所を変えないので、そのまま流すと元の作業ツリーを判定してしまう。
  ```bash
  git -C /tmp/bisect-1 checkout --detach <コミット>
  (cd /tmp/bisect-1 && bash /tmp/bisect-1.judge.sh; echo "exit=$?")
  ```
  `bisect start` の前に確かめる。

## 未コミットの変更で起きる失敗を探すとき

差分を**各コミットで当て、判定の後に戻す。**一度だけ当てたままにすると、次のコミットへの checkout が「ローカルの変更が上書きされる」で止まる（[git-bisect の公式の説明](https://git-scm.com/docs/git-bisect#_bisect_run)も、試すたびに当てて戻す形を示している）。

1. 差分をファイルに書く。
   ```bash
   git diff HEAD --binary --output=/tmp/bisect-1.patch
   ```
   追跡されていない新しいファイルは差分に入らない。判定のスクリプトの中で、当てる前に worktree へ写し、戻すときに消す。
2. 判定のスクリプトで、当てる → 判定する → 戻す、の順にする。当てられないコミットは 125 で飛ばす。
   ```bash
   # /tmp/bisect-1.judge.sh
   command -v python3 >/dev/null || exit 128
   patch=/tmp/bisect-1.patch
   git apply "$patch" || exit 125
   python3 -m pytest tests/test_retry.py -q
   code=$?
   git apply -R "$patch"
   [ "$code" -eq 0 ] && exit 0 || exit 1
   ```
   戻すのに `git clean` を使わない。用意した仮想環境や `.env` まで消える。

## 報告する

原因のコミット（SHA、件名、作者、日付）、判定に使ったスクリプトの中身、最初の good と bad で確かめた結果、飛ばしたコミット（125）があればその SHA を書く。
