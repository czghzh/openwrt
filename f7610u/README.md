# ZTE F7610U / F4610U (ZX279131) OpenWrt 移植源码

本仓库在 **OpenWrt（Linux 6.18.64 + `apk`）** 上移植并适配了 **中兴 ZTE F7610U / F4610U**（`ZX279131` 双核 Cortex-A53 @ 900 MHz，512 MiB DDR，256 MiB HYF2GQ4UAACAE SPI-NAND）。

`.config`、`feeds/`、`build_dir/`、`dl/`、`staging_dir/`、`bin/`、`files/` 等由 `.gitignore` 忽略；克隆仓库后按下方步骤更新 feeds 并加载 `f7610u/config.diffconfig` 即可直接完整编译。

---

## 1. 当前已适配与实机验证的功能

- **串口调试控制台**：PL011 UART0（115200 8N1），适配中兴自定义时钟分频与中断处理。
- **SoC 时钟与 SPI-NAND**：ZX279131 树状时钟驱动 + SPIFC 控制器 + HYF2GQ4UAACAE SPI-NAND（识别完整 13 个原厂 MTD 分区，支持只读挂载 `parameter-tags` 与 `wlan`）。
- **4 个独立千兆网口**：`lan1`、`lan2`、`lan3`、`lan4` 全独立 MAC / PHY（GMAC 硬件转发框架适配），开机自动从 `parameter-tags` 分区提取原厂 MAC 地址。
- **双路 PCIe + MT7916D Wi-Fi 6（默认开启双频）**：
  - `PCIe0`（Gen2 x1）与 `PCIe1`（Gen1 x1）DWC Host 驱动，已打通 CCI-400 S3 缓存一致性与 1:1 `dma-ranges`。
  - 默认无线国家码设为 `CN`，开机自动拉起 `OpenWrt-2.4G` 与 `OpenWrt-5G`（`kmod-mt7915e` + `kmod-mt7916-firmware`），热插拔自动从原厂 `wlan` 分区提取 `/caldata` 并修正 MAC 地址。
- **GPIO / LED / 按键与 USB 3.0**：支持 96 路 GPIO 控制器、面板指示灯（`green:power`、`green:pon`、`green:wan`、`green:wlan`、`red:fault` 等）、物理按键以及 USB 3.0 SuperSpeed。
- **10G XG-PON 光口全链路（实网 PPPoE 拨号已通）**：
  - `i2c-zx279131` + Semtech `GN28L97` BOSA 光模块驱动（DDM 光功率/温度/偏置读取与安全激光门控）。
  - `zx279131-xpon`（PON SerDes、XMAC、ITU-T G.987.3 PLOAM `O1->O5` 状态机与 AES-CMAC、双向 OMCI MIC、T-CONT/XGEM 与组播 GEM 映射、接口重启同步清理数据通路状态）及 PP USCH/UOPC 上下行数据通路。
  - 对接 [openwrt-pon-userspace](https://github.com/czghzh/openwrt-pon-userspace)（`airoha-pond` / `ponctl` / `luci-app-pon`）：开箱默认 `omcc_version='0xb0'`（已支持华为扩展 OMCI、Class 341 及单播 GEM 回退），LuCI 精简为扁平单卡片与统一「设备注册码」输入口（同时写入 `registration_id` 与 OMCI/OAM `loid`/`loid_password`），保存后自动重载生效；支持业务 VLAN 下发与 IPv4/IPv6 双栈 PPPoE 拨号，断线/重启 WAN 口可自动重新拨通。
- **管理界面与网络基础组件**：默认集成简体中文版 LuCI（`http://192.168.1.1/`，默认用户 `root`，空密码），内置 `dnsmasq-full` 及其完整运行时依赖库与 Asia/Shanghai 时区预设。
- **PP + IDM 硬件流卸载加速**：支持有线与 Wi-Fi（`IDM 0x1a008000` + `PP 0x18000000`）双向硬件流卸载加速，并将 `pp_rings` 中 QMG 外部 DDR 队列溢出区（`+0x100000..+0x1fffff`）与 TX 环 / BP 表（`+0x200000..+0x23ffff`）完全隔离，实测千兆宽带 Wi-Fi 测速流畅稳定。

---

## 2. 从零拉取并直接编译

```bash
# 1. 克隆完整源码仓库
git clone git@github.com:czghzh/openwrt.git
cd openwrt

# 2. 更新并安装 feeds
./scripts/feeds update -a
./scripts/feeds install -a

# 3. 加载 F7610U 编译配置并展开完整 .config
cp f7610u/config.diffconfig .config
make defconfig

# 4. 开始完整编译
make -j$(nproc)

# 5. 生成本机离线 kmod 源并重新封装进最终固件
#    因同时启用了 INITRAMFS 与 SQUASHFS，二次打包前需清理内核 initramfs 中间产物避免双重嵌入
./f7610u/build-kmods-repo.sh
KDIR=build_dir/target-aarch64_cortex-a53_musl/linux-zx279131_generic/linux-6.18.64
cp "$KDIR/.config.set" "$KDIR/.config"
rm -f "$KDIR/usr/built-in.a" "$KDIR/usr/initramfs_data.cpio"* \
      "$KDIR/arch/arm64/boot/Image"* "$KDIR/vmlinux"* \
      build_dir/target-aarch64_cortex-a53_musl/linux-zx279131_generic/.image*
make package/install target/linux/install checksum -j$(nproc)
```

编译完成后，输出镜像位于 `bin/targets/zx279131/generic/`（文件名带当前版本前缀，例如 `openwrt-snapshot-*-zx279131-generic-zte_f7610u-*`）：

- 系统升级包：`openwrt-snapshot-*-zx279131-generic-zte_f7610u-squashfs-sysupgrade.bin`
- UBI 工厂刷机包：`openwrt-snapshot-*-zx279131-generic-zte_f7610u-squashfs-factory-ubi.bin`
- 纯内存启动镜像：`openwrt-snapshot-*-zx279131-generic-zte_f7610u-initramfs-uImage.itb`

---

## 3. BootWeb v2.0 直刷安装、201.5 MiB 大 UBI 与网页在线升级（零变砖风险）

本方案保持原厂 `bootrom` / U-Boot 主体（`mtd1[0..0xA0000)` 已设置只读保护标识）与 `kernel1`（`mtd7`）完整不动，将 **BootWeb v2.0 裸机引导与网页恢复台**（`bootweb.uImage`）写入空闲的 `middleware`（`mtd6`）分区，并将自 `0x03680000` 至闪存末尾 `0x10000000` 的空间合并为一个完整的 **201.5 MiB 连续 UBI 分区**（开机由 BootWeb 读取并支持对旧分区布局固件在内存中动态适配 FDT）。

### 3.1 从原厂系统刷入 BootWeb 并经网页刷写固件（两步流程）

#### 方式 A：Windows 一键刷入 BootWeb 工具（推荐，免串口 / 免防火墙配置）

- 源码与编译脚本位于 [windows-flasher/Makefile](windows-flasher/Makefile)，可执行 `make -C f7610u/windows-flasher clean dist` 生成精简发布压缩包 `bin/targets/zx279131/generic/F7610U-BootWeb-Windows刷机工具.zip`（工具内仅包含 BootWeb 引导组件，不再捆绑大固件）。
- **第一步（刷入 BootWeb）**：解压后网线直连已开启原厂 Telnet（`192.168.1.1:23`，原厂维护账号密码）的光猫，双击运行 `F7610U-BootWeb刷机工具.exe`（或备选脚本 `一键刷机.bat`），点击「一键刷入 BootWeb 引导」即可自动写入 `mtd6` 与 U-Boot env 保护项，约 **20–25 秒**后自动进入 `http://192.168.1.1/` BootWeb 网页恢复控制台。
- **第二步（网页重建 UBI 并刷入固件）**：
  1. 在自动打开的 BootWeb 网页中，**首次刷机请先点击「重建 UBI」**并确认（后续升级固件无需重复重建）。
  2. 在固件上传区域选择 `*-squashfs-sysupgrade.bin` 或 `*-squashfs-factory-ubi.bin` 点击上传并刷入，写完后点击「立即重启设备」，等待约 **55–65 秒**即可进入 OpenWrt。

#### 方式 B：Linux 一键安装脚本

1. 编译 BootWeb（会自动生成 `bootweb.uImage` 与 `zx_bootweb_ctl`）：
   ```sh
   make -C f7610u/bootweb clean all
   ```
2. 通过原厂 Telnet（`192.168.1.1:23`）安装 BootWeb（默认自动备份原厂关键分区至 `f7610u/bootweb/backups/` 并重启直接进入 BootWeb 恢复网页）：
   ```sh
   python3 f7610u/bootweb/install_from_telnet.py --host 192.168.1.1
   ```

### 3.2 BootWeb 网页恢复台、自升级与 U-Boot TFTP 测试

- **进入 BootWeb 恢复台**（`http://192.168.1.1/`，约 20–25 秒就绪）：
  - **硬件按键（方式 1，推荐免卡针）**：先按住机身 **WiFi(WLAN) 键** 或 **LED 指示灯键** 再插电，约 17 秒看到红色故障灯高频快闪后松开即可进入（避开原厂 U-Boot 对通电初段 Reset 键的 TFTP `upgrade.bin` 拦截）。
  - **硬件按键（方式 2，Reset 复位键）**：先插电等待约 **4–5 秒**（待电源绿灯亮起后再按下并保持 Reset 键），或在约 17 秒红灯快闪的 3 秒窗口内按住 Reset 键即可进入。
  - **命令触发**：在 OpenWrt SSH 中执行 `zte-boot bootweb && reboot`。
  - **网页端更新 BootWeb 自身**：日后如有新版 `bootweb.uImage`，可直接在恢复台的 **「更新 BootWeb」** 区域上传文件升级，重启即可生效。
- **U-Boot 纯内存 TFTP 启动测试（可选）**：
  在开发机配置好 TFTP 服务并将 `.itb` 文件放到 TFTP 根目录后，在设备 U-Boot 命令行执行：

  ```sh
  setenv serverip 192.168.1.100
  setenv ipaddr 192.168.1.1
  tftp 0x8C000000 openwrt-zx279131-initramfs-uImage.itb
  bootm 0x8C000000
  ```

### 3.3 OpenWrt 系统内在线升级

- **OpenWrt 在线升级（保留配置）**：上传 `openwrt-snapshot-*-zx279131-generic-zte_f7610u-squashfs-sysupgrade.bin` 至 `/tmp/sysupgrade.bin`，直接执行：
  ```sh
  sysupgrade -v /tmp/sysupgrade.bin
  ```

---

## 4. XG-PON 认证与 PPPoE 配置示例

刷入或内存启动后，默认 `/etc/config/pon` 为 `xgpon` 模式且 `omcc_version='0xb0'`（已兼容标准及华为扩展 OMCI，通常无需手动切换至 `0x86`），SN 与注册码默认留空（未配置 SN 前光模块不主动发射上行）。可在 LuCI `服务 -> PON` 页面直接填入 `序列号 (SN)` 与 `设备注册码`，或在 SSH 下写入参数并生效：

```sh
# 1. 配置光猫 PON SN、厂商与注册码（示例均为占位符）
uci set pon.line0.serial_number='<YOUR_PON_SN>'
uci set pon.line0.registration_id='<YOUR_REG_ID>'
uci set pon.line0_omci.loid='<YOUR_REG_ID>'
uci set pon.line0_omci.loid_password='<YOUR_REG_ID>'
uci set pon.line0_omci.vendor_id='<YOUR_VENDOR_ID>'
uci commit pon

/etc/init.d/pon reload
/etc/init.d/airoha-pond reload

# 2. 查看状态、OLT 下发业务通路与 VLAN ID
ponctl --device pon0 status
cat /sys/class/net/pon0/xpon/data_path
cat /sys/class/net/pon0/xpon/service_ready

# 3. 配置对应上网 VLAN 的 PPPoE 拨号（将 <VLAN_ID> 替换为 data_path 显示的上网 VLAN）
uci set network.wan=interface
uci set network.wan.device='pon0.<VLAN_ID>'
uci set network.wan.proto='pppoe'
uci set network.wan.username='<PPPOE_USER>'
uci set network.wan.password='<PPPOE_PASS>'
uci set network.wan.ipv6='auto'
uci commit network
/etc/init.d/network reload
```

---

## 5. `apk` 软件源、离线 `kmod` 源与 `DAED` 安装

- **干净软件源**：编译阶段已在 [feeds.mk](../include/feeds.mk) 中为 `zx279131` 屏蔽不存在的远端 `targets/zx279131/generic/packages` 与 `kmods` 源；[config.diffconfig](config.diffconfig) 指向 PKU ImmortalWrt `aarch64_cortex-a53` 镜像源，[immortalwrt-snapshots.pem](../target/linux/zx279131/base-files/etc/apk/keys/immortalwrt-snapshots.pem) 已内置对应签名公钥，[97-zx279131-defaults](../target/linux/zx279131/base-files/etc/uci-defaults/97-zx279131-defaults) 自动加入本机离线源 `http://127.0.0.1/kmods/packages.adb`。
- **F7610U 专属离线 `kmod` 源**：由 [kmod-filter.py](kmod-filter.py) 与 [build-kmods-repo.sh](build-kmods-repo.sh) 从 `CONFIG_ALL_KMODS=y` 产物中剔除与 F7610U 无关的硬件驱动，保留无线、USB3、文件系统、流控/BPF 及目标运行库并签名打包进固件 `/www/kmods/`。
- **直接安装 `DAED` 等插件**：内核已启用 `DEBUG_INFO_BTF`、`BPF_LSM`、`SECURITY_NETWORK`、`XDP_SOCKETS` 及相关 BPF 模块依赖，设备联网后直接运行：
  ```sh
  apk update
  apk add luci-app-daed luci-i18n-daed-zh-cn
  ```

---

## 6. 新增 / 修改文件结构说明

| 路径 | 作用 |
|---|---|
| `target/linux/zx279131/` | ZX279131 / F7610U 独立目标平台定义、设备树、内核配置与镜像打包规则 |
| `target/linux/zx279131/files-6.18/` | 时钟（`clk-zx279131.c`）、SPIFC（`spi-zx279131-spifc.c`）、以太网/PP/IDM 与流卸载（`zx279131_eth.c`、`zx279131_eth.h`、`zx279131_pp_offload.c`）及双路 PCIe（`pcie-zx279131.c`）驱动 |
| `target/linux/zx279131/patches-6.18/` | 针对 Linux 6.18 的串口、SPI-NAND 型号、Kconfig/Makefile 接入、Wi-Fi Flowtable 卸载回退与 GCC 15 `xt_FLOWOFFLOAD` 修复补丁（`001`–`011`） |
| `target/linux/zx279131/base-files/` | `02_network`（网口与原厂 MAC 读取）、`04_wifi`（默认开启 `OpenWrt-2.4G`/`OpenWrt-5G` 与 `CN` 国家码）、`15-zx279131-pon`（XG-PON 预设）、`97-zx279131-defaults`（时区、中文、离线 `kmods` 源）、`immortalwrt-snapshots.pem` 公钥、`11-mt76-caldata`（EEPROM 校准提取）、SMP/防火墙预设 |
| `package/kernel/zx279131-xpon/` | ZX279131 10G XG-PON 硬件驱动、BOSA (`GN28L97`) DDM/门控、PLOAM/OMCI MIC、接口重连数据通路同步重置及用户态 `ponctl`/`airoha-pond` 适配层 |
| `package/kernel/mt76/patches/` | `120-mt7915-guard-reset-work-before-hw-init.patch`（复位防护）与 `140-mt7915-cpu-opt.patch`（Wi-Fi CPU 亲和性优化） |
| `f7610u/config.diffconfig` | 顶层 `.config` 精简差异配置片段（含 `dnsmasq-full`、`DAED` 内核特性、`ALL_KMODS`、`htop` 及源过滤设置） |
| `f7610u/build-kmods-repo.sh`、`f7610u/kmod-filter.py`、`f7610u/kmods-builtin-ko.txt` | F7610U 专用 `/www/kmods` 离线 `kmod` 源裁剪与索引签名脚本 |
| `f7610u/fitls.py` | FIT uImage (`.itb`) 分段检查工具 |
| `f7610u/bootweb/` | 裸机 BootWeb 引导/Web 救砖控制台源码、`zx_bootweb_ctl` 切换工具与 Telnet 安装脚本 |
| `f7610u/windows-flasher/` | Windows GUI / CLI / PowerShell 免串口一键刷机工具与打包工程 |
