#!/usr/bin/env python3
"""Compact-pretty JSON formatter: keeps short objects and arrays on a single line."""

from __future__ import annotations

import argparse
import json
import shlex
import sys
from pathlib import Path
from typing import Any


def _is_primitive(val: Any) -> bool:
    return val is None or isinstance(val, (bool, int, float, str))


def _is_flat_container(val: Any) -> bool:
    if isinstance(val, list):
        return all(_is_primitive(item) for item in val)
    if isinstance(val, dict):
        return all(_is_primitive(v) for v in val.values())
    return False


def _can_inline(val: Any, max_inline_keys: int) -> bool:
    """Allow empty containers, flat containers, and single-element wrappers around a flat container."""
    if _is_primitive(val):
        return True
    if isinstance(val, list):
        if len(val) == 0:
            return True
        if all(_is_primitive(item) for item in val):
            return True
        if len(val) == 1 and _is_flat_container(val[0]):
            return not (isinstance(val[0], dict) and len(val[0]) > max_inline_keys)
        return False
    if isinstance(val, dict):
        if len(val) == 0:
            return True
        if len(val) <= max_inline_keys and all(_is_primitive(v) for v in val.values()):
            return True
        if len(val) == 1:
            only = next(iter(val.values()))
            if _is_flat_container(only):
                return not (isinstance(only, dict) and len(only) > max_inline_keys)
        return False
    return False


def _format_inline(val: Any, *, sort_keys: bool) -> str:
    if _is_primitive(val):
        return json.dumps(val, ensure_ascii=False)
    if isinstance(val, list):
        if not val:
            return "[]"
        inner = ", ".join(_format_inline(item, sort_keys=sort_keys) for item in val)
        return f"[{inner}]"
    if isinstance(val, dict):
        if not val:
            return "{}"
        items = sorted(val.items()) if sort_keys else val.items()
        inner = ", ".join(
            f"{json.dumps(k, ensure_ascii=False)}: {_format_inline(v, sort_keys=sort_keys)}"
            for k, v in items
        )
        return f"{{ {inner} }}"
    raise TypeError(f"Unsupported JSON value: {type(val).__name__}")


def format_json(
    data: Any,
    *,
    indent: int = 2,
    max_width: int = 100,
    max_inline_keys: int = 2,
    sort_keys: bool = False,
) -> str:
    def _render(val: Any, level: int, prefix_len: int = 0) -> str:
        cur_indent = level * indent
        if _can_inline(val, max_inline_keys):
            inline = _format_inline(val, sort_keys=sort_keys)
            if cur_indent + prefix_len + len(inline) <= max_width:
                return inline

        pad = " " * cur_indent
        child_pad = " " * (cur_indent + indent)

        if isinstance(val, list):
            lines = [f"{child_pad}{_render(item, level + 1)}" for item in val]
            return "[\n" + ",\n".join(lines) + f"\n{pad}]"

        if isinstance(val, dict):
            items = sorted(val.items()) if sort_keys else val.items()
            lines = []
            for k, v in items:
                key_str = f"{json.dumps(k, ensure_ascii=False)}: "
                val_str = _render(v, level + 1, prefix_len=len(key_str))
                lines.append(f"{child_pad}{key_str}{val_str}")
            return "{\n" + ",\n".join(lines) + f"\n{pad}}}"

        return json.dumps(val, ensure_ascii=False)

    return _render(data, 0) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Format JSON with short objects/arrays collapsed onto one line.")
    parser.add_argument("files", nargs="*", help="JSON files to format (reads stdin if omitted)")
    parser.add_argument("-i", "--in-place", action="store_true", help="Rewrite files in place")
    parser.add_argument("--check", action="store_true", help="Exit with status 1 if any input would change")
    parser.add_argument(
        "--stdin-filename",
        default=None,
        help="Filename to display in error messages when reading from stdin",
    )
    parser.add_argument("--indent", type=int, default=2, help="Spaces per indentation level (default: 2)")
    parser.add_argument("-w", "--width", type=int, default=100, help="Max line width for inline containers (default: 100)")
    parser.add_argument("--max-inline-keys", type=int, default=2, help="Max keys for an inline object (default: 2)")
    parser.add_argument("--sort-keys", action="store_true", help="Sort object keys alphabetically")
    args = parser.parse_args(argv)

    def fmt(raw: str) -> str:
        return format_json(
            json.loads(raw),
            indent=args.indent,
            max_width=args.width,
            max_inline_keys=args.max_inline_keys,
            sort_keys=args.sort_keys,
        )

    if not args.files:
        label = args.stdin_filename or "<stdin>"
        try:
            raw = sys.stdin.buffer.read().decode("utf-8")
            formatted = fmt(raw)
        except UnicodeDecodeError as err:
            print(f"{label}: invalid UTF-8: {err}", file=sys.stderr)
            return 2
        except json.JSONDecodeError as err:
            print(f"{label}: invalid JSON: {err}", file=sys.stderr)
            return 2
        if args.check:
            if raw != formatted:
                print(f"{label}: needs formatting", file=sys.stderr)
                return 1
            return 0
        sys.stdout.write(formatted)
        return 0

    unformatted: list[str] = []
    invalid = False
    for name in args.files:
        path = Path(name)
        try:
            raw = path.read_text(encoding="utf-8")
            formatted = fmt(raw)
        except UnicodeDecodeError as err:
            print(f"{name}: invalid UTF-8: {err}", file=sys.stderr)
            invalid = True
            continue
        except json.JSONDecodeError as err:
            print(f"{name}: invalid JSON: {err}", file=sys.stderr)
            invalid = True
            continue

        if raw != formatted:
            unformatted.append(name)
            if args.check:
                print(f"{name}: needs formatting", file=sys.stderr)
            elif args.in_place:
                path.write_text(formatted, encoding="utf-8")
        if not args.in_place and not args.check:
            sys.stdout.write(formatted)

    if args.check and unformatted:
        fix_cmd = " ".join(shlex.quote(name) for name in unformatted)
        print(f"Run `python3 .github/fmt_json.py -i {fix_cmd}` to format.", file=sys.stderr)

    if invalid:
        return 2
    if args.check and unformatted:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
