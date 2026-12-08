<div align="center">

![OpenWrt logo](include/logo.png)

# OpenWrt for ZTE ZX279131 / ZX279132 / ZX279133

**专为中兴微电子 ZX279131 / ZX279132 / ZX279133 系列 10G PON SoC 打造的 OpenWrt 移植仓库**

[![Target](https://img.shields.io/badge/SoC-ZX279131%20%7C%20ZX279132%20%7C%20ZX279133-blue.svg)](#芯片平台支持矩阵)
[![Arch](https://img.shields.io/badge/Arch-AArch64%20(Cortex--A53)-orange.svg)](#核心特性与驱动支持)
[![Kernel](https://img.shields.io/badge/Linux%20Kernel-6.18-brightgreen.svg)](#核心特性与驱动支持)
[![License](https://img.shields.io/badge/License-GPL--2.0-lightgrey.svg)](#许可协议)

</div>

---

## 项目简介

本仓库基于 **OpenWrt 主线** 与 **Linux 6.18** 内核，面向中兴 **ZX279131 / ZX279132 / ZX279133** 系列 ARM64 10G PON 光猫平台进行深度开源适配与持续维护。

与传统的魔改固件不同，本项目面向主线化设计，实现了完整的底层外设驱动、10G xPON 光模块与 OMCI 协议栈、PP 硬件流卸载加速、双路 PCIe 无线与 USB 存储支持，同时提供安全可靠的原厂分区保护及 BootWeb 引导切换机制，让中兴系列 10G 光猫能够作为高性能全功能 OpenWrt 路由器/光猫一体机稳定运行。

---

## 芯片平台支持矩阵

| SoC 型号 | 架构 | 内核版本 | 适配状态 | 说明 |
| :--- | :--- | :--- | :---: | :--- |
| **ZTE ZX279131** | ARM64 (Cortex-A53) | Linux 6.18 | ✅ 已支持 | 主力适配平台，完整驱动栈、10G PON 与 PP 硬件卸载已就绪 |
| **ZTE ZX279132** | ARM64 (Cortex-A53) | Linux 6.18 | 🚧 适配中 | 同源架构扩展支持，持续完善外设与机型适配 |
| **ZTE ZX279133** | ARM64 (Cortex-A53) | Linux 6.18 | 🚧 适配中 | 同源架构扩展支持，持续完善外设与机型适配 |

---

## 已适配设备列表

| 品牌 / 型号 | Board Name | SoC | 内存 / 闪存 | 网络与扩展接口 | 适配状态 |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **ZTE F7610U / F4610U** | `zte,f7610u` | ZX279131 | 512MB RAM / SPI-NAND | 10G PON + 4×LAN + 双 PCIe (MT76 Wi-Fi) + USB 3.0 + USB 2.0 | ✅ 已支持 |
| **ZTE F7610M0** | `zte,f7610m0` | ZX279131 | 512MB RAM / SPI-NAND | 10G PON + 4×LAN + 双 PCIe (MT76 Wi-Fi) + USB 3.0 + USB 2.0 | ✅ 已支持 |

> 💡 更多基于 **ZX279131 / ZX279132 / ZX279133** 的设备持续适配中，欢迎提交设备硬件信息、DTS 或 Pull Request！

---

## 核心特性与驱动支持

### 1. 基础平台与外设驱动
- **时钟与总线**：完整支持 TOPCRM / LSP0CRPM / LSP1CRPM 时钟控制器、PL011 / ZTE UART 串口、I2C 控制器与 GPIO 控制器。
- **存储与闪存**：内置 `spi-zx279131-spifc` SPI-NAND 驱动（兼容 HeYangTek 等常见闪存颗粒），支持 UBI 卷管理与 `sysupgrade` 安全在线升级。
- **按键与指示灯**：支持 Reset / Wi-Fi / LED 开关按键，以及电源、PON 注册、LOS 告警、WAN 在线、WLAN、WPS、USB 端口等全套硬件 LED 指示。
- **原厂参数读取**：开机自动解析 `parameter-tags` 分区读取原厂 MAC 地址，避免 MAC 冲突。

### 2. 网络与硬件加速
- **以太网子系统**：自研 `zx279131_eth` 驱动，完整覆盖 PP + Switch + SMAC + GEPHY + MDIO，默认映射 `lan1`~`lan4` 与 `pon0`。
- **PP 硬件流卸载（Hardware Flow Offload）**：自研 `zx279131_pp_offload`（PP CLA + UOPC/DOPC），原生对接 OpenWrt `firewall4` / `nftables` Flowtable，默认开启硬件加速，支持 IPv4 / IPv6、PPPoE、VLAN、网桥与 Wi-Fi 转发加速，显著降低高吞吐场景下的 CPU 占用。
- **FullCone NAT**：集成 `firewall4` / `nftables` / LuCI 全锥形 NAT 支持。

### 3. 10G xPON 光猫能力
- **内核光猫驱动**：内置 `kmod-zx279131-xpon` 驱动，支持 Semtech GN28L97 / GN28L96 BOSA 光前端（I2C 监控与 LOS / TX Power / BEN 控制），向上提供兼容 PonWrt 的 `pon0` / `omci0` / `oam0` 网络接口与 Generic Netlink 控制通道。
- **完整 PON 用户态与 Web 管理**：集成 [`pon_drivers`](https://github.com/czghzh/openwrt-pon-drivers) 与 [`pon_userspace`](https://github.com/czghzh/openwrt-pon-userspace) 生态（`airoha-pond`、`airoha-ponctl`、`luci-app-pon`），可在 LuCI 网页直接配置 PON 模式（默认 XG-PON）、LOID、SN、OMCC 版本与设备标识。

### 4. Wi-Fi 与 USB 扩展
- **双路 PCIe 无线**：内置 `zx279131-pcie` 双 PCIe 控制器驱动，支持 MediaTek MT76 系列无线芯片，默认配置合理区域与功率设置。
- **双 USB 主机控制器**：同时支持 **USB 3.0（DWC3）** 与 **USB 2.0（DWC2）**，默认预置 `block-mount`、UAS 协议以及 `ext4` / `vfat` / `exfat` / `ntfs-3g` 文件系统支持，插拔自动触发对应 USB 指示灯。

### 5. 系统增强与工具套件
- **安全引导切换**：内置 `zte-boot`（`zx_bootweb_ctl`）工具，支持在 OpenWrt 与 BootWeb 刷机/救砖环境之间快速切换。
- **进阶增强套件**：仓库根目录附带 [`custom-kit/`](custom-kit/README.md)，提供 **BTF / BPF LSM（支持 DAED 等 eBPF 代理）**、**本机离线签名 `/www/kmods` 软件源构建** 与 **`apk` 镜像源优化** 一键脚本。

---

## 编译指南

### 1. 编译环境准备

建议使用 **Ubuntu 22.04 / 24.04** 或 **Debian 12**（64 位 Linux 系统，需区分大小写的文件系统，**切勿使用 `root` 用户直接编译**）：

```bash
sudo apt update
sudo apt install -y build-essential clang flex bison g++ gawk \
    gcc-multilib g++-multilib gettext git libncurses-dev libssl-dev \
    python3-setuptools rsync swig unzip zlib1g-dev file wget curl
```

### 2. 拉取源码与更新 Feeds

```bash
git clone https://github.com/czghzh/openwrt.git
cd openwrt

./scripts/feeds update -a
./scripts/feeds install -a
```

### 3. 配置目标设备

```bash
make menuconfig
```

在配置菜单中选择对应平台与机型：

- **Target System**：`ZTE ZX279131 (Cortex-A53)`
- **Subtarget**：`Generic`
- **Target Profile**：选择目标机型（如 `ZTE F7610U / F4610U` 或 `ZTE F7610M0`）

> 💡 若需开启 **BTF / BPF LSM（DAED 依赖）** 或构建 **本机离线 `/www/kmods` 源**，可参考 [`custom-kit/README.md`](custom-kit/README.md) 中的快速接入指南。

### 4. 开始编译

```bash
# 首次编译建议先下载源码包
make download -j$(nproc)

# 多线程编译固件
make -j$(nproc)
```

若编译出错，可使用单线程详细输出定位问题：

```bash
make -j1 V=s
```

### 5. 编译产物

编译完成后，固件位于 `bin/targets/zx279131/generic/` 目录下：

| 文件后缀 | 说明 |
| :--- | :--- |
| `*-factory-ubi.bin` | UBI 工厂镜像，用于首次刷入 `kernel2` 分区 |
| `*-sysupgrade.bin` | Sysupgrade 升级包，用于已在 OpenWrt 系统中通过 LuCI 或 `sysupgrade` 在线升级 |

---

## 闪存分区与引导管理

### 分区保护机制

为最大程度降低刷机变砖风险，DTS 中已将关键底层分区设为**只读保护（`read-only`）**：
- `bootrom`、`u-boot`：只读保护，避免误擦写引导程序。
- `kernel1`：保留并只读保护。
- `kernel2`：OpenWrt 专属 UBI 分区，存放内核与根文件系统。

> ⚠️ **刷机前务必备份原厂闪存**，尤其是 `u-boot`、`parameter-tags` / `parameter_tags`、`wlan`、`usercfg` 等包含设备身份与射频校准数据的分区！

### 引导切换工具（`zte-boot`）

固件内置 `zte-boot`（封装自 `zx_bootweb_ctl`），可在 SSH 终端中随时查看或切换启动模式：

```sh
# 查看当前引导状态与 BootWeb 分区信息
zte-boot status

# 设置默认启动 OpenWrt
zte-boot owrt

# 切换到 BootWeb 模式（用于 Web 救砖/刷写固件）
zte-boot bootweb

# 更新 BootWeb 镜像并自动校验
zte-boot update-bootweb <bootweb.uImage>
```

---

## 相关仓库

- **PON 内核驱动**：[czghzh/openwrt-pon-drivers](https://github.com/czghzh/openwrt-pon-drivers)
- **PON 用户态与 LuCI 界面**：[czghzh/openwrt-pon-userspace](https://github.com/czghzh/openwrt-pon-userspace)
- **OpenWrt 上游项目**：[openwrt/openwrt](https://github.com/openwrt/openwrt)

---

## 许可协议

本项目遵循 **GPL-2.0** 开源许可协议，详见 [COPYING](COPYING) 与 [LICENSES](LICENSES)。
