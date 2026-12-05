#!/usr/bin/env python3
"""A small ccmake-style editor and generator for Linux kernel .config files.

Interactive:
    python3 kconfig_tui.py
Batch generation:
    python3 kconfig_tui.py --profile diagnostics --set CONFIG_IPV6=y \
        --output generated.config

The input file is never modified implicitly. Unmanaged lines and their order are
preserved; changes are written atomically to the selected output path.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


SYMBOL_RE = re.compile(r"^CONFIG_[A-Z0-9_]+$")
SET_RE = re.compile(r"^(CONFIG_[A-Z0-9_]+)=(.*)$")
UNSET_RE = re.compile(r"^# (CONFIG_[A-Z0-9_]+) is not set$")


class ConfigError(ValueError):
    """A user-correctable configuration error."""


@dataclass
class Option:
    name: str
    value: str
    kind: str
    line_no: int


@dataclass(frozen=True)
class Issue:
    severity: str
    message: str


PROFILES = OrderedDict(
    [
        (
            "diagnostics",
            {
                "description": "恢复内核日志与动态调试，适合排障",
                "values": {
                    "CONFIG_PRINTK": "y",
                    "CONFIG_PRINTK_TIME": "y",
                    "CONFIG_EARLY_PRINTK": "y",
                    "CONFIG_DYNAMIC_DEBUG": "y",
                },
            },
        ),
        (
            "ipv6",
            {
                "description": "启用 IPv6、策略路由和多路径路由基础项",
                "values": {
                    "CONFIG_IPV6": "y",
                    "CONFIG_IPV6_MULTIPLE_TABLES": "y",
                    "CONFIG_IPV6_MROUTE": "y",
                },
            },
        ),
        (
            "vm-guest",
            {
                "description": "补回 KVM 客户机与 VirtIO 启动、网络和串口支持",
                "values": {
                    "CONFIG_HYPERVISOR_GUEST": "y",
                    "CONFIG_PARAVIRT": "y",
                    "CONFIG_KVM_GUEST": "y",
                    "CONFIG_VIRTIO": "y",
                    "CONFIG_VIRTIO_PCI": "y",
                    "CONFIG_VIRTIO_BLK": "y",
                    "CONFIG_VIRTIO_NET": "y",
                    "CONFIG_SCSI_VIRTIO": "y",
                    "CONFIG_VIRTIO_CONSOLE": "y",
                },
            },
        ),
    ]
)

CATEGORY_RULES = [
    ("日志与调试", ("CONFIG_PRINTK", "CONFIG_EARLY_PRINTK", "CONFIG_DEBUG", "CONFIG_DYNAMIC_DEBUG", "CONFIG_KPROBE", "CONFIG_FTRACE", "CONFIG_BPF")),
    ("安全与加固", ("CONFIG_SECURITY", "CONFIG_CFI", "CONFIG_LTO", "CONFIG_STACK", "CONFIG_FORTIFY", "CONFIG_KASAN", "CONFIG_KFENCE", "CONFIG_MODULE_SIG", "CONFIG_IMA", "CONFIG_EVM", "CONFIG_RANDOM", "CONFIG_INIT_ON", "CONFIG_HARDENED", "CONFIG_SLAB", "CONFIG_SLUB")),
    ("IPv4/IPv6 与网络", ("CONFIG_INET", "CONFIG_IP", "CONFIG_NET", "CONFIG_TCP", "CONFIG_UDP", "CONFIG_BRIDGE", "CONFIG_BONDING", "CONFIG_VLAN", "CONFIG_NF_", "CONFIG_NFT", "CONFIG_XFRM")),
    ("虚拟化", ("CONFIG_KVM", "CONFIG_VIRT", "CONFIG_VHOST", "CONFIG_VFIO", "CONFIG_XEN", "CONFIG_HYPERV", "CONFIG_VMWARE", "CONFIG_PARAVIRT", "CONFIG_HYPERVISOR")),
    ("存储与文件系统", ("CONFIG_SCSI", "CONFIG_NVME", "CONFIG_ATA", "CONFIG_MD", "CONFIG_DM_", "CONFIG_EXT", "CONFIG_XFS", "CONFIG_BTRFS", "CONFIG_NFS", "CONFIG_CIFS", "CONFIG_MTD", "CONFIG_MMC", "CONFIG_BLK")),
    ("处理器与内存", ("CONFIG_CPU", "CONFIG_SMP", "CONFIG_NR_CPUS", "CONFIG_X86", "CONFIG_MMU", "CONFIG_MEMORY", "CONFIG_TRANSPARENT_HUGEPAGE", "CONFIG_COMPACTION", "CONFIG_SWAP")),
    ("设备与总线", ("CONFIG_PCI", "CONFIG_USB", "CONFIG_I2C", "CONFIG_SPI", "CONFIG_GPIO", "CONFIG_HID", "CONFIG_INPUT", "CONFIG_DRM", "CONFIG_FB", "CONFIG_SOUND", "CONFIG_SND")),
]


def normalize_symbol(name: str) -> str:
    name = name.strip().upper()
    if not name.startswith("CONFIG_"):
        name = f"CONFIG_{name}"
    if not SYMBOL_RE.fullmatch(name):
        raise ConfigError(f"无效符号名: {name}")
    return name


def infer_kind(value: str) -> str:
    if value == "m":
        return "tristate"
    if value in ("y", "n"):
        return "bool"
    if len(value) >= 2 and value.startswith('"') and value.endswith('"'):
        return "string"
    if re.fullmatch(r"-?0[xX][0-9a-fA-F]+", value):
        return "hex"
    if re.fullmatch(r"-?[0-9]+", value):
        return "number"
    return "raw"


class KernelConfig:
    def __init__(self, lines: list[str], newline: str = "\n", final_newline: bool = True):
        self.lines = lines
        self.newline = newline
        self.final_newline = final_newline
        self.options: OrderedDict[str, Option] = OrderedDict()
        self._parse()
        self.original_values = {name: option.value for name, option in self.options.items()}
        self.original_lines = self.lines.copy()

    @classmethod
    def load(cls, path: Path) -> "KernelConfig":
        try:
            data = path.read_bytes()
        except OSError as exc:
            raise ConfigError(f"无法读取 {path}: {exc}") from exc
        if not data:
            raise ConfigError(f"配置为空: {path}")
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ConfigError(f"配置不是 UTF-8 文本: {path}") from exc
        newline = "\r\n" if b"\r\n" in data else "\n"
        return cls(text.splitlines(), newline, data.endswith((b"\n", b"\r")))

    def _parse(self) -> None:
        for line_no, line in enumerate(self.lines):
            match = SET_RE.match(line)
            if match:
                name, value = match.groups()
            else:
                match = UNSET_RE.match(line)
                if not match:
                    continue
                name, value = match.group(1), "n"
            if name in self.options:
                raise ConfigError(f"配置中存在重复符号: {name}")
            self.options[name] = Option(name, value, infer_kind(value), line_no)

    def get(self, name: str) -> str:
        return self.options[normalize_symbol(name)].value

    def set(self, name: str, value: str, allow_new: bool = False) -> None:
        name = normalize_symbol(name)
        if "\n" in value or "\r" in value:
            raise ConfigError("配置值不能包含换行")
        option = self.options.get(name)
        if option is None:
            if not allow_new:
                raise ConfigError(f"底稿中不存在 {name}；确认拼写后可使用 --allow-new")
            self.lines.append(f"# {name} is not set")
            option = Option(name, "n", "bool", len(self.lines) - 1)
            self.options[name] = option
            self.original_values.setdefault(name, "n")

        value = value.strip()
        if option.kind in ("bool", "tristate"):
            if value not in ("y", "m", "n"):
                raise ConfigError(f"{name} 只接受 y、m 或 n")
        elif option.kind == "string":
            if not (len(value) >= 2 and value.startswith('"') and value.endswith('"')):
                value = json.dumps(value, ensure_ascii=False)
            else:
                try:
                    json.loads(value)
                except json.JSONDecodeError as exc:
                    raise ConfigError(f"{name} 的字符串引号或转义无效") from exc
        elif option.kind == "number" and not re.fullmatch(r"-?[0-9]+", value):
            raise ConfigError(f"{name} 需要十进制整数")
        elif option.kind == "hex" and not re.fullmatch(r"-?0[xX][0-9a-fA-F]+", value):
            raise ConfigError(f"{name} 需要十六进制整数")
        elif not value:
            raise ConfigError(f"{name} 的值不能为空")

        option.value = value
        if value == "n":
            rendered = f"# {name} is not set"
        else:
            rendered = f"{name}={value}"
        self.lines[option.line_no] = rendered

    def apply_profile(self, profile_name: str, allow_new: bool = False) -> list[str]:
        try:
            profile = PROFILES[profile_name]
        except KeyError as exc:
            raise ConfigError(f"未知配置档案: {profile_name}") from exc
        missing = []
        for name, value in profile["values"].items():
            if name not in self.options and not allow_new:
                missing.append(name)
                continue
            self.set(name, value, allow_new=allow_new)
        return missing

    def reset(self) -> None:
        self.lines = self.original_lines.copy()
        self.options = OrderedDict()
        self._parse()

    def changes(self) -> list[tuple[str, str, str]]:
        return [
            (name, self.original_values.get(name, "n"), option.value)
            for name, option in self.options.items()
            if self.original_values.get(name, "n") != option.value
        ]

    def mark_saved(self) -> None:
        self.original_values = {name: option.value for name, option in self.options.items()}
        self.original_lines = self.lines.copy()

    def validate(self) -> list[Issue]:
        issues: list[Issue] = []

        def enabled(name: str) -> bool:
            option = self.options.get(name)
            return bool(option and option.value in ("y", "m"))

        requirements = {
            "CONFIG_IPV6": (("CONFIG_INET",), ()),
            "CONFIG_CFI_CLANG": ((), ("CONFIG_LTO_CLANG_THIN", "CONFIG_LTO_CLANG_FULL")),
            "CONFIG_VIRTIO_PCI": (("CONFIG_VIRTIO", "CONFIG_PCI"), ()),
            "CONFIG_VIRTIO_BLK": (("CONFIG_VIRTIO",), ()),
            "CONFIG_VIRTIO_NET": (("CONFIG_VIRTIO",), ()),
            "CONFIG_SCSI_VIRTIO": (("CONFIG_VIRTIO", "CONFIG_SCSI"), ()),
            "CONFIG_VIRTIO_CONSOLE": (("CONFIG_VIRTIO",), ()),
            "CONFIG_KVM_GUEST": (("CONFIG_HYPERVISOR_GUEST",), ()),
            "CONFIG_DYNAMIC_DEBUG": (("CONFIG_PRINTK",), ()),
        }
        for name, (all_parents, any_parents) in requirements.items():
            if not enabled(name):
                continue
            for parent in all_parents:
                if not enabled(parent):
                    issues.append(Issue("warning", f"{name} 已启用，但依赖 {parent} 未启用"))
            if any_parents and not any(enabled(parent) for parent in any_parents):
                issues.append(Issue("warning", f"{name} 需要以下任一项: {', '.join(any_parents)}"))

        for group in (
            ("CONFIG_LTO_NONE", "CONFIG_LTO_CLANG_THIN", "CONFIG_LTO_CLANG_FULL"),
            ("CONFIG_CC_IS_GCC", "CONFIG_CC_IS_CLANG"),
        ):
            selected = [name for name in group if self.options.get(name) and self.options[name].value == "y"]
            if len(selected) > 1:
                issues.append(Issue("error", f"互斥项同时为 y: {', '.join(selected)}"))
        if self.options.get("CONFIG_PRINTK") and self.options["CONFIG_PRINTK"].value == "n":
            if enabled("CONFIG_PANIC_ON_OOPS"):
                issues.append(Issue("info", "PRINTK=n 且 PANIC_ON_OOPS=y：故障可能静默重启，请确保看门狗可用"))
        return issues

    def save(self, path: Path, backup: bool = True) -> Path | None:
        path = path.expanduser().resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        backup_path = None
        if path.exists() and backup:
            backup_path = path.with_name(f"{path.name}.bak")
            counter = 1
            while backup_path.exists():
                backup_path = path.with_name(f"{path.name}.bak{counter}")
                counter += 1
            shutil.copy2(path, backup_path)

        text = self.newline.join(self.lines) + (self.newline if self.final_newline else "")
        descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as stream:
                stream.write(text)
                stream.flush()
                os.fsync(stream.fileno())
            if path.exists():
                os.chmod(temporary_name, path.stat().st_mode)
            os.replace(temporary_name, path)
        except Exception:
            try:
                os.unlink(temporary_name)
            except OSError:
                pass
            raise
        self.mark_saved()
        return backup_path


def categorize(name: str) -> str:
    for category, prefixes in CATEGORY_RULES:
        if name.startswith(prefixes):
            return category
    return "其他配置"


def category_names(config: KernelConfig) -> list[str]:
    present = {categorize(name) for name in config.options}
    return [name for name, _ in CATEGORY_RULES if name in present] + (["其他配置"] if "其他配置" in present else [])


def parse_assignment(assignment: str) -> tuple[str, str]:
    name, separator, value = assignment.partition("=")
    if not separator or not name.strip():
        raise ConfigError(f"--set 需要 CONFIG_NAME=VALUE: {assignment}")
    return normalize_symbol(name), value


def print_issues(issues: Iterable[Issue]) -> tuple[int, int]:
    errors = warnings = 0
    labels = {"error": "错误", "warning": "警告", "info": "提示"}
    for issue in issues:
        errors += issue.severity == "error"
        warnings += issue.severity == "warning"
        print(f"[{labels[issue.severity]}] {issue.message}", file=sys.stderr)
    return errors, warnings


def run_tui(config: KernelConfig, output: Path, allow_new: bool) -> int:
    try:
        import curses
    except ImportError as exc:
        raise ConfigError("交互界面需要 curses；Linux 可安装 python3-curses，也可使用 --profile/--set 批处理模式") from exc

    class Editor:
        def __init__(self, screen):
            self.screen = screen
            self.view = "categories"
            self.selected = 0
            self.offset = 0
            self.category = ""
            self.search = ""
            self.status = "方向键移动，Enter 打开，/ 搜索，p 档案，s 保存，q 退出，? 帮助"
            self.saved_output = None
            curses.curs_set(0)
            curses.use_default_colors()

        def rows(self) -> list[str]:
            if self.view == "categories":
                return category_names(config)
            names = [name for name in config.options if categorize(name) == self.category]
            if self.search:
                folded = self.search.casefold()
                names = [name for name in names if folded in name.casefold() or folded in config.options[name].value.casefold()]
            return names

        def clamp(self, height: int) -> None:
            rows = self.rows()
            self.selected = max(0, min(self.selected, len(rows) - 1))
            visible = max(1, height - 4)
            if self.selected < self.offset:
                self.offset = self.selected
            elif self.selected >= self.offset + visible:
                self.offset = self.selected - visible + 1
            self.offset = max(0, min(self.offset, max(0, len(rows) - visible)))

        def text(self, y: int, x: int, value: str, attr: int = 0) -> None:
            height, width = self.screen.getmaxyx()
            if 0 <= y < height and x < width:
                self.screen.addnstr(y, x, value, max(0, width - x - 1), attr)

        def draw(self) -> None:
            self.screen.erase()
            height, width = self.screen.getmaxyx()
            self.clamp(height)
            title = "Kernel Config Studio"
            if self.view == "options":
                title += f" / {self.category}"
                if self.search:
                    title += f" / 过滤: {self.search}"
            self.text(0, 0, title, curses.A_REVERSE)
            self.text(1, 0, f"配置项 {len(config.options)} | 未保存修改 {len(config.changes())} | 输出 {output}")
            rows = self.rows()
            visible = max(1, height - 4)
            for screen_row, index in enumerate(range(self.offset, min(len(rows), self.offset + visible)), start=2):
                name = rows[index]
                attr = curses.A_REVERSE if index == self.selected else 0
                if self.view == "categories":
                    count = sum(1 for symbol in config.options if categorize(symbol) == name)
                    line = f"  {name:<24} {count:>5} 项"
                else:
                    option = config.options[name]
                    marker = " " if option.value == "n" else option.value
                    line = f"[{marker}] {name}"
                    if option.kind not in ("bool", "tristate"):
                        line += f" = {option.value}"
                self.text(screen_row, 0, f"{line:<{max(1, width - 1)}}", attr)
            self.text(height - 1, 0, self.status, curses.A_BOLD)
            self.screen.refresh()

        def prompt(self, label: str) -> str | None:
            height, width = self.screen.getmaxyx()
            curses.echo()
            curses.curs_set(1)
            self.screen.move(height - 1, 0)
            self.screen.clrtoeol()
            prefix = label
            self.text(height - 1, 0, prefix)
            self.screen.refresh()
            try:
                data = self.screen.getstr(height - 1, min(width - 2, len(prefix)), max(1, width - len(prefix) - 1))
                return data.decode("utf-8", errors="replace")
            except (curses.error, KeyboardInterrupt):
                return None
            finally:
                curses.noecho()
                curses.curs_set(0)

        def confirm(self, question: str) -> bool:
            answer = self.prompt(f"{question} [y/N] ")
            return bool(answer and answer.lower() == "y")

        def open_category(self) -> None:
            rows = self.rows()
            if not rows:
                return
            self.category = rows[self.selected]
            self.view = "options"
            self.selected = self.offset = 0
            self.search = ""

        def edit_option(self, explicit: str | None = None) -> None:
            rows = self.rows()
            if not rows:
                return
            name = rows[self.selected]
            option = config.options[name]
            value = explicit
            if value == "cycle":
                value = {"n": "y", "y": "m" if option.kind == "tristate" else "n", "m": "n"}[option.value]
            if value is None:
                if option.kind in ("bool", "tristate"):
                    value = "cycle"
                    return self.edit_option(value)
                answer = self.prompt(f"{name} = ", "")
                if answer is None:
                    return
                value = answer
            try:
                config.set(name, value, allow_new=allow_new)
                self.status = f"已设置 {name}={value}"
            except ConfigError as exc:
                self.status = str(exc)

        def choose_profile(self) -> None:
            names = list(PROFILES)
            selected = 0
            while True:
                self.screen.erase()
                self.text(0, 0, "选择配置档案（覆盖到底稿上）", curses.A_REVERSE)
                for index, name in enumerate(names, start=2):
                    attr = curses.A_REVERSE if index - 2 == selected else 0
                    self.text(index, 0, f"{name:<16} {PROFILES[name]['description']}", attr)
                self.text(len(names) + 3, 0, "Enter 应用；Esc/q 返回")
                self.screen.refresh()
                key = self.screen.get_wch()
                if key in (curses.KEY_UP, "k"):
                    selected = (selected - 1) % len(names)
                elif key in (curses.KEY_DOWN, "j"):
                    selected = (selected + 1) % len(names)
                elif key in ("\n", "\r", curses.KEY_ENTER):
                    name = names[selected]
                    missing = config.apply_profile(name, allow_new=allow_new)
                    self.status = f"已应用 {name}，当前修改 {len(config.changes())} 项"
                    if missing:
                        self.status += f"；跳过 {len(missing)} 个底稿缺失项"
                    return
                elif key in (27, "q"):
                    return

        def save(self) -> None:
            issues = config.validate()
            if any(issue.severity == "error" for issue in issues):
                self.status = "存在互斥配置错误，按 c 查看详情"
                return
            answer = self.prompt(f"保存到 [{output}]: ")
            if answer is None:
                self.status = "已取消保存"
                return
            destination = Path(answer.strip()) if answer.strip() else output
            if destination.exists() and not self.confirm(f"{destination} 已存在，备份并覆盖？"):
                self.status = "已取消保存"
                return
            try:
                backup = config.save(destination)
                self.saved_output = destination
                self.status = f"已保存 {destination}" + (f"；备份 {backup}" if backup else "")
            except OSError as exc:
                self.status = f"保存失败: {exc}"

        def show_issues(self) -> None:
            issues = config.validate()
            lines = [f"[{issue.severity}] {issue.message}" for issue in issues] or ["未发现问题。仍建议在源码树运行 make olddefconfig。"]
            self.show_text("配置检查", lines)

        def show_text(self, title: str, lines: list[str]) -> None:
            offset = 0
            while True:
                self.screen.erase()
                height, _ = self.screen.getmaxyx()
                self.text(0, 0, title, curses.A_REVERSE)
                for index, line in enumerate(lines[offset : offset + height - 2], start=1):
                    self.text(index, 0, line)
                self.text(height - 1, 0, "方向键滚动，q/Esc 返回")
                self.screen.refresh()
                key = self.screen.get_wch()
                if key in ("q", 27):
                    return
                if key in (curses.KEY_DOWN, "j"):
                    offset = min(max(0, len(lines) - 1), offset + 1)
                elif key in (curses.KEY_UP, "k"):
                    offset = max(0, offset - 1)

        def help(self) -> None:
            self.show_text("按键帮助", [
                "方向键 / j k：移动；Enter：打开分类或编辑当前项",
                "空格：切换 y/m/n；y、m、n：直接设置；e：编辑字符串或数值",
                "/：在当前分类搜索；Esc：返回分类；p：应用配置档案",
                "c：检查依赖与互斥项；s：原子保存；q：返回或退出",
                "注意：此工具不替代 Kconfig 依赖求解，生成后请运行 make olddefconfig。",
            ])

        def run(self) -> int:
            while True:
                self.draw()
                key = self.screen.get_wch()
                rows = self.rows()
                if key in (curses.KEY_UP, "k"):
                    self.selected = max(0, self.selected - 1)
                elif key in (curses.KEY_DOWN, "j"):
                    self.selected = min(max(0, len(rows) - 1), self.selected + 1)
                elif key == curses.KEY_PPAGE:
                    self.selected = max(0, self.selected - 10)
                elif key == curses.KEY_NPAGE:
                    self.selected = min(max(0, len(rows) - 1), self.selected + 10)
                elif key in (curses.KEY_HOME, "g"):
                    self.selected = 0
                elif key in (curses.KEY_END, "G"):
                    self.selected = max(0, len(rows) - 1)
                elif key in ("\n", "\r", curses.KEY_ENTER):
                    self.open_category() if self.view == "categories" else self.edit_option()
                elif self.view == "options" and key in (" ", "y", "m", "n", "e"):
                    self.edit_option("cycle" if key == " " else None if key == "e" else key)
                elif key == "/":
                    if self.view == "categories":
                        self.category = category_names(config)[self.selected]
                        self.view = "options"
                        self.selected = self.offset = 0
                    answer = self.prompt("搜索: ")
                    if answer is not None:
                        self.search = answer.strip()
                        self.selected = self.offset = 0
                elif key == "p":
                    self.choose_profile()
                elif key == "c":
                    self.show_issues()
                elif key == "s":
                    self.save()
                elif key == "?":
                    self.help()
                elif key in (27, curses.KEY_BACKSPACE) and self.view == "options":
                    self.view = "categories"
                    self.selected = self.offset = 0
                elif key == "q":
                    if self.view == "options":
                        self.view = "categories"
                        self.selected = self.offset = 0
                    elif not config.changes() or self.confirm("有未保存修改，确认退出？"):
                        return 0
                elif key == curses.KEY_RESIZE:
                    continue

    return curses.wrapper(lambda screen: Editor(screen).run())


def build_parser() -> argparse.ArgumentParser:
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="ccmake 风格的 Linux 内核 .config 编辑器与生成器")
    parser.add_argument("-i", "--input", type=Path, default=root / ".config", help="底稿路径（默认仓库 .config）")
    parser.add_argument("-o", "--output", type=Path, default=root / "generated.config", help="输出路径（默认 generated.config）")
    parser.add_argument("--profile", action="append", default=[], help="应用档案，可重复或用逗号组合")
    parser.add_argument("--set", dest="assignments", action="append", default=[], metavar="NAME=VALUE", help="设置符号，可重复")
    parser.add_argument("--allow-new", action="store_true", help="允许添加底稿中不存在的符号")
    parser.add_argument("--list", action="store_true", help="列出配置后不进入界面、不保存")
    parser.add_argument("--search", default="", help="配合 --list 过滤符号和值")
    parser.add_argument("--profiles", action="store_true", help="列出配置档案")
    parser.add_argument("--check", action="store_true", help="检查配置但不保存")
    parser.add_argument("--strict", action="store_true", help="检查时把警告也视为失败")
    parser.add_argument("--no-backup", action="store_true", help="覆盖输出前不创建备份")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.profiles:
        for name, profile in PROFILES.items():
            print(f"{name:<16} {profile['description']}")
        return 0
    try:
        config = KernelConfig.load(args.input)
        profile_names = [name.strip() for group in args.profile for name in group.split(",") if name.strip()]
        for name in profile_names:
            missing = config.apply_profile(name, allow_new=args.allow_new)
            for symbol in missing:
                print(f"[警告] 档案 {name} 跳过底稿缺失项 {symbol}", file=sys.stderr)
        for assignment in args.assignments:
            name, value = parse_assignment(assignment)
            config.set(name, value, allow_new=args.allow_new)

        if args.list:
            folded = args.search.casefold()
            for name, option in config.options.items():
                if folded and folded not in name.casefold() and folded not in option.value.casefold():
                    continue
                print(f"{name}={option.value}")
            return 0

        issues = config.validate()
        errors, warnings = print_issues(issues)
        if args.check:
            return 1 if errors or (args.strict and warnings) else 0
        if not profile_names and not args.assignments:
            return run_tui(config, args.output, args.allow_new)
        if errors:
            return 1

        change_count = len(config.changes())
        backup = config.save(args.output, backup=not args.no_backup)
        print(f"已生成 {args.output.resolve()}（修改 {change_count} 项）")
        if backup:
            print(f"原输出已备份到 {backup}")
        print("下一步：在内核源码树中运行 make olddefconfig 以完成真实 Kconfig 依赖归一化。")
        return 0
    except (ConfigError, OSError) as exc:
        print(f"kconfig_tui: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\n已取消", file=sys.stderr)
        raise SystemExit(130)
