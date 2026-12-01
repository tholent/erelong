"""ADR-015: the pre-commit check stops a commit that adds a word from the private list.

Every word here is made up; the list is a temporary file.
"""

import subprocess
import sys
from pathlib import Path

import pytest

GUARD = Path(__file__).resolve().parents[2] / "scripts" / "privacy_guard.py"


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)  # noqa: S603, S607


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "test@example.invalid")
    git(tmp_path, "config", "user.name", "Test")
    (tmp_path / "keep.txt").write_text("nothing here\n")
    git(tmp_path, "add", "keep.txt")
    git(tmp_path, "commit", "-q", "-m", "first")
    return tmp_path


def run(repo: Path, words: Path | None, env_extra: dict[str, str] | None = None):  # type: ignore[no-untyped-def]
    env = {"PATH": "/usr/bin:/bin:/usr/local/bin"}
    if words is not None:
        env["ERELONG_PRIVATE_WORDS"] = str(words)
    env.update(env_extra or {})
    return subprocess.run(  # noqa: S603
        [sys.executable, str(GUARD)], cwd=repo, env=env, capture_output=True, text=True
    )


def stage(repo: Path, name: str, text: str) -> None:
    (repo / name).write_text(text)
    git(repo, "add", name)


def test_a_clean_change_passes(repo: Path, tmp_path_factory: pytest.TempPathFactory) -> None:
    words = tmp_path_factory.mktemp("list") / "words.txt"
    words.write_text("# made-up\nzorblax\nQuinn Tandy\n")
    stage(repo, "a.md", "an ordinary line\n")
    assert run(repo, words).returncode == 0


def test_a_listed_word_stops_the_commit_and_names_the_place_not_the_word(
    repo: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    words = tmp_path_factory.mktemp("list") / "words.txt"
    words.write_text("zorblax\nQuinn Tandy\n")
    stage(repo, "notes.md", "fine\nthe ZORBLAX is here\nalso fine\n")
    result = run(repo, words)
    assert result.returncode == 1
    assert "notes.md:2" in result.stdout
    assert "zorblax" not in (result.stdout + result.stderr).lower()


def test_a_phrase_on_the_list_is_matched_in_any_case(
    repo: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    words = tmp_path_factory.mktemp("list") / "words.txt"
    words.write_text("Quinn Tandy\n")
    stage(repo, "b.md", "x\nquinn tandy's list\n")
    assert run(repo, words).returncode == 1


def test_only_added_lines_count_not_old_ones_or_removed_ones(
    repo: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    words = tmp_path_factory.mktemp("list") / "words.txt"
    words.write_text("zorblax\n")
    stage(repo, "old.md", "zorblax\n")  # staged and committed before the list had it in mind
    git(repo, "commit", "-q", "-m", "old", "--no-verify")
    stage(repo, "old.md", "something else\n")  # the change removes the word
    assert run(repo, words).returncode == 0


@pytest.mark.parametrize("folder", ["docs/napkins", "napkins"])
def test_anything_under_napkins_is_stopped(
    repo: Path, tmp_path_factory: pytest.TempPathFactory, folder: str
) -> None:
    words = tmp_path_factory.mktemp("list") / "words.txt"
    words.write_text("zorblax\n")
    (repo / folder).mkdir(parents=True)
    stage(repo, f"{folder}/spec.md", "harmless\n")
    result = run(repo, words)
    assert result.returncode == 1
    assert f"{folder}/spec.md" in result.stdout


def test_a_missing_list_on_a_machine_with_napkins_stops_the_commit(repo: Path) -> None:
    (repo / "docs" / "napkins").mkdir(parents=True)
    stage(repo, "a.md", "text\n")
    assert run(repo, None).returncode == 1


def test_a_missing_list_with_no_napkins_folder_warns_and_lets_it_through(repo: Path) -> None:
    stage(repo, "a.md", "text\n")
    result = run(repo, None)
    assert result.returncode == 0
    assert "skipped" in result.stdout


def test_a_list_named_in_the_environment_that_is_missing_stops_the_commit(
    repo: Path, tmp_path: Path
) -> None:
    stage(repo, "a.md", "text\n")
    assert run(repo, tmp_path / "nope.txt").returncode == 1
