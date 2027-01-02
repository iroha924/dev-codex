from __future__ import annotations

import atexit
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import ExitStack, contextmanager
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import install

# pre-commit から走ると、Git が渡した GIT_INDEX_FILE などを使い捨てのリポジトリの git まで引き継ぎ、
# 元のリポジトリの index に書く（`git commit -a` では index.lock の絶対パスになり、commit が壊れる）。
# 外のリポジトリを触る前に外すよう Git が求めている <https://git-scm.com/docs/githooks>。
GIT_LOCAL_ENV_VARS = subprocess.run(
    ["git", "rev-parse", "--local-env-vars"], capture_output=True, text=True
).stdout.split()
for variable in GIT_LOCAL_ENV_VARS:
    os.environ.pop(variable, None)




# 実際の HOME へ退避しないための網。個々のテストは isolated_home で一時 HOME の下へ向け直す。
install.BACKUP_ROOT = Path(tempfile.mkdtemp(prefix="dev-codex-test-backup-"))
atexit.register(shutil.rmtree, install.BACKUP_ROOT, True)


@contextmanager
def isolated_home(home: Path):
    """install の配る先と退避先を、一時ディレクトリの HOME の下へ向ける。"""
    targets = {
        "HOME": home,
        "CODEX_DST": home / ".codex",
        "CODEX_AGENT_DST": home / ".codex" / "agents",
        "CODEX_AGENT_MANIFEST": home / ".codex" / ".dev-codex-agents-manifest.json",
        "AGENTS_SKILL_DST": home / ".agents" / "skills",
        "BACKUP_ROOT": home / ".dev-codex-backup",
        "backup_run_dir": None,
    }
    with ExitStack() as stack:
        for name, value in targets.items():
            stack.enter_context(patch.object(install, name, value))
        yield


def links_to(root: Path, target: Path) -> list[Path]:
    """root 以下で target を指す symlink。退避の場所を決め打ちせずに、リンクが残ったかを見る。"""
    return [p for p in root.rglob("*") if p.is_symlink() and Path(os.readlink(p)) == target]


def files_with(root: Path, text: str) -> list[Path]:
    return [p for p in root.rglob("*") if p.is_file() and not p.is_symlink() and p.read_text() == text]



class BackupTest(unittest.TestCase):
    def test_external_symlink_is_kept_in_the_backup(self) -> None:
        with tempfile.TemporaryDirectory() as directory, isolated_home(Path(directory) / "home"):
            root = Path(directory)
            company = root / "company" / "AGENTS.md"
            company.parent.mkdir()
            company.write_text("company\n")
            source = root / "source.md"
            source.write_text("ours\n")
            destination = install.CODEX_DST / "AGENTS.md"
            destination.parent.mkdir(parents=True)
            destination.symlink_to(company)

            install.link(source, destination)

            self.assertEqual(destination.readlink(), source)
            self.assertTrue(links_to(install.HOME, company), "外を指していたリンクが残っていない")
            self.assertEqual(company.read_text(), "company\n")

    def test_own_symlink_is_replaced_without_a_backup(self) -> None:
        with tempfile.TemporaryDirectory() as directory, isolated_home(Path(directory) / "home"):
            source = Path(directory) / "source.md"
            source.write_text("ours\n")
            destination = install.CODEX_DST / "AGENTS.md"
            destination.parent.mkdir(parents=True)
            destination.symlink_to(install.REPO / "old-AGENTS.md")

            install.link(source, destination)

            self.assertEqual(destination.readlink(), source)
            self.assertFalse(install.BACKUP_ROOT.exists())

    def test_backups_in_the_same_second_keep_each_other(self) -> None:
        fixed = datetime(2026, 10, 9, 12, 0, 0)
        frozen = type("Frozen", (), {"now": staticmethod(lambda: fixed)})
        with (
            tempfile.TemporaryDirectory() as directory,
            isolated_home(Path(directory) / "home"),
            patch.object(install, "datetime", frozen),
        ):
            source = Path(directory) / "source.md"
            source.write_text("ours\n")
            destination = install.CODEX_DST / "AGENTS.md"
            destination.parent.mkdir(parents=True)
            for text in ("one\n", "two\n"):
                if destination.is_symlink():
                    destination.unlink()
                destination.write_text(text)
                install.backup_run_dir = None
                install.link(source, destination)

            self.assertTrue(files_with(Path(directory), "one\n"), "1 回目の退避が消えた")
            self.assertTrue(files_with(Path(directory), "two\n"), "2 回目の退避が無い")

    def test_external_symlink_for_a_codex_agent_is_kept(self) -> None:
        with tempfile.TemporaryDirectory() as directory, isolated_home(Path(directory) / "home"):
            root = Path(directory)
            company = root / "company" / "reviewer.toml"
            company.parent.mkdir()
            company.write_text('name = "company"\n')
            source_dir = root / "source"
            source_dir.mkdir()
            (source_dir / "reviewer.toml").write_text('name = "reviewer"\n')
            install.CODEX_AGENT_DST.mkdir(parents=True)
            destination = install.CODEX_AGENT_DST / "reviewer.toml"
            destination.symlink_to(company)

            with patch.object(install, "CODEX_AGENT_SRC", source_dir):
                install.materialize_codex_agents(force=False)

            self.assertFalse(destination.is_symlink())
            self.assertEqual(destination.read_text(), 'name = "reviewer"\n')
            self.assertTrue(links_to(install.HOME, company), "外を指していたリンクが残っていない")
            self.assertEqual(company.read_text(), 'name = "company"\n')

    def test_prune_keeps_a_broken_link_to_a_sibling_clone(self) -> None:
        with tempfile.TemporaryDirectory() as directory, isolated_home(Path(directory) / "home"):
            skills = install.AGENTS_SKILL_DST
            skills.mkdir(parents=True)
            sibling = skills / "old"
            sibling.symlink_to(Path(f"{install.REPO}-old") / "skills" / "old")
            own = skills / "gone"
            own.symlink_to(install.REPO / "skills" / "gone")

            install.prune_broken_links()

            self.assertTrue(sibling.is_symlink(), "別の clone を指すリンクを消した")
            self.assertFalse(own.is_symlink(), "このリポジトリの壊れたリンクが残った")


@unittest.skipUnless((install.REPO / ".git").exists(), "git の履歴が無い（pre-commit が index を書き出した先）")
class HookTest(unittest.TestCase):
    """hook を入れた使い捨ての clone で、worktree と既存の core.hooksPath を見る。"""

    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.repo = self.root / "repo"
        # clone でも global の hook が走りうるので、一時 HOME を渡し、hook を外す。
        clone_home = self.root / "clone-home"
        clone_home.mkdir()
        subprocess.run(
            ["git", "-c", "core.hooksPath=/dev/null", "clone", "-q", str(install.REPO), str(self.repo)],
            check=True, env={**os.environ, "HOME": str(clone_home)},
        )
        # 作業ツリーの install.py で試す。clone はコミット済みのものしか持たない。
        shutil.copyfile(install.REPO / "install.py", self.repo / "install.py")

    def tearDown(self) -> None:
        self.directory.cleanup()

    def run_in_repo(self, args: list[str], home: Path, **env: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            args, cwd=self.repo, capture_output=True, text=True,
            env={**os.environ, "HOME": str(home), **env},
        )

    def test_worktree_does_not_deploy(self) -> None:
        setup_home, observed_home = self.root / "setup-home", self.root / "observed-home"
        (setup_home / ".codex").mkdir(parents=True)
        (observed_home / ".codex").mkdir(parents=True)
        installed = self.run_in_repo([sys.executable, "install.py"], setup_home)
        self.assertEqual(installed.returncode, 0, installed.stderr)

        added = self.run_in_repo(
            ["git", "worktree", "add", "-q", "--detach", str(self.root / "wt"), "HEAD"], observed_home
        )

        self.assertEqual(added.returncode, 0, added.stderr)
        self.assertEqual(sorted(p.name for p in observed_home.rglob("*")), [".codex"], "worktree の作成で配り直した")

    def test_keeps_a_foreign_hooks_path(self) -> None:
        home = self.root / "home"
        (home / ".codex").mkdir(parents=True)
        global_config = self.root / "gitconfig"
        global_config.write_text("[core]\n\thooksPath = /company/hooks\n")

        installed = self.run_in_repo([sys.executable, "install.py"], home, GIT_CONFIG_GLOBAL=str(global_config))

        self.assertEqual(installed.returncode, 0, installed.stderr)
        local = subprocess.run(
            ["git", "-C", str(self.repo), "config", "--local", "--get", "core.hooksPath"],
            capture_output=True, text=True,
        )
        self.assertEqual(local.stdout.strip(), "", "既存の core.hooksPath を上書きした")
        self.assertIn("/company/hooks", installed.stdout)


class GitEnvironmentTest(unittest.TestCase):
    def test_git_location_variables_are_cleared(self) -> None:
        self.assertIn("GIT_INDEX_FILE", GIT_LOCAL_ENV_VARS)
        self.assertFalse(set(GIT_LOCAL_ENV_VARS) & set(os.environ))


class LinkTest(unittest.TestCase):
    def test_keeps_symlink_to_same_source(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            destination = root / "destination"
            source.touch()
            destination.symlink_to(source)

            with patch.object(Path, "unlink", side_effect=AssertionError):
                install.link(source, destination)

            self.assertEqual(destination.readlink(), source)

    def test_replaces_symlink_to_different_source(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            old_source = root / "old-source"
            new_source = root / "new-source"
            destination = root / "destination"
            old_source.touch()
            new_source.touch()
            destination.symlink_to(old_source)

            install.link(new_source, destination)

            self.assertEqual(destination.readlink(), new_source)

    def test_replaces_indirect_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            intermediary = root / "intermediary"
            destination = root / "destination"
            source.touch()
            intermediary.symlink_to(source)
            destination.symlink_to(intermediary)

            install.link(source, destination)

            self.assertEqual(destination.readlink(), source)


class CodexAgentDeploymentTest(unittest.TestCase):
    def test_rejects_manifest_path_outside_agent_directory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source_dir = root / "source"
            destination_dir = root / "destination"
            manifest = root / "manifest.json"
            outside = root / "outside.toml"
            source_dir.mkdir()
            destination_dir.mkdir()
            outside.write_text("keep\n")
            manifest.write_text(
                json.dumps({"deployed": {"../outside.toml": install.digest(outside)}})
            )

            with (
                patch.object(install, "CODEX_AGENT_SRC", source_dir),
                patch.object(install, "CODEX_AGENT_DST", destination_dir),
                patch.object(install, "CODEX_AGENT_MANIFEST", manifest),
            ):
                with self.assertRaises(SystemExit):
                    install.materialize_codex_agents(force=True)

            self.assertTrue(outside.exists())

    def test_replaces_symlink_with_regular_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source_dir = root / "source"
            destination_dir = root / "destination"
            manifest = root / "manifest.json"
            source_dir.mkdir()
            destination_dir.mkdir()
            source = source_dir / "reviewer.toml"
            destination = destination_dir / source.name
            source.write_text('name = "reviewer"\n')
            destination.symlink_to(source)

            with (
                patch.object(install, "CODEX_AGENT_SRC", source_dir),
                patch.object(install, "CODEX_AGENT_DST", destination_dir),
                patch.object(install, "CODEX_AGENT_MANIFEST", manifest),
            ):
                install.materialize_codex_agents(force=False)

            self.assertFalse(destination.is_symlink())
            self.assertEqual(destination.read_text(), source.read_text())

    def test_stops_before_overwriting_local_edit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source_dir = root / "source"
            destination_dir = root / "destination"
            manifest = root / "manifest.json"
            source_dir.mkdir()
            destination_dir.mkdir()
            source = source_dir / "reviewer.toml"
            destination = destination_dir / source.name
            source.write_text('name = "reviewer"\n')

            with (
                patch.object(install, "CODEX_AGENT_SRC", source_dir),
                patch.object(install, "CODEX_AGENT_DST", destination_dir),
                patch.object(install, "CODEX_AGENT_MANIFEST", manifest),
            ):
                install.materialize_codex_agents(force=False)
                destination.write_text("local edit\n")
                source.write_text('name = "reviewer-v2"\n')

                with self.assertRaises(SystemExit):
                    install.materialize_codex_agents(force=False)

            self.assertEqual(destination.read_text(), "local edit\n")

    def test_removes_unchanged_agent_deleted_from_source(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source_dir = root / "source"
            destination_dir = root / "destination"
            manifest = root / "manifest.json"
            source_dir.mkdir()
            destination_dir.mkdir()
            source = source_dir / "reviewer.toml"
            destination = destination_dir / source.name
            source.write_text('name = "reviewer"\n')

            with (
                patch.object(install, "CODEX_AGENT_SRC", source_dir),
                patch.object(install, "CODEX_AGENT_DST", destination_dir),
                patch.object(install, "CODEX_AGENT_MANIFEST", manifest),
            ):
                install.materialize_codex_agents(force=False)
                source.unlink()
                install.materialize_codex_agents(force=False)

            self.assertFalse(destination.exists())


# ロール TOML のうち、子のエージェントに実際に効くキー。openai/codex の d27764b82f71 の
# codex-rs/core/src/agent/role.rs の AgentRoleOverrides（2026-10-09 に確認）と、
# ロールのメタデータ（agent-roles の agent_role_config.rs）。sandbox_mode・web_search・
# mcp_servers は読み込めても子に効かず、子は親の sandbox と設定を継ぐ（公式の subagents
# ページも同じことを書いている。2026-10-19 に確認）。features と skills は
# 無効化の向きにだけ効く。Codex の新しいリリースが出たら role.rs を見直す。
CODEX_ROLE_KEYS = {
    "name",
    "description",
    "nickname_candidates",
    "developer_instructions",
    "model",
    "model_reasoning_effort",
    "model_reasoning_summary",
    "model_verbosity",
    "personality",
    "service_tier",
    "features",
    "skills",
}


TOML_TABLE = re.compile(r"\[\[?[ \t]*([A-Za-z0-9_-]+)[ \t]*\]\]?")
TOML_KEY = re.compile(r"([A-Za-z0-9_-]+)[ \t]*=")


def toml_top_level_keys(text: str) -> set[str]:
    """トップレベルのキーと表の名前。tomllib は 3.11 からで、macOS の python3 は 3.9 のため。

    文字単位で、文字列（ダブルクオート 1 つと 3 つ、シングルクオート 1 つ）とコメントを読み飛ばす。
    行頭に来てよいのは、裸のキーの `key =`、`[table]`、コメント、空行だけで、それ以外
    （引用符付きのキー、ドット付きのキー、複数行にまたがる配列、シングルクオート 3 つの文字列、
    閉じていない文字列）は ValueError で落とす。読めない形を黙って飛ばすと、効かないキーが検査をすり抜ける。
    """

    def closing(quote: str, start: int, multiline: bool) -> int:
        pos = start
        while True:
            found = text.find(quote, pos)
            newline = text.find("\n", pos)
            if found == -1 or (not multiline and newline != -1 and newline < found):
                raise ValueError(f"閉じていない文字列: {text[start - len(quote):start + 20]!r}")
            backslashes = 0
            while quote != "'" and found - backslashes - 1 >= start and text[found - backslashes - 1] == "\\":
                backslashes += 1
            if backslashes % 2 == 0:
                return found + len(quote)
            pos = found + 1

    keys: set[str] = set()
    in_table = False
    line_start = True
    i = 0
    while i < len(text):
        c = text[i]
        if c == "\n":
            line_start = True
            i += 1
        elif c in " \t\r":
            i += 1
        elif c == "#":
            newline = text.find("\n", i)
            i = len(text) if newline == -1 else newline
        elif line_start:
            line_start = False
            table = TOML_TABLE.match(text, i)
            key = TOML_KEY.match(text, i)
            if table:
                keys.add(table.group(1))
                in_table = True
                i = table.end()
            elif key:
                if not in_table:
                    keys.add(key.group(1))
                i = key.end()
            else:
                raise ValueError(f"行頭が読めない形: {text[i:text.find(chr(10), i)]!r}")
        elif text.startswith("'''", i):
            raise ValueError("シングルクオート 3 つの文字列は読まない")
        elif text.startswith('"""', i):
            i = closing('"""', i + 3, multiline=True)
        elif c in "\"'":
            i = closing(c, i + 1, multiline=False)
        else:
            i += 1
    return keys


class CodexAgentKeysTest(unittest.TestCase):
    def test_roles_use_only_keys_that_reach_the_child(self) -> None:
        for path in sorted(install.CODEX_AGENT_SRC.glob("*.toml")):
            extra = toml_top_level_keys(path.read_text()) - CODEX_ROLE_KEYS
            self.assertFalse(extra, f"{path.name}: 子に効かないキー {sorted(extra)}")

    def test_reads_keys_outside_strings_and_tables(self) -> None:
        text = 'name = "x"\ndeveloper_instructions = """\nsandbox_mode = "no"\n"""\n[features]\nshell_tool = false\n'
        self.assertEqual(toml_top_level_keys(text), {"name", "developer_instructions", "features"})

    def test_comment_with_triple_quotes_does_not_hide_keys(self) -> None:
        text = 'name = "x"\n# 例: """\nsandbox_mode = "read-only"\n'
        self.assertIn("sandbox_mode", toml_top_level_keys(text))

    def test_escaped_quotes_stay_inside_the_string(self) -> None:
        text = 'developer_instructions = """\n例: \\"""\nsandbox_mode = "no"\n"""\nname = "x"\n'
        self.assertEqual(toml_top_level_keys(text), {"developer_instructions", "name"})

    def test_trailing_comment_after_closing_quotes_does_not_hide_keys(self) -> None:
        text = 'developer_instructions = """\n本文\n""" # 例: """\nsandbox_mode = "read-only"\n'
        self.assertEqual(toml_top_level_keys(text), {"developer_instructions", "sandbox_mode"})

    def test_comment_after_value_does_not_open_a_string(self) -> None:
        text = 'name = "x" # 例: """\nsandbox_mode = "read-only"\n'
        self.assertEqual(toml_top_level_keys(text), {"name", "sandbox_mode"})

    def test_unterminated_string_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            toml_top_level_keys('developer_instructions = """\nsandbox_mode = "read-only"\n')

    def test_unsupported_syntax_is_rejected(self) -> None:
        for text in ('"sandbox_mode" = "read-only"\n', "sandbox.mode = 1\n", "x = '''\n'''\n"):
            with self.assertRaises(ValueError, msg=text):
                toml_top_level_keys(text)


class DeployTest(unittest.TestCase):
    """git hook が呼ぶ --deploy-only を一時 HOME で流す。通常の実行は hook を入れるので使い捨ての clone で見る。"""

    def deploy(self, home: Path) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(install.REPO / "install.py"), "--deploy-only"],
            env={"HOME": str(home), "PATH": "/usr/bin:/bin"},
            capture_output=True,
            text=True,
        )

    def assert_codex_side(self, home: Path) -> None:
        agents_md = home / ".codex" / "AGENTS.md"
        self.assertEqual(agents_md.readlink(), install.REPO / "AGENTS.md")
        for role in install.CODEX_AGENT_SRC.glob("*.toml"):
            deployed = home / ".codex" / "agents" / role.name
            self.assertTrue(deployed.is_file() and not deployed.is_symlink(), deployed)
        for skill in (p.parent for p in (install.REPO / "skills").glob("*/SKILL.md")):
            self.assertEqual((home / ".agents" / "skills" / skill.name).readlink(), skill)

    def test_skill_cache_does_not_keep_a_removed_skill_installed(self) -> None:
        with tempfile.TemporaryDirectory() as directory, isolated_home(Path(directory) / "home"):
            repo = Path(directory) / "repo"
            install.CODEX_DST.mkdir(parents=True)
            repo.mkdir()
            (repo / "AGENTS.md").touch()
            external = Path(directory) / "other"
            external.mkdir()
            skills = repo / "skills"
            dest = install.AGENTS_SKILL_DST
            dest.mkdir(parents=True)
            for name in ("old", "fresh", "external"):
                (skills / name / "__pycache__").mkdir(parents=True)
            (dest / "old").symlink_to(skills / "old")
            (dest / "external").symlink_to(external)
            with patch.object(install, "REPO", repo):
                install.deploy(force=False)
            self.assertFalse((dest / "old").is_symlink())
            self.assertFalse((dest / "fresh").is_symlink())
            self.assertEqual((dest / "external").readlink(), external)
            self.assertTrue((skills / "old/__pycache__").is_dir())

    def test_deploys_only_the_codex_side(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            (home / ".codex").mkdir()
            result = self.deploy(home)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse((home / ".claude").exists(), "~/.claude を作った")
            self.assert_codex_side(home)

    def test_stops_without_codex(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            result = self.deploy(home)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((home / ".codex").exists() or (home / ".agents").exists(), "~/.codex が無いのに配った")

    def test_takes_over_links_from_another_clone(self) -> None:
        # 以前は別のリポジトリ（Claude と同居していた設定集）が同じ場所へ張っていた。
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "home"
            old_repo = Path(directory) / "old-repo"
            (old_repo / "skills" / "code-comments").mkdir(parents=True)
            (old_repo / "AGENTS.md").write_text("old\n")
            (home / ".codex").mkdir(parents=True)
            agents_skills = home / ".agents" / "skills"
            agents_skills.mkdir(parents=True)
            (agents_skills / "code-comments").symlink_to(old_repo / "skills" / "code-comments")
            (agents_skills / "gone").symlink_to(install.REPO / "skills" / "gone")
            (agents_skills / "external").symlink_to("/nonexistent/external-skill")
            (home / ".codex" / "AGENTS.md").symlink_to(old_repo / "AGENTS.md")

            result = self.deploy(home)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assert_codex_side(home)
            self.assertFalse((agents_skills / "gone").is_symlink(), "消えたスキルの壊れたリンクが残った")
            self.assertTrue((agents_skills / "external").is_symlink(), "外部の壊れたリンクを消した")
            self.assertTrue(links_to(home / ".dev-codex-backup", old_repo / "AGENTS.md"), "古いリンクを退避していない")
            self.assertNotIn("link :", self.deploy(home).stdout, "2 回目で張り直した")


# 名前を付けた不変条件。文言ではなく ID で検査する。本文を書き換えても腐らないが、
# 意味を別物へ差し替えたことまでは検出できない。失うと取り返しがつかないものだけを挙げる。
INVARIANTS = (
    "dependency-provenance",
    "uncommitted-changes",
    "secrets-outside-repo",
    "untrusted-is-data",
    "no-dynamic-exec",
    "approval-before-send",
    "scope-change-needs-go",
    "no-permission-bypass",
    "edit-the-real-path",
    "temp-cleanup-needs-approval",
    "plain-terms",
    "action-sha-pin",
    "untrusted-trigger-no-secrets",
    "ci-run-before-merge",
)

# 常時ロードの上限。行数だけだと複数の規範を長い 1 行へ詰めて達成できるので byte 数も併せて見る。
# 値は実測に合わせる。上げるときは「最初の 1 手を打つ前に無いと取り返しがつかない」に
# 当たる理由を添えて上げる。これは天井なので、規範を縮めた分の余白はここには現れない。
# 2026-10-18 に、戻しにくい領域の変更は Go の前に grill で詰める、を足した。skill の説明文だけだと、
# Codex が関係すると判断しなければ読まれないため（持ち主の判断）。
# 一時データは作成時から所有するセッションを区別し、別セッションを巻き込む削除を防ぐ必要がある。
# 2027-01-02 に、返答の段落と言葉の決まりを足した。対話の返答ではスキルが読まれない（持ち主の指摘）。
CODEX_MAX_LINES = 93
CODEX_MAX_BYTES = 10616

MARKER = re.compile(r"<!--\s*invariant:\s*([a-z0-9-]+)\s*-->")
# 相対リンク。`[x](path "title")` のタイトルと、囲みの <> を取り除く。
RELATIVE_LINK = re.compile(r"\[[^\]]*\]\(\s*<?(?!https?:|mailto:|#)([^)>\s]+)")
# 規範どうしの参照。`<file>「<節名>」`。README は拡張子を省いた形でも書かれる。
SECTION_REF = re.compile(
    r"`?(AGENTS\.md|README(?:\.md)?|docs/decisions\.md)`?[ \t]{0,4}(?:の[ \t]{0,4})?「([^」]{2,40})」"
)
HEADING = re.compile(r"^#{1,4}\s+(.+?)\s*$", re.MULTILINE)


def codex_payload() -> str:
    """Codex が読むもの。install.py が ~/.codex/AGENTS.md へ張る実ファイル。"""
    return (install.REPO / "AGENTS.md").read_text()


def nonempty_lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.strip()]


def referring_files() -> list[Path]:
    """規範や設定を指しうるファイル。symlink と大きいファイルは読まない。"""
    def usable(path: Path) -> bool:
        return path.is_file() and not path.is_symlink() and path.stat().st_size <= 512_000

    return [
        path
        for path in sorted(install.REPO.rglob("*.md"))
        if not set(path.relative_to(install.REPO).parts) & {".git", "__pycache__", "fixtures"} and usable(path)
    ]


def headings_of(path: Path) -> set[str]:
    return set(HEADING.findall(path.read_text())) if path.is_file() else set()


class InvariantTest(unittest.TestCase):
    """規範から不変条件が黙って消えないことを見る。"""

    def test_invariants_appear_once(self) -> None:
        found = MARKER.findall(codex_payload())
        for invariant in INVARIANTS:
            self.assertEqual(
                found.count(invariant), 1, f"不変条件 {invariant} が AGENTS.md にちょうど 1 回ない（{found.count(invariant)} 回）"
            )
        unknown = sorted(set(found) - set(INVARIANTS))
        self.assertFalse(unknown, f"登録されていない marker: {unknown}")


class PayloadBudgetTest(unittest.TestCase):
    def test_codex_payload_within_budget(self) -> None:
        payload = codex_payload()
        lines, size = len(nonempty_lines(payload)), len(payload.encode())
        self.assertLessEqual(lines, CODEX_MAX_LINES, f"Codex 常時ロード {lines} 非空行")
        self.assertLessEqual(size, CODEX_MAX_BYTES, f"Codex 常時ロード {size} bytes")


# 開発者がふだん使わない硬い言葉や直訳調の言葉。読み手が普段使う言葉へ置き換えた（2026-09-23、持ち主の指示）。戻さないために見る。
# 言葉の中身で判定するので、別の意味で使う言葉は入れない。
# 正規表現で持つのは、同じ字を含む別の言葉（出版、図版、版画、版元、日本語、単語、語彙、予約語）を止めないため。
UNCOMMON_TERMS = {
    r"(?<![出図])版(?![画元])": "バージョン",
    r"正本": "編集元 / 参照ファイル / 判定基準",
    r"配備": "デプロイ",
    r"帳簿": "記録",
    r"裁定": "判定",
    r"既決": "決めてある",
    # 単体の「語」（2026-09-28、持ち主の指示: 検索語ではなく検索ワード）
    r"(?<![本英単言用逐敬物主述類熟国母約])語(?![彙調り尾句学])": "ワード / 言葉 / 単語",
}
# 会社の PC 用の設定集から写したもの（docs/decisions.md「会社の PC 用の設定集から取り込まなかったもの」）。
# 言い換えずに写した文章なので、言葉と版の番号の検査を当てない。
IMPORTED = (
    "evals/",
    "skills/session-search/",
    "skills/session-report/",
    "tests/test_session_search.py",
    "tests/test_session_report.py",
)
TEXT_SUFFIXES = {".md", ".py", ".toml", ".json", ".mjs", ".js", ".sh", ".yml", ".yaml", ".html", ""}


def text_files() -> list[Path]:
    """人が読む文字列を持つ追跡中のファイル。フィクスチャは見ない。

    git が使えれば追跡中のファイルだけを見る。.env のような無視対象を読まないため。
    pre-commit は index を書き出した先で走り、そこには追跡中のファイルしか無い。
    """
    # fixtures/ はわざと欠陥を仕込んだ文章で、このリポジトリの文章ではない。
    skip = {".git", "fixtures", "results", "__pycache__", ".pytest_cache"}
    listed = subprocess.run(
        ["git", "-C", str(install.REPO), "ls-files", "-z"], capture_output=True, text=True,
    )
    if listed.returncode == 0:
        candidates = [install.REPO / name for name in listed.stdout.split("\0") if name]
    else:
        candidates = list(install.REPO.rglob("*"))
    out = []
    for path in sorted(candidates):
        if set(path.relative_to(install.REPO).parts) & skip:
            continue
        if path.relative_to(install.REPO).as_posix().startswith(IMPORTED):
            continue
        if path.name == "package-lock.json" or path.suffix not in TEXT_SUFFIXES:
            continue
        if path.is_file() and not path.is_symlink() and path.stat().st_size <= 512_000:
            out.append(path)
    return out


# Claude Code と Codex CLI のバージョンの番号。どちらも常に最新に追従するので、文書にバージョンを書かない
# （2026-10-09、持ち主の判断）。いつ確かめたかは日付で、今の挙動は今の挙動として書く。
# 拾うのは、ツール名に続く番号、Codex のタグ、ツール名の無いまま使われてきた形（Claude Code の 2.x.yyy、
# Codex CLI の 0.1yy.z）。他の製品が同じ形の番号を使うと誤って拾い、ツール名の無い別の形は拾えない。
VERSION_PINS = (
    re.compile(r"(?:Claude Code|Codex CLI|codex-cli|Codex)\s*v?\d+\.\d+(?:\.\d+)?"),
    re.compile(r"rust-v\d+\.\d+\.\d+"),
    # 前後は英数字と記号だけで区切る。\w は日本語も含むので、「v2.x.yyy以降」を取り逃がす。
    re.compile(r"(?<![0-9A-Za-z_.])v?2\.\d+\.\d{3}(?![0-9A-Za-z_.])"),
    re.compile(r"(?<![0-9A-Za-z_.])v?0\.1\d{2}\.\d+(?![0-9A-Za-z_.])"),
)
# 当時の事実の記録（計画）は書き換えない。fixtures はわざと作った材料。
# 除外はこれだけにする。text_files() の除外（results・icons の場所を問わない、大きいファイル）は使わない。
VERSION_PIN_EXEMPT = (".claude/plans/",)


def version_pin_files() -> list[Path]:
    """git で追跡中（書き出し先では書き出された全部）の、TEXT_SUFFIXES のファイル。"""
    listed = subprocess.run(
        ["git", "-C", str(install.REPO), "ls-files", "-z"], capture_output=True, text=True,
    )
    if listed.returncode == 0:
        candidates = [install.REPO / name for name in listed.stdout.split("\0") if name]
    else:
        candidates = [p for p in install.REPO.rglob("*") if ".git" not in p.relative_to(install.REPO).parts]
    out = []
    for path in sorted(candidates):
        rel = path.relative_to(install.REPO)
        if rel.as_posix().startswith(VERSION_PIN_EXEMPT + IMPORTED) or "fixtures" in rel.parts:
            continue
        if path.suffix in TEXT_SUFFIXES and path.is_file() and not path.is_symlink():
            out.append(path)
    return out


def version_pins(text: str) -> list[str]:
    return [m.group(0) for pattern in VERSION_PINS for m in pattern.finditer(text)]


class VersionPinTest(unittest.TestCase):
    def test_no_tool_versions_in_documents(self) -> None:
        for path in version_pin_files():
            rel = path.relative_to(install.REPO).as_posix()
            try:
                text = path.read_text()
            except UnicodeDecodeError:
                continue
            for i, line in enumerate(text.splitlines(), 1):
                found = version_pins(line)
                self.assertFalse(
                    found, f"{rel}:{i} に {found}。バージョンではなく、確認した日付か今の挙動で書く"
                )

    def test_finds_the_forms_used_so_far(self) -> None:
        # 番号をソースに書くとこの検査自体に当たるので、組み立てる
        for text in (
            "Claude Code v" + "2.2.0", "Codex CLI " + "0." + "160.1", "codex-cli v" + "0." + "160.1",
            "rust-v" + "0." + "158.0", "2." + "1.280 で LSP が加わった", "v2." + "1.271以降", "v2." + "1.280 より前",
            "0." + "160.1 で実測", "Codex " + "0." + "149.0 以降",
        ):
            self.assertTrue(version_pins(text), text)

    def test_excludes_only_the_records(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            names = ("docs/results/a.md", "docs/icons/a.md", "skills/x/fixtures/a.md", ".claude/plans/a.md",
                     "evals/session-search/a.py", "skills/session-search/SKILL.md", "docs/a.md")
            for name in names:
                (repo / name).parent.mkdir(parents=True, exist_ok=True)
                (repo / name).write_text("x\n")
            subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
            subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
            for listed in (True, False):
                with self.subTest(git=listed), patch.object(install, "REPO", repo):
                    if not listed:
                        shutil.rmtree(repo / ".git")
                    found = {p.relative_to(repo).as_posix() for p in version_pin_files()}
                    self.assertEqual(found, {"docs/results/a.md", "docs/icons/a.md", "docs/a.md"})

    def test_leaves_other_numbers(self) -> None:
        for text in ("`@<sha>  # v1.2.3`", "Python 3.9", "gpt-6.1-sol", "2026-10-09", "node 20.11.1", "Opus 5.5"):
            self.assertEqual(version_pins(text), [], text)


class TermTest(unittest.TestCase):
    def test_no_uncommon_terms(self) -> None:
        this = Path(__file__).resolve()
        for path in text_files():
            try:
                text = path.read_text()
            except UnicodeDecodeError:
                continue
            if path.resolve() == this:
                text = text.split("UNCOMMON_TERMS = {", 1)[0]
            for i, line in enumerate(text.splitlines(), 1):
                for pattern, instead in UNCOMMON_TERMS.items():
                    self.assertIsNone(
                        re.search(pattern, line),
                        f"{path.relative_to(install.REPO)}:{i} 「{pattern}」に当たる。「{instead}」を使う",
                    )

    def test_patterns_allow_other_words(self) -> None:
        for word in ("出版", "図版", "版画", "版元", "日本語", "英語", "単語", "言語", "用語", "逐語", "語彙", "予約語"):
            self.assertFalse(any(re.search(p, word) for p in UNCOMMON_TERMS), word)


class ReferenceTest(unittest.TestCase):
    """規範が指す先が実在すること。形が決まっている 2 種類だけを見る。"""

    def test_relative_links_resolve(self) -> None:
        for path in referring_files():
            for target in RELATIVE_LINK.findall(path.read_text()):
                self.assertTrue(
                    (path.parent / target).resolve().exists(),
                    f"{path.relative_to(install.REPO)}: 相対リンクの先が無い: {target}",
                )

    def test_section_references_resolve(self) -> None:
        known = {name: headings_of(install.REPO / name) for name in ("AGENTS.md", "README.md", "docs/decisions.md")}
        known["README"] = known["README.md"]
        for path in referring_files():
            for i, line in enumerate(path.read_text().splitlines(), 1):
                for target, section in SECTION_REF.findall(line):
                    self.assertIn(
                        section,
                        known[target],
                        f"{path.relative_to(install.REPO)}:{i} {target} に無い節を指している: 「{section}」",
                    )


# README は入れ方・何があるか・いつ動くか・更新の仕方だけを書く。判断の理由や実測は docs/decisions.md へ置く。
README_MAX_LINES = 150


class ReadmeTest(unittest.TestCase):
    """README が短いまま、配るものを全部載せていること。"""

    def test_stays_short(self) -> None:
        lines = len((install.REPO / "README.md").read_text().splitlines())
        self.assertLessEqual(
            lines, README_MAX_LINES, f"README が {lines} 行。理由や実測は docs/decisions.md へ置く"
        )

    def test_lists_every_skill_and_agent(self) -> None:
        text = (install.REPO / "README.md").read_text()
        names = [p.parent.name for p in (install.REPO / "skills").glob("*/SKILL.md")]
        names += [p.stem for p in (install.REPO / "agents").glob("*.toml")]
        self.assertTrue(names)
        missing = sorted(n for n in names if not re.search(rf"^\| `{re.escape(n)}` \|", text, re.MULTILINE))
        self.assertFalse(missing, f"README の表に無い: {missing}")


if __name__ == "__main__":
    unittest.main()
