#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
kmod-filter.py —— 从全量 kmod apk 中筛出「ZTE F7610U / ZX279131 用得上」的子集。

给 f7610u/build-kmods-repo.sh 用：读取 bin/targets/zx279131/generic/packages/ 下
的 kmod-*.apk，解析每个包的 kmod 依赖与 .ko 清单，按 F7610U 板载硬件画像做
白名单裁剪与硬排除，再计算完整依赖闭包，最后把保留的文件名逐行输出到 stdout。

ZTE F7610U / F4610U 硬件画像：
  SoC    中兴 ZX279131（双核 Cortex-A53，内置 XPON MAC + GMAC + SPIFC + DWC3 USB3）
  Wi-Fi  板载联发科 MT7916D（PCIe0/PCIe1，使用 mt7915e / mt76-core / mt76-connac）
  USB    DWC3 + xHCI-plat，支持 USB 3.0 存储（usb-storage / uas）、USB 网卡/串口等外设
  PON    zx279131-xpon（10G XG-PON），无 Airoha / EN7581 / EN8811H / MMC / SATA

用法：
  ./kmod-filter.py --src <packages 目录> --apk <host apk 工具>
                   [--builtin <ko 清单>] [--stats]
"""
import argparse
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

# 板子上物理不可能出现或无用的驱动 —— 优先级高于白名单（注意闭包阶段若被必需依赖引用仍会补齐）
DROP_RE = re.compile(r"""^(
    # 非本板 SoC / PON / 外置 PHY / 无 MMC 控制器
    airoha.*|en75.*|air[-_]en8811h.*|mtk[-_]sd|mmc.*|sdhci.*|pcmcia.*|firewire.*|
    # 本板没有的 Wi-Fi 芯片（板载是 MT7916D，走 mt7915e / mt76-connac）
    mt7601u|mt7603|mt7610.*|mt7615.*|mt7628|mt7630|mt7663.*|mt76x0.*|mt76x2.*|
    mt7921.*|mt7922.*|mt7925.*|mt7990.*|mt7992.*|mt7996.*|mt76-usb|
    ath.*|b43.*|brcm.*|rtl8.*|rt2x00.*|rt2800.*|rt2500.*|rt61.*|rt73.*|
    iwl.*|mwl8k|cw1200.*|aic8800.*|libertas.*|zd1211rw|p54.*|ar5523|at76c50x.*|
    rtw.*|wl12xx|wl18xx|wil6210|rsi91x.*|mwifiex.*|
    # 光猫没有 ATA/SATA/NVMe 控制器
    ata.*|pata.*|sata-.*|nvme.*|
    # 其它厂商的 PCIe 有线网卡（板载仅 ZX279131 GMAC）
    3c59x|8139.*|8390|acenic|alx|amd8111.*|aqc.*|atl1.*|atl2|atlantic|b44|be2net|
    bnx2.*|bnxt.*|cassini|chelsio.*|cxgb.*|de2104x|dl2k|dm9000|dmfe|e100|e1000.*|
    ena|enic|epic100|ethoc|fealnx|forcedeth|fjes|hinic|hamachi|hns.*|i40e|iavf|ice|
    igb.*|igc|ixgb.*|jme|liquidio.*|mana|mlx.*|myri10ge|natsemi|ne2k.*|netxen.*|
    niu|ns83820|octeontx.*|pcnet.*|prestera|qed.*|qlcnic|qlge|r6040|r8169|r8168|
    r8125|r8126|rocker|s2io|sb1250.*|sfc.*|sis190|sis900|skge|sk98lin|sky2|smsc.*|
    starfire|stmmac.*|sundance|sungem|tehuti|tg3|thunderbolt.*|tlan|tulip|typhoon|
    via-rhine|via-velocity|vmxnet3|vxge|wd|winbond-840|yellowfin|
    # 声卡 / 显卡 / 蓝牙 / CAN / ISDN / RDMA 等光猫无关子系统
    sound.*|snd-.*|video-.*|drm.*|bluetooth.*|btusb|hidp|rfcomm|bnep|
    can.*|isdn.*|ib-.*|rdma.*
  )$""", re.X)

# 本板真实可用的能力（白名单）
KEEP_RE = [
    # 平台 XPON 与板载 MT7916D Wi-Fi
    r"^zx279131.*$",
    r"^mt76$", r"^mt76-core$", r"^mt76-connac.*$", r"^mt7915e$",
    r"^mt7915-firmware$", r"^mt7916-firmware$", r"^mt76-firmware$",
    r"^cfg80211$", r"^mac80211$", r"^compat$",
    # 流控 / QoS / BPF / XDP（DAED 与透明代理的硬依赖）
    r"^(sch[_-].*|sched.*|act[_-].*|cls[_-].*|em[_-].*|netem|ifb|teql|sfb|fq.*|cake|htb|hfsc)$",
    r"^(bpf.*|xdp.*|test-run|bpf-test)$",
    # 虚拟网卡 / 隧道 / VPN
    r"^(veth|macvlan|ipvlan|vxlan|geneve|bareudp|bridge|vlan|8021q|bonding|bond|dummy|vrf|nlmon|team.*)$",
    r"^(tun|tap|wireguard|ppp.*|pppoe.*|l2tp.*|pptp|gre.*|ipip|sit|ip6-tunnel|ip6.*|fou.*|sctp|dccp|llc|stp|garp|mrp|mpls.*)$",
    # netfilter / nftables / iptables / tproxy / socket
    r"^(nf.*|nft.*|iptables.*|ipt-.*|ip6tables.*|ip6t.*|ebtables.*|ebt-.*|arptables.*|ipset.*|xt-.*|netfilter.*|br-netfilter)$",
    # 网络基础设施与拥塞控制
    r"^(mii|mdio.*|phylink|phy.*|fixed-phy|swconfig|dsa.*|netlink.*|diag|inet-diag|netlink-diag|packet-diag|unix-diag|tcp-.*|mptcp.*|tls)$",
    # USB 3.0（dwc3/xhci）及 USB 存储、网卡、串口、HID 外设
    r"^(usb.*|xhci.*|ehci.*|ohci.*|uhci.*|dwc2.*|dwc3.*|uas|scsi.*|sd-mod|sg|sr-mod)$",
    r"^(hid.*|input-core|evdev|uinput|input-polldev|gpio-button-hotplug|button-hotplug)$",
    # 文件系统 / 块设备 / MTD / UBI
    r"^(fs-.*|nls-.*|loop|nbd|dm-.*|md.*|raid.*|ubi.*|mtd.*|nand.*)$",
    r"^(f2fs|ext4|vfat|fat|msdos|exfat.*|ntfs.*|cifs|smbfs.*|nfs.*|lockd|sunrpc|oid-registry|dnsresolver|overlay.*|squashfs|xfs|btrfs|autofs.*|fuse.*|isofs|udf|hfs.*|erofs|zonefs|dax)$",
    # 加密 / 哈希 / 压缩（WireGuard、DAED、文件系统、zram）
    r"^(crypto-.*|af-alg|algif.*|echainiv|seqiv|authenc|pcbc|xcbc|chacha.*|poly1305|ghash|asn1.*|lib-.*|libchacha.*|libpoly1305|libblake2s.*|libcurve25519.*|lzo.*|lz4.*|zstd.*|xz.*|zlib.*|xxhash.*|crc.*)$",
    # 基础子系统与杂项
    r"^(gpio.*|i2c.*|iio.*|spi.*|leds.*|ledtrig.*|hwmon.*|thermal.*|watchdog.*|regmap.*|reset.*|pwm.*|rtc.*|nvmem.*|pps.*|ptp.*|clk.*|soc.*|cpufreq.*|devfreq.*|edac.*|extcon.*|pmic.*|mfd.*|regulator.*|mux.*|mailbox.*|rpmsg.*|irq.*)$",
    r"^(kernel|kexec|random.*|cpu.*|arm.*|firmware.*|zram|zsmalloc|ramoops|pstore.*|pktgen|openvswitch.*|vport.*)$",
]
KEEP_RE = [re.compile(p) for p in KEEP_RE]


def short(name):
    return name[5:] if name.startswith("kmod-") else name


def dump(apk, path):
    """解析 adbdump 输出：包名、kmod 依赖、提供的 .ko"""
    try:
        out = subprocess.run([apk, "adbdump", path], capture_output=True,
                             text=True, timeout=60).stdout
    except Exception:
        return None
    name, mode, deps, kos = None, None, [], []
    for line in out.splitlines():
        s = line.strip()
        if s.startswith("name:"):
            name = s.split(":", 1)[1].strip()
        elif s.startswith("depends:"):
            mode = "dep"
            continue
        elif s.startswith(("provides:", "paths:", "tags:", "installed-size:")):
            mode = None
        if mode == "dep" and s.startswith("- "):
            dep = re.split(r"[=<>~]", s[2:].strip())[0]
            if dep.startswith("kmod-"):
                deps.append(dep)
        if s.endswith(".ko"):
            m = re.search(r"([A-Za-z0-9_.\-]+\.ko)$", s)
            if m:
                kos.append(m.group(1))
    if not name:
        return None
    return {"file": path, "name": name, "deps": deps,
            "kos": sorted(set(kos)), "size": os.path.getsize(path)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="packages 目录")
    ap.add_argument("--apk", required=True, help="host apk 工具路径")
    ap.add_argument("--builtin", default="", help="板子固件内置 .ko 清单")
    ap.add_argument("--stats", action="store_true", help="只打印统计到 stderr")
    a = ap.parse_args()

    files = sorted(f for f in os.listdir(a.src)
                   if f.startswith("kmod-") and f.endswith(".apk"))
    if not files:
        sys.exit("没有 kmod-*.apk，先跑 make package/compile")

    with ThreadPoolExecutor(max_workers=16) as ex:
        metas = [m for m in ex.map(lambda f: dump(a.apk, os.path.join(a.src, f)), files) if m]

    builtin = set()
    if a.builtin and os.path.exists(a.builtin):
        builtin = {l.strip() for l in open(a.builtin) if l.strip()}

    byname = {m["name"]: m for m in metas}
    seed = set()
    for m in metas:
        n = m["name"]
        if any(ko in builtin for ko in m["kos"]):
            seed.add(n)                     # 固件里已在跑，必留
        elif DROP_RE.match(short(n)):
            continue                        # 硬删优先
        elif any(r.match(short(n)) for r in KEEP_RE):
            seed.add(n)

    # 依赖闭包：避免索引里出现断链
    keep, stack = set(), list(seed)
    while stack:
        n = stack.pop()
        if n in keep or n not in byname:
            continue
        keep.add(n)
        stack.extend(d for d in byname[n]["deps"] if d not in keep)

    # 校验所有 kmod-* 依赖均闭合
    broken = [
        (n, d) for n in keep for d in byname[n]["deps"]
        if d in byname and d not in keep
    ]
    if broken:
        sys.exit(f"存在未闭合 kmod 依赖: {broken[:5]}")

    keep_files = sorted(byname[n]["file"] for n in keep)
    for f in keep_files:
        print(os.path.basename(f))

    if a.stats:
        tot = sum(m["size"] for m in metas)
        ks = sum(os.path.getsize(f) for f in keep_files)
        print(f"[kmod-filter] {len(files)} → {len(keep_files)} 个，"
              f"{tot/1048576:.1f} → {ks/1048576:.1f} MiB", file=sys.stderr)


if __name__ == "__main__":
    main()
