"""Path-preserving, version-checked Batch C source installer (dry run by default)."""

from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

PACKAGE = Path(__file__).resolve().parent


def digest(path: Path) -> str:
    text = path.read_text(encoding="utf-8-sig")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def atomic_copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".batch-c-", suffix=".tmp", dir=dst.parent)
    os.close(fd)
    temporary = Path(name)
    try:
        shutil.copy2(src, temporary)
        os.replace(temporary, dst)
    finally:
        temporary.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", required=True, type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--apply",
        action="store_true",
        help="Back up and copy only version-matched source files",
    )
    mode.add_argument(
        "--check-installed",
        action="store_true",
        help="Verify all target hashes without writing",
    )
    args = parser.parse_args()
    root = args.project_root.resolve()
    if not (root / "backend/app").is_dir() or not (root / "backend/tests").is_dir():
        parser.error("Project root must contain backend/app and backend/tests")
    if root == PACKAGE or PACKAGE.is_relative_to(root / "backend/app"):
        parser.error(
            "Extract package outside backend/app; project root must be the actual project"
        )
    manifest = json.loads((PACKAGE / "MANIFEST.json").read_text(encoding="utf-8"))
    pending = []
    blocked = []
    for rel, info in manifest.items():
        source = PACKAGE / rel
        target = root / rel
        try:
            if not target.resolve().is_relative_to(root) or any(
                p.is_symlink()
                for p in [target, *target.parents]
                if p != root and p.is_relative_to(root)
            ):
                raise ValueError("symlink or unexpected target path")
            if not source.is_file() or digest(source) != info["after"]:
                raise ValueError("package source missing or altered")
            if target.exists():
                if not target.is_file():
                    raise ValueError("target is not a regular file")
                local = digest(target)
                if local == info["after"]:
                    print("MATCH (skip):", rel)
                    continue
                if args.check_installed or local not in info["before"]:
                    raise ValueError("local source differs from known baseline/target")
                print("REPLACE:", rel)
            elif info["new"] and not args.check_installed:
                print("CREATE:", rel)
            else:
                raise ValueError("required target missing")
            pending.append((rel, source, target, target.exists()))
        except (OSError, UnicodeError, ValueError) as exc:
            blocked.append(rel)
            print("BLOCKED:", rel, "-", exc)
    if blocked:
        print(f"BLOCKED: {len(blocked)} files require review. Nothing changed.")
        return 2
    if args.check_installed or not pending:
        print(
            "PASS: all package source files match installed versions. Nothing changed."
        )
        return 0
    if not args.apply:
        print(
            f"PASS: {len(pending)} eligible source changes. Dry run; nothing changed."
        )
        return 0
    # Back up all existing changed files before any destination is replaced.
    backup = root / (
        "batch_c_source_backup_"
        + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    )
    backup.mkdir(exist_ok=False)
    for rel, _, target, exists in pending:
        if exists:
            dst = backup / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, dst)
    (backup / "created_files.json").write_text(
        json.dumps([r for r, _, _, exists in pending if not exists], indent=2),
        encoding="utf-8",
    )
    changed = []
    try:
        for rel, source, target, exists in pending:
            # Detect editing after preflight rather than overwrite it.
            if target.exists() != exists or (
                exists and digest(target) not in manifest[rel]["before"]
            ):
                raise RuntimeError(f"Source changed after preflight: {rel}")
            atomic_copy(source, target)
            changed.append((rel, target, exists))
            if digest(target) != manifest[rel]["after"]:
                raise RuntimeError(f"Installed hash mismatch: {rel}")
    except Exception:
        print("Installation failed; attempting source rollback.", file=sys.stderr)
        for rel, target, exists in reversed(changed):
            if target.is_file() and digest(target) == manifest[rel]["after"]:
                if exists:
                    atomic_copy(backup / rel, target)
                else:
                    target.unlink()
            else:
                print("Manual rollback review required:", rel, file=sys.stderr)
        print("Source backup:", backup, file=sys.stderr)
        raise
    print("PASS: installed", len(changed), "files. Source backup:", backup)
    print("No database or environment files were modified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
