# super_easy_debian

一组面向 Debian / Ubuntu 的轻量命令行工具。当前版本重点加强了参数校验、错误传播、路径引用、重复执行安全性，并新增了系统排障和压缩包处理工具。

## 安装

```bash
bash strong.sh --user          # 安装到 ~/.local/bin
bash strong.sh --dry-run --user
sudo bash strong.sh            # 安装到 /usr/local/bin
bash strong.sh --user --uninstall
```

安装器只创建指向仓库的符号链接，不再使用 `chmod 777`，也不会覆盖已有普通文件或指向其他位置的链接。`--user` 安装后，请确认 `~/.local/bin` 已加入 `PATH`。

## 软件包与源码

```bash
getit nginx                   # 搜索软件包
getit python dbus             # 在结果名称和描述中二次过滤
getit python --names-only -n 20 --json

clean-dw PKG...               # 安装，不包含推荐和 suggested 包
full-dw PKG...                # 完整安装
clean-rdw PKG...              # 重新安装
aclean                        # 自动移除无用包并清理 APT 缓存
ds SOURCE_PKG...              # 优先克隆 Vcs-Git，失败时回退 apt-get source
```

`getit` 直接执行 `apt-cache`，不再经过 Shell 拼接；APT 不存在或返回错误时会给出明确错误。普通用户执行安装和清理命令时通过 `sudo` 提权。

## 构建工具

```bash
bu                            # 自动识别并构建、安装
bu --no-install               # 只构建
bu --no-clean -j 8            # 增量构建
bu --build-dir out -- -DCMAKE_BUILD_TYPE=Release
bu --no-submodules            # 不初始化 Git 子模块
```

支持 Autotools、CMake、Meson、纯 Makefile 和 `Makefile.PL`。只初始化一次递归子模块；每类项目只走一条构建路径；并行数可配置；任一步骤失败立即停止。`666` 仍兼容为 `--no-clean`。

辅助命令：

```bash
gu [构建目录]                 # 初始化子模块并创建目录，默认 build_dir_for_build
gclone URL [目录]             # git clone --recursive
clean                         # 清理 Make/CMake/Meson 构建，不删除任意目录
```

## 新增实用命令

```bash
sysinfo                       # 系统、内核、内存、磁盘、网络和高 CPU 进程概览
ports [关键词]                # 查看监听端口，可按进程、地址或端口过滤
bigfiles [目录] [-n 20]       # 找出最大文件，默认不跨挂载点、不跟随符号链接
extract ARCHIVE [目录]        # 安全解压 tar/tar.gz/tar.xz/zip 等
extract ARCHIVE --list        # 只查看 tar/zip 内容
```

`extract` 会拒绝绝对路径、包含 `..` 的路径和 tar/zip 链接条目；目标目录非空时需要显式 `--force`。7z/rar 通过系统 `7z` 处理。

## 服务、目录与清理

```bash
senable UNIT...               # daemon-reload 后 enable --now
sdisable UNIT...              # disable --now
killzip [--dry-run] [目录]    # 删除目录顶层的压缩包、源码包和签名
rrmm [--yes] [目录]           # 清空目录内容，默认需要输入 yes 确认
l / ll [路径]                 # 简洁列表 / 详细列表
```

`rrmm` 拒绝清空 `/` 和 `$HOME`；`killzip` 只处理目录第一层文件，不递归。`rm` 是 `rrmm` 的兼容入口，安装器不会让它覆盖系统 `rm`。

历史上的 `cb*` / `cd*` 文件只是启动子 Shell，无法改变调用者当前目录，因此不再纳入安装器；保留原文件以避免破坏已有工作流。

## 验证

```bash
python3 -m unittest discover -s tests -v
bash -n strong.sh bu clean killzip rrmm sysinfo ports
```

测试不需要真实访问 APT。实际安装、systemd 操作和内核/项目构建仍应在目标 Debian 环境中验证。
