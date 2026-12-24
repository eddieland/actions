"""Tests of the script in `publish-wiki.yml`, against a wiki on disk. Run them with `python3 -m unittest discover tests`."""

from __future__ import annotations

import base64
import os
import subprocess
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

WORKFLOW = Path(__file__).parents[1] / ".github/workflows/publish-wiki.yml"
#: The only `run: |` of the workflow, which is its last step.
SCRIPT = textwrap.dedent(WORKFLOW.read_text(encoding="utf-8").split("        run: |\n")[1])

HEADER = "http.extraheader=Authorization: Basic " + base64.b64encode(b"x-access-token:secret-token").decode()

#: Notes each command, and answers as GitHub does if there is no such repository, or with another failure.
GIT = """#!/bin/bash
echo "$*" >> "$CALLS"
for word in "$@"; do
  [[ "$word" == clone && -n "${CLONE_SAYS:-}" ]] && { echo "$CLONE_SAYS" >&2; exit 128; }
done
"$REAL_GIT" "$@" || exit
# The clone gets the time of the page, as if both were written within one second.
[[ "$*" == *" clone "* && -n "${FREEZE:-}" ]] && find "$RUNNER_TEMP/wiki" -name '*.md' -exec touch -d "@$FREEZE" {} +
exit 0
"""
GH = """#!/bin/bash
[[ "$HAS_WIKI" == fails ]] && { echo "HTTP 502" >&2; exit 1; }
echo "$HAS_WIKI"
"""


ME = ("-c", "user.name=a", "-c", "user.email=a@b")


class PublishTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for name in ("bin", "github/me", "repository/docs/wiki"):
            (self.root / name).mkdir(parents=True)
        for name, text in (("git", GIT), ("gh", GH)):
            (self.root / "bin" / name).write_text(text, encoding="utf-8")
            (self.root / "bin" / name).chmod(0o755)
        # Every address on GitHub is a folder here.
        (self.root / "gitconfig").write_text(
            f'[url "file://{self.root}/github/"]\n  insteadOf = https://github.com/\n[init]\n  defaultBranch = master\n',
            encoding="utf-8",
        )
        self.wiki = self.root / "github/me/it.wiki.git"
        self.git("init", "-q", "--bare", str(self.wiki))
        self.git("clone", "-q", str(self.wiki), str(self.root / "first"))
        (self.root / "first/Home.md").write_text("By hand\n", encoding="utf-8")
        (self.root / "first/Old.md").write_text("Old\n", encoding="utf-8")
        self.git("-C", str(self.root / "first"), "add", "-A")
        self.git("-C", str(self.root / "first"), *ME, "commit", "-qm", "First")
        self.git("-C", str(self.root / "first"), "push", "-q", "origin", "HEAD")
        self.git("init", "-q", str(self.root / "repository"))
        self.git("-C", str(self.root / "repository"), *ME, "commit", "-qm", "Pages", "--allow-empty")
        self.sha = self.git("-C", str(self.root / "repository"), "rev-parse", "HEAD").strip()
        self.write("Home.md", "Hello\n")
        self.write("_Sidebar.md", "[[Home]]\n")

    def git(self, *words: str) -> str:
        env = {**os.environ, "GIT_CONFIG_GLOBAL": str(self.root / "gitconfig"), "GIT_CONFIG_NOSYSTEM": "1"}
        return subprocess.run(["git", *words], check=True, capture_output=True, text=True, env=env).stdout

    def write(self, name: str, text: str) -> None:
        (self.root / "repository/docs/wiki" / name).write_text(text, encoding="utf-8")

    def pages(self) -> dict[str, str]:
        """What the wiki holds now."""
        names = self.git("-C", str(self.wiki), "ls-tree", "--name-only", "HEAD").split()
        return {name: self.git("-C", str(self.wiki), "show", f"HEAD:{name}") for name in names}

    def run_script(self, **changes: str) -> subprocess.CompletedProcess[str]:
        temp = tempfile.mkdtemp(dir=self.root)
        env = {
            **os.environ,
            "PATH": f"{self.root / 'bin'}:{os.environ['PATH']}",
            "REAL_GIT": subprocess.run(["which", "git"], check=True, capture_output=True, text=True).stdout.strip(),
            "GIT_CONFIG_GLOBAL": str(self.root / "gitconfig"),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GITHUB_STEP_SUMMARY": f"{temp}/summary.md",
            "RUNNER_TEMP": temp,
            "GH_TOKEN": "secret-token",
            "HAS_WIKI": "true",
            "REPO": "me/it",
            "CALLS": str(self.root / "calls.txt"),
            "REF": "refs/heads/main",
            "PUBLISHED": "refs/heads/main",
            "CALLER": "me/it/.github/workflows/pages.yml@refs/heads/main",
            **changes,
        }
        # As GitHub runs a step with the default shell.
        words = ["bash", "-e", "-c", SCRIPT]
        done = subprocess.run(words, cwd=self.root / "repository", env=env, capture_output=True, text=True, check=False)
        said = done.stdout + done.stderr
        self.assertNotIn("secret-token", said)
        encoded = HEADER.rsplit(" ", 1)[1]
        self.assertEqual([line for line in said.splitlines() if encoded in line], self.masked(said, encoded))
        return done

    def masked(self, said: str, encoded: str) -> list[str]:
        """The one line that may hold the token, which tells GitHub to hide it. None if the script ended before."""
        return [f"::add-mask::{encoded}"] if "Home.md is missing" not in said else []

    def test_publishes_and_takes_old_pages_away(self) -> None:
        done = self.run_script()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.pages(), {"Home.md": "Hello\n", "_Sidebar.md": "[[Home]]\n"})
        self.assertEqual(
            self.git("-C", str(self.wiki), "log", "-1", "--format=%s").strip(), f"Publish docs/wiki of {self.sha}"
        )

    def test_signs_in_to_read_and_to_write_and_nowhere_else(self) -> None:
        self.run_script()
        calls = (self.root / "calls.txt").read_text(encoding="utf-8").splitlines()
        signed_in = [call.removeprefix(f"-c {HEADER} ").split()[0] for call in calls if HEADER in call]
        self.assertEqual(signed_in, ["clone", "push"])

    def test_an_edit_that_leaves_the_size_alone(self) -> None:
        now = time.time()
        for text in ("Hello\n", "Hallo\n", "Hullo\n"):
            self.write("Home.md", text)
            os.utime(self.root / "repository/docs/wiki/Home.md", (now, now))
            self.run_script(FREEZE=str(int(now)))
            self.assertEqual(self.pages()["Home.md"], text)

    def test_changes_nothing_if_the_wiki_is_the_same(self) -> None:
        self.run_script()
        before = self.git("-C", str(self.wiki), "rev-parse", "HEAD")
        done = self.run_script()
        self.assertEqual((done.returncode, before), (0, self.git("-C", str(self.wiki), "rev-parse", "HEAD")))
        self.assertIn("already matches", done.stdout)

    def test_another_branch_only_shows_what_would_change(self) -> None:
        done = self.run_script(REF="refs/heads/try")
        self.assertEqual(done.returncode, 0)
        self.assertIn("Only main is published, and this is try", done.stdout)
        self.assertIn("_Sidebar.md", done.stdout)
        self.assertEqual(self.pages(), {"Home.md": "By hand\n", "Old.md": "Old\n"})

    def test_a_tag_with_the_name_of_the_branch_is_not_the_branch(self) -> None:
        self.assertIn("Nothing was published", self.run_script(REF="refs/tags/main").stdout)

    def test_says_what_to_click_without_a_first_page(self) -> None:
        done = self.run_script(CLONE_SAYS="remote: Repository not found.")
        self.assertEqual(done.returncode, 0)
        self.assertIn("no first page yet", done.stdout)
        self.assertIn("https://github.com/me/it/wiki/_new", done.stdout)
        self.assertIn("https://github.com/me/it/actions/workflows/pages.yml", done.stdout)

    def test_says_that_the_wiki_is_off(self) -> None:
        done = self.run_script(CLONE_SAYS="remote: Repository not found.", HAS_WIKI="false")
        self.assertEqual(done.returncode, 0)
        self.assertIn("The wiki of me/it is off", done.stdout)

    def test_any_other_failure_fails(self) -> None:
        self.assertNotEqual(self.run_script(CLONE_SAYS="fatal: unable to access: 503").returncode, 0)
        self.assertNotEqual(self.run_script(CLONE_SAYS="Repository not found.", HAS_WIKI="fails").returncode, 0)

    def test_the_rights(self) -> None:
        """The lines that no run on a disk can show: who may write, and that a run takes the newest commit."""
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("\npermissions: {}\n", text)
        self.assertIn("\n    if: github.event_name == 'push' || github.event_name == 'workflow_dispatch'\n", text)
        self.assertIn("\n          ref: ${{ github.ref }}\n", text)
        self.assertIn("\n      group: publish-wiki-${{ github.ref }}\n", text)
        self.assertEqual(text.count(": write"), 2)  # The right, and the comment on it at the top

    def test_an_empty_folder_does_not_empty_the_wiki(self) -> None:
        (self.root / "repository/docs/wiki/Home.md").unlink()
        self.assertNotEqual(self.run_script().returncode, 0)
        self.assertEqual(self.pages(), {"Home.md": "By hand\n", "Old.md": "Old\n"})


if __name__ == "__main__":
    unittest.main()
