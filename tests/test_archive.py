"""Tests for :func:`arcs.execution.safe_extract`.

Covers the three classes of malicious archives we need to block:

* path traversal (``../`` in member names)
* absolute paths (``/etc/passwd``)
* zip bombs (member exceeds the configured cap)
* symlinks (refused outright)
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest

from arcs.execution.archive import UnsafeArchiveError, safe_extract


def _zip(members: list[tuple[str, bytes, int]]) -> zipfile.ZipFile:
    """Build an in-memory ZIP with optional ``external_attr`` per member."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data, attr in members:
            info = zipfile.ZipInfo(name)
            info.external_attr = attr
            zf.writestr(info, data)
    buf.seek(0)
    return zipfile.ZipFile(buf, "r")


def test_safe_extract_writes_files(tmp_path: Path) -> None:
    archive = _zip([("a/b.txt", b"hello", 0)])
    written = safe_extract(archive, tmp_path)
    assert written == [tmp_path.resolve() / "a" / "b.txt"]
    assert (tmp_path / "a" / "b.txt").read_bytes() == b"hello"


def test_safe_extract_rejects_path_traversal(tmp_path: Path) -> None:
    archive = _zip([("../escape.txt", b"x", 0)])
    with pytest.raises(UnsafeArchiveError):
        safe_extract(archive, tmp_path)


def test_safe_extract_rejects_absolute_paths(tmp_path: Path) -> None:
    archive = _zip([("/etc/passwd", b"x", 0)])
    with pytest.raises(UnsafeArchiveError):
        safe_extract(archive, tmp_path)


def test_safe_extract_rejects_symlinks(tmp_path: Path) -> None:
    # On Unix, mode bits 0o120000 in the upper half of external_attr
    # mark the entry as a symlink.
    archive = _zip([("link", b"target", 0o120000 << 16)])
    with pytest.raises(UnsafeArchiveError):
        safe_extract(archive, tmp_path)


def test_safe_extract_caps_total_size(tmp_path: Path) -> None:
    archive = _zip([("big.bin", b"x" * 10, 0)])
    with pytest.raises(UnsafeArchiveError):
        safe_extract(archive, tmp_path, max_total_bytes=5)


def test_safe_extract_caps_member_count(tmp_path: Path) -> None:
    archive = _zip([(f"f{i}.txt", b"x", 0) for i in range(10)])
    with pytest.raises(UnsafeArchiveError):
        safe_extract(archive, tmp_path, max_members=5)
