"""Defensive ZIP extraction.

Raw ``ZipFile.extractall`` is unsafe — a malicious archive can contain
``../`` paths or absolute paths and write outside the destination. This
module provides :func:`safe_extract` which walks every member, resolves
its name against the target directory, and rejects anything that would
escape, plus enforces caps on member count and uncompressed size.

The default caps are deliberately conservative. Adjust them per
deployment if you trust your input source.
"""

from __future__ import annotations

import os
import zipfile
from pathlib import Path


class UnsafeArchiveError(ValueError):
    """Raised when a ZIP archive fails the safety checks."""


# 200 MiB total uncompressed, 5 000 entries — generous for codebase
# uploads, tight enough to short-circuit zip bombs.
DEFAULT_MAX_TOTAL_BYTES = 200 * 1024 * 1024
DEFAULT_MAX_MEMBERS = 5_000
DEFAULT_MAX_FILE_BYTES = 50 * 1024 * 1024


def safe_extract(
    archive: zipfile.ZipFile,
    target: str | Path,
    *,
    max_total_bytes: int = DEFAULT_MAX_TOTAL_BYTES,
    max_members: int = DEFAULT_MAX_MEMBERS,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
) -> list[Path]:
    """Extract every member of ``archive`` into ``target``, safely.

    Parameters
    ----------
    archive:
        An open :class:`zipfile.ZipFile`.
    target:
        Destination directory. Created if it does not exist.
    max_total_bytes, max_members, max_file_bytes:
        Caps to short-circuit zip bombs and oversized uploads.

    Returns
    -------
    list[Path]
        Paths of every file written, in archive order.

    Raises
    ------
    UnsafeArchiveError
        On path traversal, absolute paths, symlinks, or breaching any of
        the configured caps. The destination directory is left as it was
        before the call attempted to extract the offending member; we do
        not roll back already-written members.
    """
    target_path = Path(target).resolve()
    target_path.mkdir(parents=True, exist_ok=True)

    members = archive.infolist()
    if len(members) > max_members:
        raise UnsafeArchiveError(
            f"archive has {len(members)} members; max allowed is {max_members}"
        )

    total_bytes = 0
    written: list[Path] = []
    for info in members:
        name = info.filename
        # Normalise and refuse anything that could escape ``target``.
        if not name or name.startswith(("/", "\\")):
            raise UnsafeArchiveError(f"absolute path in archive: {name!r}")
        if os.path.isabs(name) or ".." in Path(name).parts:
            raise UnsafeArchiveError(f"path traversal in archive: {name!r}")
        # ZIP "create_system == 3" + symlink mode bits: refuse symlinks.
        # (info.external_attr is host-os specific; this catches the
        # common Unix encoding without false-positives on directories.)
        if info.is_dir():
            (target_path / name).mkdir(parents=True, exist_ok=True)
            continue
        if (info.external_attr >> 16) & 0o170000 == 0o120000:
            raise UnsafeArchiveError(f"symlink member rejected: {name!r}")

        if info.file_size > max_file_bytes:
            raise UnsafeArchiveError(
                f"member {name!r} is {info.file_size} bytes; max allowed is {max_file_bytes}"
            )
        total_bytes += info.file_size
        if total_bytes > max_total_bytes:
            raise UnsafeArchiveError(
                f"archive uncompresses to more than {max_total_bytes} bytes"
            )

        destination = (target_path / name).resolve()
        # Resolve again *after* joining to catch symlink-like trickery
        # via path components.
        try:
            destination.relative_to(target_path)
        except ValueError as exc:
            raise UnsafeArchiveError(
                f"member {name!r} escapes target directory"
            ) from exc

        destination.parent.mkdir(parents=True, exist_ok=True)
        with archive.open(info, "r") as src, destination.open("wb") as dst:
            # Stream by chunks to avoid loading huge files into memory.
            while True:
                chunk = src.read(64 * 1024)
                if not chunk:
                    break
                dst.write(chunk)
        written.append(destination)
    return written


__all__ = ["UnsafeArchiveError", "safe_extract"]
