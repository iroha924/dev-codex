---
name: root-cause
description: git bisect で原因のコミットを特定する。共有の作業ツリーで走らせると並列の作業が壊れるので、使い捨ての worktree で回す手順と、good / bad を誤判定しないための準備を持つ。bisect を始める前に読む。再現やログ追加だけで原因が分かる調査には使わない。
---

# bisect は共有の作業ツリーで走らせない

HEAD が過去のコミットへ動くので、**並列に走っている他の作業が別のバージョンのコードを読む。**

```bash
git worktree add --detach <一時ディレクトリ> HEAD
# その中で bisect する
git bisect reset
git worktree remove --force <一時ディレクトリ>
```

使い捨ての worktree なので、ログや持ち込んだ差分で汚れていても `--force` で消してよい。
**消す前に、報告に要る観測を取り終えておく。**

## good / bad を誤判定しない

- worktree には**追跡外のファイルが無い**（依存、`.env`）。判定コマンドの前に準備する
- 未コミットの変更で起きる失敗なら、`git diff HEAD --binary | git -C <一時ディレクトリ> apply` で
  差分を持ち込み、追跡外の新規ファイルも写す
- **最初の good と bad の 2 点で、症状そのもので通る・落ちることを確かめてから進める。**
  環境の理由で落ちるコミットを bad と判定すると、無関係なコミットを原因として返すことになる
