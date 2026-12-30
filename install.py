#!/usr/bin/env python3
"""Codex の設定を ~/.codex と ~/.agents へデプロイする。

新しい PC では clone 後にこれを 1 回叩けばよい。何度実行しても安全。

AGENTS.md と skills は symlink にし、agent 定義は実ファイルでデプロイする。Codex は symlink の
agent 定義を拒否する。デプロイした agent 定義は生成物であって編集元ではない。~/.codex 側を
編集しても git に入らず、次のデプロイで消える。manifest の hash で検出して停止する。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent
HOME = Path.home()
CODEX_DST = HOME / ".codex"
CODEX_AGENT_SRC = REPO / "agents"
CODEX_AGENT_DST = CODEX_DST / "agents"
CODEX_AGENT_MANIFEST = CODEX_DST / ".dev-codex-agents-manifest.json"
AGENTS_SKILL_DST = HOME / ".agents" / "skills"
# 配る先に元からあった、このリポジトリのものでないものの退避先。配る先と同じディレクトリに
# 置くと、スキルのディレクトリとしてホストに読まれうるので分ける。
BACKUP_ROOT = HOME / ".dev-codex-backup"
# 1 回の実行で使う退避先。最初の退避で作る。
backup_run_dir: Path | None = None


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(HOME))
    except ValueError:
        return str(path)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ours(path: Path) -> bool:
    """symlink の参照先がこのリポジトリの中か。文字列の包含で見ると、名前の始まりが同じ別の clone も当たる。"""
    target = Path(os.readlink(path))
    if not target.is_absolute():
        target = path.parent / target
    target = Path(os.path.normpath(target))
    return target == REPO or REPO in target.parents


def backup(path: Path) -> None:
    """path を BACKUP_ROOT の下へ移す。symlink はリンクそのものを移し、参照先には触らない。"""
    global backup_run_dir
    if backup_run_dir is None:
        stamp = f"{datetime.now():%Y%m%d-%H%M%S}"
        candidate, n = BACKUP_ROOT / stamp, 1
        while True:
            try:
                candidate.mkdir(parents=True)
                break
            except FileExistsError:
                n += 1
                candidate = BACKUP_ROOT / f"{stamp}-{n}"
        backup_run_dir = candidate
    try:
        relative = path.relative_to(HOME)
    except ValueError:
        relative = Path(*path.parts[1:])
    destination, n = backup_run_dir / relative, 1
    while destination.exists() or destination.is_symlink():
        n += 1
        destination = backup_run_dir / f"{relative}-{n}"
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(path), str(destination))
    print(f"  退避 : {rel(path)} -> {destination}")


def link(src: Path, dst: Path) -> None:
    """dst -> src の symlink を張る。このリポジトリを指す既存のリンクは張り直し、それ以外は退避する。"""
    if dst.is_symlink():
        if dst.readlink() == src:
            return
        if ours(dst):
            dst.unlink()
        else:
            backup(dst)
    elif dst.exists():
        backup(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.symlink_to(src)
    print(f"  link : {rel(dst)}")


def load_codex_manifest(manifest: Path) -> dict[str, str]:
    if not manifest.is_file():
        return {}
    try:
        deployed = json.loads(manifest.read_text()).get("deployed", {})
    except (json.JSONDecodeError, OSError):
        return {}
    if not isinstance(deployed, dict):
        raise SystemExit(f"Codex agent manifest の形式が不正: {manifest}")
    for name, recorded in deployed.items():
        valid_name = (
            isinstance(name, str)
            and Path(name).name == name
            and "/" not in name
            and "\\" not in name
            and name.endswith(".toml")
        )
        valid_digest = isinstance(recorded, str) and re.fullmatch(r"[0-9a-f]{64}", recorded)
        if not valid_name or not valid_digest:
            raise SystemExit(f"Codex agent manifest の項目が不正: {name!r}")
    return deployed


def materialize_codex_agents(force: bool) -> None:
    """Codex の agent 定義を実ファイルでデプロイする。"""
    CODEX_AGENT_DST.mkdir(parents=True, exist_ok=True)
    previous = load_codex_manifest(CODEX_AGENT_MANIFEST)
    sources = {path.name: path for path in CODEX_AGENT_SRC.glob("*.toml")}

    edited = []
    for name, recorded in previous.items():
        destination = CODEX_AGENT_DST / name
        if destination.is_file() and not destination.is_symlink():
            if digest(destination) != recorded:
                edited.append(name)
    if edited and not force:
        print("Codex agent のデプロイ先が編集されている。上書きすると失われるので中止した:", file=sys.stderr)
        for name in edited:
            print(f"  {rel(CODEX_AGENT_DST / name)}", file=sys.stderr)
        print(
            "\n編集元は "
            f"{rel(CODEX_AGENT_SRC)} 側にある。編集をそちらへ移してから再実行するか、"
            "捨ててよいなら --force を付ける。",
            file=sys.stderr,
        )
        raise SystemExit(1)

    # 配布元から消えたものは、自分が置いた実ファイルか、このリポジトリを指すリンクだけ消す。
    # 記録の後で外へのリンクに置き換わったものは残し、次の manifest から外す。
    for name in sorted(previous.keys() - sources.keys()):
        destination = CODEX_AGENT_DST / name
        if destination.is_symlink() and not ours(destination):
            continue
        if destination.is_symlink() or destination.exists():
            destination.unlink()
            print(f"  削除 : {rel(destination)}（編集元から消えている）")

    deployed: dict[str, str] = {}
    for name, source in sorted(sources.items()):
        destination = CODEX_AGENT_DST / name
        if destination.is_symlink():
            if ours(destination):
                destination.unlink()
            else:
                backup(destination)
        elif destination.exists() and name not in previous and digest(destination) != digest(source):
            backup(destination)
        shutil.copyfile(source, destination)
        deployed[name] = digest(destination)

    CODEX_AGENT_MANIFEST.write_text(
        json.dumps({"deployed": deployed}, ensure_ascii=False, indent=2) + "\n"
    )
    print(f"  デプロイ : {rel(CODEX_AGENT_DST)}/ （{len(deployed)} 件）")


def install_git_hooks() -> None:
    """core.hooksPath をリポジトリ内へ向け、pull/checkout 後に再デプロイさせる。

    .git/hooks は git 管理外なので clone 直後には存在しない。core.hooksPath を
    install.py 自身が設定することで、この 1 回を bootstrap にする。

    pre-commit だけはデプロイではなく検査を走らせる。post-* は commit の後なので、
    不変条件が消えた規範をそのままデプロイしてしまう。止められる位置はここだけである。
    """
    hooks_dir = REPO / "githooks"
    # 会社や他のツールが置いた core.hooksPath（global を含む）は変えない。変えると、その hook が止まる。
    current = subprocess.run(
        ["git", "-C", str(REPO), "config", "--get", "core.hooksPath"], capture_output=True, text=True
    ).stdout.strip()
    if current not in ("", "githooks", str(hooks_dir)):
        print(f"  hooks: core.hooksPath が {current} なので入れない（pull/commit 後の再デプロイと commit 前の検査は走らない）")
        return
    hooks_dir.mkdir(exist_ok=True)

    # post-checkout は第3引数が 1（branch 切替）のときだけ走らせる。
    # ファイル単位の checkout で毎回デプロイすると無駄が多い。
    # linked worktree では配らない。bisect の worktree で、切り出したコミットの設定が
    # 全体へ配られ、worktree を消すとリンクが壊れる。
    in_main_worktree = (
        '[ "$(git rev-parse --path-format=absolute --git-dir)" = '
        '"$(git rev-parse --path-format=absolute --git-common-dir)" ] || exit 0\n'
    )
    bodies = {
        "post-merge": "",
        "post-rewrite": "",
        "post-commit": "",
        "post-checkout": '[ "${3:-0}" = "1" ] || exit 0\n',
    }
    for name, guard in bodies.items():
        hook = hooks_dir / name
        hook.write_text(
            "#!/usr/bin/env bash\n"
            "# install.py が生成。設定を配り直す（実ファイルの再生成と、symlink の作成と片付け）。\n"
            "set -euo pipefail\n"
            f"{in_main_worktree}{guard}"
            'exec python3 "$(git rev-parse --show-toplevel)/install.py" --deploy-only\n'
        )
        hook.chmod(0o755)

    pre_commit = hooks_dir / "pre-commit"
    pre_commit.write_text(
        "#!/usr/bin/env bash\n"
        "# install.py が生成。規範の不変条件・常時ロード量・参照の実在を commit の前に見る。\n"
        "# 作業ツリーではなく index を書き出して検査する。作業ツリーを見ると、stage だけ壊して\n"
        "# 作業ツリーを戻した commit が通る。\n"
        "set -euo pipefail\n"
        'tmp="$(mktemp -d)"\n'
        'trap \'rm -rf "$tmp"\' EXIT\n'
        'git checkout-index -a --prefix="$tmp/"\n'
        'python3 "$tmp/tests/test_install.py"\n'
        'python3 "$tmp/tests/test_scripts.py"\n'
    )
    pre_commit.chmod(0o755)

    # 絶対パスにする。相対だと linked worktree では切り出したコミットの githooks/ が走り、
    # 上の判定を持たない過去の hook が配ってしまう。clone を動かしたら --unset して流し直す。
    subprocess.run(
        ["git", "-C", str(REPO), "config", "core.hooksPath", str(hooks_dir)],
        check=True,
    )
    print(f"  hooks: core.hooksPath -> {hooks_dir}（pull/checkout/commit 後に再デプロイ）")


def deploy(force: bool) -> None:
    """git hook を除くデプロイの全部。--deploy-only と通常の実行が同じ判定で動く。"""
    if not CODEX_DST.is_dir():
        raise SystemExit("~/.codex が無い。Codex を一度起動してから流す。")
    # Codex が読むのは ~/.agents/skills であって $CODEX_HOME/skills ではない。
    # 公式に「follows the symlink target」と明記されているので symlink で足りる。
    # <https://learn.chatgpt.com/docs/build-skills>
    # ディレクトリごとではなくスキル個別に張る。Skills CLI（npx skills）で入れた外部スキルが同居する。
    print(f"リンク先: {REPO}")
    AGENTS_SKILL_DST.mkdir(parents=True, exist_ok=True)
    for skill in sorted(p for p in (REPO / "skills").iterdir() if p.is_dir()):
        dest = AGENTS_SKILL_DST / skill.name
        if (skill / "SKILL.md").is_file():
            link(skill, dest)
        elif dest.is_symlink() and dest.readlink() == skill:
            # __pycache__ が残ると、削除したスキルのリンクも切れない。
            dest.unlink()
            print(f"  削除 : {rel(dest)} (SKILL.md が存在しない)")

    # config.toml は配らない — Codex 自身が marketplaces の last_updated などを
    # 書き換えるので、symlink にすると git が常に汚れる。
    link(REPO / "AGENTS.md", CODEX_DST / "AGENTS.md")
    materialize_codex_agents(force)
    prune_broken_links()


def prune_broken_links() -> None:
    """リポジトリから消えたものを指す壊れた symlink を掃除する。

    git は ~/.codex を触らないので、リポジトリ側でファイルを消しても矢印だけが残る。
    リンク先が REPO 配下のものだけを対象にする（外部インストールを巻き込まないため）。
    """
    for parent in (AGENTS_SKILL_DST, CODEX_DST, CODEX_AGENT_DST):
        if not parent.is_dir():
            continue
        for entry in parent.iterdir():
            if not entry.is_symlink() or entry.exists():
                continue
            if ours(entry):
                entry.unlink()
                print(f"  削除 : {rel(entry)} (リンク先が存在しない)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--deploy-only",
        action="store_true",
        help="git hook の導入を除くデプロイを行う（git hook から呼ばれる）",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="デプロイ先のローカル編集を捨てて上書きする",
    )
    args = parser.parse_args()

    # symlink の作成と掃除は --deploy-only でもやる。実ファイルのデプロイだけだと、pull で
    # 入ってきた新規スキルのリンクが張られず、改名前の壊れたリンクも残る。
    deploy(args.force)
    if args.deploy_only:
        return
    install_git_hooks()
    print("完了。Codex を再起動すると反映される。")


if __name__ == "__main__":
    main()
