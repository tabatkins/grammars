#!/usr/bin/env python3
"""Convert JSON grammar files into Apple XML Property List (.tmLanguage) files."""

from __future__ import annotations

import argparse
import json
import plistlib
import sys
from pathlib import Path
from typing import Any


def convert_to_plist(data: Any, *, sort_keys: bool = False) -> bytes:
    return plistlib.dumps(data, fmt=plistlib.FMT_XML, sort_keys=sort_keys)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Convert JSON grammar files to XML PLIST (.tmLanguage) files."
    )
    parser.add_argument(
        "files",
        nargs="*",
        help="Specific JSON files to convert (defaults to all *.json in --src-dir)",
    )
    parser.add_argument(
        "-s",
        "--src-dir",
        default="grammars",
        help="Source directory to scan when no files are given (default: grammars)",
    )
    parser.add_argument(
        "-d",
        "--dst-dir",
        default="sublime-plist",
        help="Output directory for generated plist files (default: sublime-plist)",
    )
    parser.add_argument(
        "--ext",
        default=".tmLanguage",
        help="Output file extension (default: .tmLanguage)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit with status 1 if any output file is missing, outdated, or stale",
    )
    parser.add_argument(
        "--no-prune",
        action="store_true",
        help="Do not delete stale output files in --dst-dir when syncing --src-dir",
    )
    parser.add_argument(
        "--sort-keys",
        action="store_true",
        help="Sort dictionary keys alphabetically in the output plist",
    )
    args = parser.parse_args(argv)

    ext = args.ext if args.ext.startswith(".") else f".{args.ext}"
    dst_dir = Path(args.dst_dir)
    sync_mode = not args.files

    if sync_mode:
        src_dir = Path(args.src_dir)
        if not src_dir.is_dir():
            print(f"{src_dir}: source directory does not exist", file=sys.stderr)
            return 2
        src_files = sorted(p for p in src_dir.iterdir() if p.is_file() and p.suffix == ".json")
    else:
        src_files = [Path(name) for name in args.files]

    # Parse and render all inputs before mutating dst_dir so errors leave output untouched.
    rendered: dict[str, bytes] = {}
    sources_by_out: dict[str, Path] = {}
    invalid = False

    for src in src_files:
        out_name = f"{src.stem}{ext}"
        if out_name in sources_by_out:
            print(
                f"{src}: output filename {out_name!r} collides with {sources_by_out[out_name]}",
                file=sys.stderr,
            )
            invalid = True
            continue
        sources_by_out[out_name] = src

        try:
            raw = src.read_text(encoding="utf-8")
            data = json.loads(raw)
            plist_bytes = convert_to_plist(data, sort_keys=args.sort_keys)
        except OSError as err:
            print(f"{src}: cannot read file: {err}", file=sys.stderr)
            invalid = True
            continue
        except UnicodeDecodeError as err:
            print(f"{src}: invalid UTF-8: {err}", file=sys.stderr)
            invalid = True
            continue
        except json.JSONDecodeError as err:
            print(f"{src}: invalid JSON: {err}", file=sys.stderr)
            invalid = True
            continue
        except (TypeError, ValueError) as err:
            print(f"{src}: cannot convert to plist: {err}", file=sys.stderr)
            invalid = True
            continue

        rendered[out_name] = plist_bytes

    if invalid:
        return 2

    # Inspect exact filenames in dst_dir so case-only renames work on case-insensitive filesystems.
    existing: dict[str, Path] = {}
    if dst_dir.is_dir():
        for entry in dst_dir.iterdir():
            if entry.is_file() or entry.is_symlink():
                existing[entry.name] = entry

    stale_paths: list[Path] = []
    if sync_mode and not args.no_prune:
        for name, entry in sorted(existing.items()):
            if name.endswith(ext) and name not in rendered:
                stale_paths.append(entry)

    out_of_date = False

    if args.check:
        for stale in stale_paths:
            print(f"{stale}: stale (no matching source JSON)", file=sys.stderr)
            out_of_date = True
        for out_name, plist_bytes in rendered.items():
            out_path = dst_dir / out_name
            if out_name not in existing:
                print(f"{out_path}: missing", file=sys.stderr)
                out_of_date = True
            elif existing[out_name].read_bytes() != plist_bytes:
                print(f"{out_path}: out of date", file=sys.stderr)
                out_of_date = True
        if out_of_date:
            print("Run `python3 tools/json_to_plist.py` to regenerate.", file=sys.stderr)
            return 1
        return 0

    dst_dir.mkdir(parents=True, exist_ok=True)

    # Prune stale outputs first so case-only renames succeed on case-insensitive filesystems.
    for stale in stale_paths:
        stale.unlink()

    for out_name, plist_bytes in rendered.items():
        out_path = dst_dir / out_name
        if out_name in existing and existing[out_name].read_bytes() == plist_bytes:
            continue
        out_path.write_bytes(plist_bytes)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
