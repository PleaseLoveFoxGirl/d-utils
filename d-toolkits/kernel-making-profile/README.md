# 内核配置修改说明（Linux/x86 7.3.5）

- 目标文件：`C:\Users\Administrator\Videos\.config`
- 修改前备份：`C:\Users\Administrator\Videos\.config.bak`（原文件 6376 个启用符号，逐字节保留）
- 修改日期：2026-11-21
- 结果统计：启用符号 **6376 → 3486**，共禁用 **2890** 项；行数不变（11580 行）；文件编码与 LF 换行风格保持原样
- 修改方式：全部以 `# CONFIG_X is not set` 形式禁用，未做任何其他改动（字符串/整型参数行一律未动）

---

## 一、禁用整个 IPv6 协议栈（73 项）

全部 IPv6 相关符号清零，包括：

- 核心：`IPV6`、`INET6_AH/ESP/IPCOMP/ESPOFFLOAD/ESPTCP/IP6_TUNNEL/XFRM_TUNNEL/TUNNEL`、`IPV6_MROUTE(+PIMSM)`、`IPV6_MULTIPLE_TABLES/SUBTREES/ROUTER_PREF/ROUTE_INFO/OPTIMISTIC_DAD/SEG6(+SEG6_HMAC)/ILA/VTI/GRE/SIT/FOU/NDISC_DISCOVERS_LINKMTU`
- 防火墙：`IP6_NF_IPTABLES` 全套 14 项、`NF_TABLES_IPV6`、`NFT_REJECT/COMBINE/FIB/..._IPV6`、`NF_DEFRAG/LOG/REJECT/NAT/NAT_MASQ/NAT_REDIRECT_IPV6`
- 桥/其他协议联动：`BRIDGE_EBT_IP6`、`IP_VS_IPV6`、`MPTCP_IPV6`、`AF_RXRPC_IPV6`、`6LOWPAN` 全套（20 项）、`IEEE802154_6LOWPAN`
- 有意保留：`NF_TABLES_INET`（nftables inet 表族）未动；若其依赖 IPv6，下次 `make olddefconfig` 会自动失效，否则继续可用。

IPv4 全栈（iptables/nftables/隧道/CONNTRACK 等）完整保留。

## 二、关闭全部内核打印（32 项）

内核从此**不再产生任何输出**——不是"调低等级"，而是把打印通道本身拆掉：

- 核心开关：`PRINTK`、`PRINTK_TIME`、`PRINTK_EXECUTION_CTX`、`EARLY_PRINTK`、`BOOT_PRINTK_DELAY`、`DYNAMIC_DEBUG`、`DYNAMIC_DEBUG_CORE`（`PRINTK_INDEX/PRINTK_CALLER/KGDB/TEST_DYNAMIC_DEBUG` 本就是 not set）
- 早期/替代控制台：`EFI_EARLYCON`、`SERIAL_EARLYCON`、`TTY_PRINTK`
- 各驱动 DEBUG 与日志开关：`SCSI_LOGGING`、`ATA_VERBOSE_ERROR`、`AIC7XXX/AIC79XX_DEBUG_ENABLE` 与 `_REG_PRETTY_PRINT`、`MLX4_DEBUG`、`INFINIBAND_MTHCA_DEBUG`、`INFINIBAND_IPOIB_DEBUG`、`SFC/SFC_SIENA_MCDI_LOGGING`、`FW_LOADER_DEBUG`、`NFS_DEBUG`、`SUNRPC_DEBUG`、`CIFS_DEBUG`、`OCFS2_DEBUG_MASKLOG`、`DLM_DEBUG`、`PM_DEBUG/PM_ADVANCED_DEBUG/PM_SLEEP_DEBUG`、`USB_ANNOUNCE_NEW_DEVICES`、`MTD_OOPS`、`NETCONSOLE/NETPOLL`（随网络打印链路一并关闭）

**后果（务必知悉）**：
1. `dmesg` 永远为空，串口/EFI/framebuffer 控制台不再收到内核消息；
2. **Oops/panic 完全静默**——死机时屏幕上不会有任何堆栈，只能靠 NMI/看门狗/远程电源判断（看门狗 `ITCO_WDT` 等均已保留）；
3. `earlycon`、`console=` 引导参数全部失效；串口控制台本身（`SERIAL_8250_CONSOLE`）保留在配置中，将来若重新打开 `PRINTK` 无需补配置。

**保留的边界判断**：`SLUB_DEBUG`（内存分配器调试设施，开机参数可选，不主动打印）、`FIX_EARLYCON_MEM`（架构修正项）、`MAGIC_SYSRQ`（紧急操作，非打印）保持原样。若也想关闭，改一行即可。

## 三、禁用与物理服务器无关的设备驱动（约 2785 项）

### 已禁用的大家族
| 类别 | 涉及 |
|---|---|
| 无线/蓝牙 | BT 全家、CFG80211/MAC80211、WLAN 全部厂商（Atheros/Broadcom/Intel/MediaTek/Realtek/Ralink 等，含 MT76x/MT792x 小写库）、WEXT、NFC、RFKILL、6LOWPAN |
| 显卡/显示 | **DRM 全关**（AMDGPU/i915/AST/MGAG200/QXL/VMWGFX…）、AGP、INTEL_GTT、VGA_SWITCHEROO、HDMI、AC97、HSA_AMD、GPU_BUDDY；FB 仅保留 EFI/VESA/Matrox/simple 及其辅助 |
| 音频 | SND 全家（300+，含 SOUNDWIRE）、SOUND |
| 媒体 | MEDIA/VIDEO/DVB/RC/CEC/IR/LIRC/RADIO/SMS/V4L/UVC、USB 电视棒/摄像头/SDR（AirSpy/HackRF） |
| 消费外设 | 触屏、游戏杆/手柄（含力反馈全部子项）、绘图板、UINPUT/UHID、RMI4、大部分 HID（仅留通用+USB HID）、游戏卡设备 |
| USB 杂项 | USB_SERIAL 全家（PL2303/FTDI 等 40+）、ACM、打印机、gadget 全套（DWC2/3/ChipIdea/UDC）、usbmon、USB_TMC、WDM、UVC、USB ATM、蜂窝调制解调器（MBIM/QMI/HSO/Sierra/VL600/IPHETH 等）、消费杂项（LCD/温度计/乐高/验钞器…） |
| IIO 传感器 | IIO 子系统整段（加速度计/陀螺仪/磁力计/ADC/DAC/光感/气压/距离/温度传感器约 250 项，含全部非 IIO 前缀型号） |
| 老式网络 | ARCNET、FDDI、SKFP、WAN/HDLC（PCI200SYN/WANXL/FARSYNC）、ATM（含 USB DSL）、CAN、WWAN/MHI/QRTR/IOSM（5G 模组）、SLIP、PLIP、NET_FAILOVER、VMXNET3、NET_EMATCH_CANID |
| 虚拟机客户机 | **VIRTIO 全家**、XEN 全家、KVM_GUEST、PARAVIRT、Hyper-V（HYPERVISOR_GUEST/VMWARE）、PVPANIC、FW_CFG、VBOXGUEST、SEV_GUEST、TSM(_GUEST/_REPORTS)、VMGENID、9P、VBOXSF、UNACCEPTED_MEMORY、ARCH_CPUIDLE_HALTPOLL、X86_HV_CALLBACK_VECTOR、PCI_XEN、SWIOTLB_XEN、PVH、KVM 虚拟 PTP 时钟 |
| 笔记本/消费平台 | ASUS/ACER/ThinkPad/Lenovo/Sony/Toshiba/Samsung/HP_WMI/HP_ACCEL/HP_BIOSCFG/MSI/LG/Huawei/Xiaomi/Gigabyte/Alienware/Amilo/GPD/Surface/ChromeOS(CROS)/Google/Siemens 工控、INTEL_RST/IPS/OAKTRAIL/CHTWC/SCU/ATOMISP/MEI_TXE/MEI_HDCP、AMD_PMC/MP2、I8K、DELL 笔记本事件类、ACPI_VIDEO/DOCK/BGRT/NHLT/CMPC/TOSHIBA、Macintosh、A11Y 盲文 |
| 存储/卡 | MTD 全家、MMC/SDHCI/MemStick/SDIO_UART、USB gadget 存储、PCMCIA/CardBus 全部 |
| 其他总线/杂项 | FireWire、IrDA、ISDN、电话（PHONE）、业余无线电（HAMRADIO/AX25…）、CAIF/PhonET、IPMI 之外的工控串口（MOXA/NOZOMI/JSM/RP2/8250_CS/MID/DW）、HVC、并口全家（PARPORT/PPDEV/PRINTER）、C2PORT/TIFM/CB710/SSB/BCMA/GNSS/SLIMBUS/I3C/W1/EXTCON/AUXDISPLAY/PHANTOM/IPACK/TELCLOCK/消费 MFD/工业 GPIO/实验室 I2C-SPI/UIO（工业卡）/DW_DMAC/HSU_DMA、消费级 HWMON 约 35 项、PMIC_OPREGION 全套、消费看门狗（IE6XX/SBC_FITPC2/NI903X/NIC7018/PCIPC/USBPC）、Type-C 消费端口芯片（TCPM/FUSB302/TPS6598X/PI3USB30532/DP-AltMode）、STAGING/COMEDI/SPEAKUP/RTL8723BS、Paravirt 时钟依赖项 |

### 刻意保留的服务器核心域
- **存储**：NVMe（含 MULTIPATH/HWMON）、SCSI 全家（MPT3SAS/HPSA/LPFC/QLA/智能阵列/多路径/目标模式）、ATA/AHCI、MD/DM、NVDIMM/pmem/BTT、CXL、USB 存储/UAS、Enclosure 服务
- **网络**：全部以太网 NET_VENDOR_* 驱动、USB 标准网卡（CDC-Ethernet/NCM/EEM、AX88179、RTL8152/8153、LAN78XX、SMSC 等）、IPsec/隧道/nftables(iptables) v4、VXLAN/Geneve/Bonding/OVS/802.1Q、RDMA/InfiniBand（MLX4/MLX5/MTHCA/CXGB/QED）、PTP/DPLL 时钟同步（含 IDT/OCP/DP83640）
- **管理**：IPMI（IPMI_HANDLER/SI/KCS/BT/SSIF/Watchdog/ACPI 联动）、HP iLO、Dell BIOS 管理（SMBIOS/WMI_SYSMAN/RBU/DCDBAS）、Intel PMC/PMT/SST/SDSI/UNCORE/VSEC、TPM（TIS/CRB/真实 I2C/SPI TPM）、EDAC 全套
- **虚拟化宿主**：KVM(=m)+INTEL/AMD/SEV、VHOST 全家、VFIO 全家、VSOCKETS+Loopback+VSOCKMON、IRQ_BYPASS_MANAGER、X86_SGX_KVM、KVM_GUEST_MEMFD
- **外设**：USB xHCI/EHCI/OHCI/UHCI、USB4/Thunderbolt、UCSI Type-C（真实服务器 USB-C）、I2C_I801/SMBus、SPI/PXA、PS/2 键鼠、板载 8250 串口（含控制台）、看门狗（ITCO/NV_TCO/SP5100 等）、服务器温度/电源传感器（Coretemp/DELL_SMM/LM90/ADM1021 等经典型号 + SHT3x/SHT4x 环境探头）
- **防误伤白名单**（已逐一验证未被触碰）：BTRFS_FS、BTT、BTREE、CROSS_MEMORY_ATTACH、MMCONF_FAM10H（AMD 服务器 PCI 配置）、UFS_FS（Unix 文件系统）、FUJITSU_ES（富士通服务器）、KVM_GUEST_MEMFD、ENCLOSURE_SERVICES、HANGCHECK_TIMER、SUNGEM_PHY、SLHC、EEPROM_93CX6/AT24/EE1004、VIDEOMODE_HELPERS、BOOT_VESA_SUPPORT、VGASTATE、APERTURE_HELPERS、SCREEN_INFO、FIRMWARE_EDID、LED_TRIGGER_PHY、IGC_LEDS

## 四、控制台显示路径（DRM 关闭后）

文本/图形控制台走：`VT` + `VGA_CONSOLE`（VGA 文本模式）+ `FRAMEBUFFER_CONSOLE` + `FB_EFI`/`FB_VESA`/`FB_MATROX`/`FB_SIMPLE`（帧缓冲），字体 8x8/8x16/TER16x32 保留。服务器带 Matrox G200 或纯文本 VGA 均正常出画面。

## 五、可回开项（删除而非"没有"）

以下项如果将来需要，把对应行改回 `=y/=m` 即可（均为独立模块，不牵连其他改动）：

- **串口转接器**：`USB_SERIAL_PL2303`、`USB_SERIAL_FTDI_SIO`、`USB_SERIAL_CH341` 等（USB_SERIAL 家族）
- **SD 启动**：`MMC`、`MMC_BLOCK`、`SDHCI(ACPI)`（从 SD 卡引导时）
- **Logitech Unifying 无线键鼠**：`HID_LOGITECH_DJ`（配对器失效时）
- **屏幕朗读**：`SPEAKUP`（终端语音）
- **蓝牙/WiFi/音频**：BT/WLAN/SND 各家族（连服务器域都完整保留，重开即可用）
- **USB 摄像头**：`USB_VIDEO_CLASS`
- **NFS/文件系统调试日志**：`NFS_DEBUG` 等（如需排查）

## 六、注意事项

1. **强烈建议**在内核源码树里执行 `make olddefconfig`（或 `make menuconfig` 后保存）做一次依赖归一化：会自动清除少量因父项被关而变孤儿的行（如 `JFFS2_FS/UBIFS_FS` 依赖已禁的 MTD、已禁无线驱动遗留的字符串参数行），不影响任何保留项。
2. `PRINTK=n` 意味着该内核**仅适合无人值守的专用服务器**用途：排障全靠你保留的 ftrace/kprobe/eBPF（仍在）、EDAC/RAS、IPMI/看门狗，而不是 dmesg。
3. 该配置**不能用于虚拟机里启动**（VIRTIO/XEN/Hyper-V 客户机栈已删），只能跑物理机；KVM 宿主机功能不受影响。
4. 生成物：`.config.bak` 为原始文件；本说明文件记录全部变更口径。

## 七、验证摘要

- 全文件 230+ 条禁用规则模式回扫：**零残留**（仅命中白名单与有意保留项）
- IPv6：文件中不存在任何 `=y/=m` 的 IPv6 相关符号
- 打印：PRINTK 及其家族、earlycon、dynamic debug、各驱动 DEBUG 全部 `is not set`
- 110 个核心保留项逐一核验在位（IPMI/NVMe/SCSI/KVM/VHOST/VFIO/EDAC/TPM/USB4/PTP/DPLL/控制台等）
- 行数 11580 保持不变；仅 `y/m → # is not set` 单向替换

---

# 第二轮修改（2026-11-21，同日）

- 修改前快照：`C:\Users\Administrator\Videos\.config.bak2`（第一轮完成时的状态）
- 本轮共 20 处改动；启用符号 3486 → **3497**；行数 11580 → 11586（新增 6 行）
- **构建命令**：`make LLVM=1 olddefconfig && make LLVM=1 -j$(nproc)`（clang + lld + llvm-ar/nm/objcopy 全家桶；.config 中已按 clang 预置）

## 一、工具链切换 clang + 安全向编译特性

| 符号 | 改动 | 说明 |
|---|---|---|
| `CC_IS_GCC` → `CC_IS_CLANG` | =y 切换 | 编译器探测行，实际以构建命令为准 |
| `LTO_NONE` → `LTO_CLANG_THIN` | 启用 ThinLTO | 跨翻译单元优化 + 全内核内联可见性 |
| `CFI_CLANG` | =y 开启 | kCFI 间接调用类型前置校验，防控制流劫持 |
| `CFI_PERMISSIVE` | 保持关闭 | **严格模式**：CFI 违规直接终止，不容忍 |
| `INIT_STACK_ALL_ZERO` | 原本已开 | 所有栈上变量自动清零（-ftrivial-auto-var-init=zero） |
| `ZERO_CALL_USED_REGS` | 新开 | 函数返回前擦净调用者寄存器，防数据残留 |
| `STACKPROTECTOR_STRONG` / `FORTIFY_SOURCE` | 原本已开 | 保留 |

注意事项：
1. **GCC 专属强化不适用**：`RANDSTRUCT`、`STACKLEAK` 是 GCC 插件，clang 内核一律不用（本配置未启用 GCC_PLUGINS）。
2. LTO+CFI 内核上，**DKMS/第三方模块也必须用 clang 构建**（同内核源码树 make LLVM=1）。
3. `CC_IS_CLANG`、`LD_IS_LLD` 等探测行在 olddefconfig 时会按真实编译器重算，手改值仅为意向声明。
4. `RANDSTRUCT` 的等价强化已由 `RANDOM_KMALLOC_CACHES`（见下）部分覆盖。

## 二、网络栈容量翻倍 + 同线程复用

| 符号 | 改动 |
|---|---|
| `IP_SET_MAX` | 256 → **512**（ipset 集合数量容量×2） |
| `MAX_SKB_FRAGS` | 17 → **34**（单个 skb 散/聚 DMA 分片容量×2） |

同线程复用/亲和机制**盘点确认已全部在位**，无需改动：`NET_RX_BUSY_POLL=y`（允许 socket 消费者线程自己对网卡忙轮询）、`RPS=y`、`RFS_ACCEL=y`（按消费线程 CPU 引导收包）、`XPS=y`。

补充：`somaxconn`、`netdev_max_backlog`、`tcp_tw_reuse` 等吞吐/复用参数属于**运行时 sysctl**，不在 .config 范畴；上电后可用 `sysctl -w` 调整（需要的话我可以出一份配套的 sysctl 文件）。

## 三、内核安全等级拉满（安装软件不受阻）

新开 12 项：

| 符号 | 作用 |
|---|---|
| `X86_KERNEL_IBT` | 内核态间接分支追踪（Intel CET），防 JOP/COP |
| `X86_USER_SHADOW_STACK` | 用户态影子栈（CET），glibc 新版自动受益，旧程序不受影响 |
| `MITIGATION_SLS` | 直线推测缓解 |
| `BPF_JIT_ALWAYS_ON` | BPF JIT 常驻，防运行时关闭后被喷注 |
| `IMA_APPRAISE_MODSIG` | IMA 评估支持模块签名 |
| `INTEGRITY_TRUSTED_KEYRING` | 受信任密钥环 |
| `INIT_ON_FREE_DEFAULT_ON` | 释放时清零（与 INIT_ON_ALLOC_DEFAULT_ON 成对，原本已开） |
| `KFENCE` | 采样式内存错误隔离区（检测后隔离受损对象） |
| `PANIC_ON_OOPS` | Oops 立即 panic（配合 PRINTK=n：静默 Oops 只能变重启才可观测，交给 ITCO 看门狗兜底） |
| `RANDOM_KMALLOC_CACHES` | kmalloc 缓存随机化（若本内核无此符号，olddefconfig 自动丢弃） |
| `MODULE_SIG_SHA512` | 模块签名哈希升级 SHA-512（原 SHA-256） |
| 关闭 `MODULE_FORCE_LOAD` | 禁止 modprobe -f 强行装载（绕过校验的后门） |

**"最高但不挡安装"的边界设计**（已核验终态）：
- `MODULE_SIG_FORCE` 保持**不启用**：自产模块全部签名（`MODULE_SIG_ALL=y`），但第三方未签名模块照常可装（DKMS/驱动安装不受影响）；
- `LOCK_DOWN_KERNEL_FORCE_NONE=y`：lockdown LSM 已编译，需要时在引导参数加 `lockdown=integrity` 即可启用，不在编译期强制（强制会挡 DKMS）；
- `IMA_APPRAISE_BOOTPARAM=y`：IMA 评估编译在、默认关闭，引导参数可开，且 `IMA_APPRAISE_REQUIRE_*` 全部未启用（不会挡任何软件执行）；
- `MODULES=y`、`MODULE_UNLOAD=y`、`USER_NS=y`、`MODIFY_LDT_SYSCALL=y` 全部保留（正常软件安装的硬依赖）。

原本已就位（盘点确认，未动）：MITIGATION 家族（RETPOLINE/RETHUNK/IBPB/IBRS/GDS/RFDS/SPECTRE_BHI）、KASLR、STRICT_KERNEL_RWX、STRICT_MODULE_RWX、VMAP_STACK、STRICT_DEVMEM+IO_STRICT_DEVMEM、SLAB_FREELIST_RANDOM/HARDENED、SLAB_BUCKETS、SHUFFLE_PAGE_ALLOCATOR、LIST_HARDENED、BUG_ON_DATA_CORRUPTION、HARDENED_USERCOPY、SCHED_STACK_END_CHECK、SECRETMEM、SECURITY_DMESG_RESTRICT、EVM、SYSTEM_BLACKLIST_KEYRING、KEXEC_SIG（未强制）。

## 四、第二轮验证摘要

- 工具链 11 项、网络 2 项、安全 20 项逐一复核终态正确；
- 软件安装护栏复核：`MODULE_SIG_FORCE` 未启用、`LOCK_DOWN_KERNEL_FORCE_NONE=y`、无任何 `IMA_APPRAISE_REQUIRE_*=y`、`MODULES/MODULE_UNLOAD=y`；
- 行数 11580 → 11586（新增 6 行均为新启用符号），换行风格与编码保持原样。

---

# 交互式配置生成器

仓库新增 `kconfig_tui.py`，以当前 `.config` 为只读底稿，提供类似 `ccmake` 的终端界面和可脚本化的批处理模式。只依赖 Python 标准库；交互界面在 Linux 上使用 `curses`。

## 快速开始

```bash
# 打开交互界面
python3 kconfig_tui.py

# 查看配置档案
python3 kconfig_tui.py --profiles

# 组合档案并生成新配置，不覆盖仓库底稿
python3 kconfig_tui.py \
  --profile diagnostics,ipv6,vm-guest \
  --set CONFIG_CONSOLE_LOGLEVEL_DEFAULT=7 \
  --output generated.config

# 只检查或搜索
python3 kconfig_tui.py --check
python3 kconfig_tui.py --list --search VIRTIO
```

界面按键：方向键或 `j/k` 移动，Enter 打开/编辑，空格切换，`y/m/n` 直接设置，`/` 搜索，`p` 选择档案，`c` 检查，`s` 保存，`q` 返回或退出，`?` 查看帮助。

内置档案可以重复或组合使用：

- `diagnostics`：恢复 `PRINTK`、时间戳、早期打印和动态调试。
- `ipv6`：恢复 IPv6 核心、多路由表和组播路由。
- `vm-guest`：补回 KVM 客户机及 VirtIO PCI、块设备、网卡、SCSI 和控制台。

所有档案都是叠加在当前底稿上的修改，不会自动清除其他定制。底稿缺少档案中的某个符号时会明确警告并跳过；`--set` 默认拒绝未知符号，防止拼写错误，确需添加时使用 `--allow-new`。

## 生成与安全边界

- 未修改的配置行、注释、顺序和换行风格保持不变。
- 默认输出到 `generated.config`；只有显式指定输出路径才会写文件。
- 覆盖已有输出前自动创建不重复的 `.bak` 备份，使用同目录临时文件原子替换。
- 内置检查覆盖常见父子依赖、LTO 和编译器互斥项；这只是预检，**不能替代真实 Kconfig 依赖求解**。
- 生成后仍须在内核源码树执行 `make olddefconfig`，再检查差异并构建。配置档案不会改变原仓库针对物理服务器、静默日志的默认边界。

运行测试：

```bash
python3 -m unittest discover -s tests -v
```
