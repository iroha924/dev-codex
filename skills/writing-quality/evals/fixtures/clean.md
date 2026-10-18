## 変更内容

`resolveBase` が remote-tracking ref を候補に入れていなかったため、`origin/HEAD` が
`origin/develop` へ解決できていてもローカルに `develop` が無いと `master` へ落ちていた。
候補の解決順に remote-tracking ref を足した。

## 確認したこと

`develop` をローカルから消した状態で `git symbolic-ref origin/HEAD` が `origin/develop` を
返すリポジトリで実行し、base が `origin/develop` に解決されることを確認した。
修正前は `master` になり、diff が 400 ファイルに膨らんでいた。

## 影響範囲

base の解決だけを変えている。既にローカルへ `develop` がある環境では従来と同じ結果になる。
