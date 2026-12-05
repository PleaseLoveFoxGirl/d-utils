#!/usr/bin/env python3
"""Search Debian packages without invoking a shell."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class Package:
    name: str
    description: str


def positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("必须是大于 0 的整数")
    return number


def search_packages(keyword: str, name_filter: str = "", names_only: bool = False) -> list[Package]:
    if not keyword.strip():
        raise ValueError("搜索关键词不能为空")
    if keyword.startswith("-"):
        raise ValueError("搜索关键词不能以 '-' 开头")

    command = ["apt-cache", "search"]
    if names_only:
        command.append("--names-only")
    command.append(keyword)

    try:
        result = subprocess.run(
            command,
            check=False,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except FileNotFoundError as exc:
        raise RuntimeError("未找到 apt-cache，请在 Debian/Ubuntu 系统上运行") from exc

    if result.returncode != 0:
        message = result.stderr.strip() or "apt-cache search 执行失败"
        raise RuntimeError(message)

    folded_filter = name_filter.casefold()
    packages: list[Package] = []
    seen: set[str] = set()
    for raw_line in result.stdout.splitlines():
        line = raw_line.strip()
        if not line or (folded_filter and folded_filter not in line.casefold()):
            continue
        name, separator, description = line.partition(" - ")
        if not separator:
            name, _, description = line.partition(" ")
        name = name.strip()
        if not name or name in seen:
            continue
        seen.add(name)
        packages.append(Package(name, description.strip()))
    return packages


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="搜索 APT 软件包，可选地用第二个关键词过滤名称和描述。"
    )
    parser.add_argument("keyword", help="apt-cache 搜索关键词")
    parser.add_argument("name_filter", nargs="?", default="", help="二次过滤关键词（可选）")
    parser.add_argument("--names-only", action="store_true", help="只搜索软件包名称")
    parser.add_argument("-n", "--limit", type=positive_int, help="最多输出多少条结果")
    parser.add_argument("--json", action="store_true", help="以 JSON 数组输出")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        packages = search_packages(args.keyword, args.name_filter, args.names_only)
    except (ValueError, RuntimeError) as exc:
        print(f"supers: {exc}", file=sys.stderr)
        return 1

    if args.limit is not None:
        packages = packages[: args.limit]

    if args.json:
        print(json.dumps([package.__dict__ for package in packages], ensure_ascii=False, indent=2))
    else:
        for package in packages:
            print(f"{package.name}\t{package.description}" if package.description else package.name)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\n已取消", file=sys.stderr)
        raise SystemExit(130)
