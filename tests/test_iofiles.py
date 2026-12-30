"""Writing a file refuses to replace one that is already there."""

from __future__ import annotations

from pathlib import Path

import pytest

from baywright.errors import ConflictError
from baywright.iofiles import write_text


def test_a_new_file_is_written(tmp_path: Path) -> None:
    target = write_text(tmp_path / "rows.csv", "a,b\n1,2\n")
    assert target.read_text(encoding="utf-8") == "a,b\n1,2\n"


def test_an_existing_file_is_refused_and_left_alone(tmp_path: Path) -> None:
    target = tmp_path / "rows.csv"
    target.write_text("mine\n", encoding="utf-8")
    with pytest.raises(ConflictError) as raised:
        write_text(target, "theirs\n")
    assert "already there" in str(raised.value)
    assert "--force" in str(raised.value)
    assert target.read_text(encoding="utf-8") == "mine\n"


def test_force_replaces_the_file(tmp_path: Path) -> None:
    target = tmp_path / "rows.csv"
    target.write_text("mine\n", encoding="utf-8")
    write_text(target, "theirs\n", force=True)
    assert target.read_text(encoding="utf-8") == "theirs\n"
