#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
PREFIX="/usr/local/bin"
ACTION="install"
DRY_RUN=0

usage() {
    cat <<'EOF'
用法: bash strong.sh [选项]
  --user            安装到 ~/.local/bin
  --prefix DIR      安装到指定目录
  --uninstall       移除由本脚本创建的符号链接
  --dry-run         只显示操作，不修改文件
  -h, --help        显示帮助

默认安装到 /usr/local/bin；普通用户安装系统目录时可能需要 sudo。
EOF
}

while (($#)); do
    case "$1" in
        --user) PREFIX="$HOME/.local/bin"; shift ;;
        --prefix)
            [[ $# -ge 2 ]] || { echo "--prefix 需要目录参数" >&2; exit 2; }
            PREFIX="$2"
            shift 2
            ;;
        --uninstall) ACTION="uninstall"; shift ;;
        --dry-run) DRY_RUN=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) echo "未知选项: $1" >&2; usage >&2; exit 2 ;;
    esac
done

COMMANDS=(
    aclean bu clean clean-dw clean-rdw ds full-dw gclone getit gu
    killzip kz l ll mkcert rrmm senable sdisable supers.py
    sysinfo ports extract bigfiles
)

run() {
    if ((DRY_RUN)); then
        printf '[dry-run]'
        printf ' %q' "$@"
        printf '\n'
    else
        "$@"
    fi
}

failures=0
for name in "${COMMANDS[@]}"; do
    source_file="$SCRIPT_DIR/$name"
    target="$PREFIX/$name"
    if [[ ! -f "$source_file" ]]; then
        echo "跳过缺失文件: $source_file" >&2
        continue
    fi

    if [[ "$ACTION" == "uninstall" ]]; then
        if [[ -L "$target" ]] && [[ "$(readlink -f -- "$target")" == "$(readlink -f -- "$source_file")" ]]; then
            run rm -- "$target"
            echo "已移除 $target"
        elif [[ -e "$target" || -L "$target" ]]; then
            echo "保留非本仓库链接: $target"
        fi
        continue
    fi

    if ((DRY_RUN)); then
        run mkdir -p -- "$PREFIX"
    elif [[ ! -d "$PREFIX" ]]; then
        mkdir -p -- "$PREFIX"
    fi
    if [[ ! -w "$PREFIX" ]] && (( ! DRY_RUN )); then
        echo "目录不可写: $PREFIX（可使用 sudo 或 --user）" >&2
        exit 1
    fi

    run chmod u+x -- "$source_file"
    if [[ -L "$target" ]]; then
        if [[ "$(readlink -f -- "$target")" != "$(readlink -f -- "$source_file")" ]]; then
            echo "拒绝覆盖指向其他位置的链接: $target" >&2
            failures=1
            continue
        fi
        run ln -sfn -- "$source_file" "$target"
    elif [[ -e "$target" ]]; then
        echo "拒绝覆盖已有文件: $target" >&2
        failures=1
        continue
    else
        run ln -s -- "$source_file" "$target"
    fi
    echo "已链接 $target -> $source_file"
done

if ((failures)); then
    echo "部分命令未安装，请处理上述冲突后重试。" >&2
    exit 1
fi
if [[ "$PREFIX" == "$HOME/.local/bin" && ":$PATH:" != *":$PREFIX:"* ]]; then
    echo "提示: 请将 $PREFIX 加入 PATH。"
fi
