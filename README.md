<div align="center">
  <h1>🦊 d-utils</h1>
  <p><strong>Practical tools for a calmer, cleaner Linux workflow.</strong></p>
  <p>Debian 运维小工具 × ccmake 风格内核配置生成器</p>
  <p>
    <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+">
    <img src="https://img.shields.io/badge/Shell-Bash-4EAA25?style=flat-square&logo=gnubash&logoColor=white" alt="Bash">
    <img src="https://img.shields.io/badge/Platform-Debian%20%2F%20Ubuntu-A81D33?style=flat-square&logo=debian&logoColor=white" alt="Debian / Ubuntu">
    <img src="https://img.shields.io/badge/Tests-11%20passing-2EA44F?style=flat-square" alt="11 tests passing">
  </p>
</div>

---

## ✨ What's inside

| Project | What it does | Highlights |
| --- | --- | --- |
| [**super_easy_debian**](d-toolkits/super_easy_debian/) | 日常软件包、源码构建、系统排障与服务管理工具 | 安全安装、构建系统识别、端口与大文件扫描、安全解压 |
| [**kernel-making-profile**](d-toolkits/kernel-making-profile/) | 针对专用物理服务器的内核配置底稿与生成工具 | curses 交互界面、配置档案、依赖预检、原子写入与自动备份 |

## 🚀 Quick start

```bash
git clone https://github.com/PleaseLoveFoxGirl/d-utils.git
cd d-utils
```

### Debian utilities

```bash
cd d-toolkits/super_easy_debian

# 安装到用户目录，无需修改系统命令目录
bash strong.sh --user

# 搜索软件包
getit python dbus

# 系统概览、监听端口与大文件
sysinfo
ports
bigfiles /var -n 20

# 自动识别并构建项目；去掉 --no-install 可执行安装
bu --no-install
```

### Kernel configuration studio

```bash
cd d-toolkits/kernel-making-profile

# 打开类似 ccmake 的交互界面
python3 kconfig_tui.py

# 或直接组合档案生成配置
python3 kconfig_tui.py \
  --profile diagnostics,ipv6,vm-guest \
  --output generated.config
```

内置档案：

- **`diagnostics`** — 恢复内核打印、早期日志与动态调试。
- **`ipv6`** — 恢复 IPv6 核心、多路由表与组播路由。
- **`vm-guest`** — 补回 KVM 客户机与 VirtIO 设备支持。

> 生成后仍需在内核源码树执行 `make olddefconfig`。工具内置检查是预检，不替代真实 Kconfig 依赖求解。

## 🧭 Repository layout

```text
.
├── README.md
└── d-toolkits
    ├── super_easy_debian
    │   ├── strong.sh          # 可重复、安全的符号链接安装器
    │   ├── bu                 # 多构建系统入口
    │   ├── supers.py          # APT 软件包搜索
    │   ├── sysinfo / ports / bigfiles / extract
    │   └── tests
    └── kernel-making-profile
        ├── .config            # 原始物理服务器配置底稿
        ├── kconfig_tui.py     # 交互式与批处理配置生成器
        └── tests
```

## 🛡️ Safety by default

- 安装器不使用 `chmod 777`，不覆盖已有普通文件或外部符号链接。
- 软件包搜索不经过 Shell 拼接；关键脚本启用严格错误处理。
- 解压器拒绝绝对路径、`..` 路径穿越及压缩包链接条目。
- 内核底稿不会被隐式覆盖；输出采用同目录原子替换，覆盖前保留备份。
- 危险清理命令增加根目录保护、范围限制或显式确认。

## ✅ Verification

```bash
python3 d-toolkits/super_easy_debian/tests/test_supers.py
python3 d-toolkits/super_easy_debian/tests/test_tools.py
python3 -m unittest discover -s d-toolkits/kernel-making-profile/tests -v
```

当前回归测试覆盖软件包搜索、配置解析与生成、备份、档案组合、大文件扫描和安全解压。实际 APT、systemd、内核依赖归一化与编译仍应在目标 Linux 环境验证。

## 📄 Licenses

两个项目保留各自原有许可证：

- `super_easy_debian`：Apache License 2.0
- `kernel-making-profile`：GNU General Public License v3.0

---

<div align="center">
  <sub>Small tools. Explicit behavior. Fewer surprises.</sub>
</div>
