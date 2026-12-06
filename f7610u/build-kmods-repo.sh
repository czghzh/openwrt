#!/bin/sh
#
# 把编译好的 F7610U 适用 kmod 与目标架构基础运行库收进固件，形成设备本机离线源：
#     /www/kmods/*.apk  +  /www/kmods/packages.adb
# 设备上 /etc/apk/repositories.d/customfeeds.list 已指向
#     http://127.0.0.1/kmods/packages.adb
#
# 用法（在宿主机上跑）：
#     ./f7610u/build-kmods-repo.sh [编译树路径]
#
# 生成物写进 <编译树>/files/www/kmods/，随后通过 make package/install & target/linux/install
# 打包进 rootfs 覆盖层。
#
set -e

P=${1:-$(cd "$(dirname "$0")/.." && pwd)}
A=$P/staging_dir/host/bin/apk
SRC=$P/bin/targets/zx279131/generic/packages
OUT=$P/files/www/kmods
SEC=$P/private-key.pem
BUILTIN=$P/f7610u/kmods-builtin-ko.txt
FILTER=$P/f7610u/kmod-filter.py

[ -x "$A" ]   || { echo "找不到 apk 工具: $A" >&2; exit 1; }
[ -f "$SEC" ] || { echo "找不到签名私钥: $SEC" >&2; exit 1; }
[ -d "$SRC" ] || { echo "找不到编译产物: $SRC" >&2; exit 1; }
[ -f "$FILTER" ] || { echo "找不到裁剪脚本: $FILTER" >&2; exit 1; }

N=$(ls "$SRC"/kmod-*.apk 2>/dev/null | wc -l)
[ "$N" -gt 0 ] || { echo "没有 kmod-*.apk，先跑 make package/compile" >&2; exit 1; }

PY=$(command -v python3 || echo python3)

echo "== 收集 F7610U kmod：源 $N 个 =="
LIST=$("$PY" "$FILTER" --src "$SRC" --apk "$A" \
	--builtin "$BUILTIN" --stats)

rm -rf "$OUT"
mkdir -p "$OUT"
echo "$LIST" | while read -r f; do
	[ -n "$f" ] && cp "$SRC/$f" "$OUT"/
done

KEPT=$(ls "$OUT"/kmod-*.apk 2>/dev/null | wc -l)
echo "  收录 kmod $KEPT 个（剔除 $((N - KEPT)) 个）"

# 因远端 mirrors 没有 zx279131 目标架构包，把目标构建出的基础库和工具（如 libstdcpp6/libatomic1/libgomp1/kernel/mtd 等）也一并收进本机源
EXTRA=0
for pat in 'kernel-*.apk' 'lib*.apk' 'mtd-*.apk' 'nand-utils-*.apk' 'ubi-utils-*.apk' 'uboot-envtools-*.apk'; do
	for f in "$SRC"/$pat; do
		[ -f "$f" ] || continue
		cp "$f" "$OUT"/
		EXTRA=$((EXTRA + 1))
	done
done
echo "  额外收录目标运行库/工具包 $EXTRA 个"

echo "== 生成并签名索引 =="
cd "$OUT"
# 包本身不签名（adbsign 会把 v3 包的 data 块写坏），只签索引。
# --allow-untrusted 让未签名包能进索引；--keys-dir 必须指定，否则签名会静默丢失。
"$A" mkndx \
	--allow-untrusted \
	--keys-dir "$P" \
	--sign-key "$SEC" \
	--output packages.adb \
	*.apk

echo "== 验签 =="
if "$A" adbdump packages.adb 2>/dev/null | grep -q '^# sig'; then
	echo "  packages.adb 签名 OK"
else
	echo "  !! packages.adb 没有签名块" >&2
	exit 1
fi

SZ=$(du -sb "$OUT" | cut -f1)
CNT=$(ls "$OUT"/*.apk | wc -l)
IDX=$(stat -c%s "$OUT/packages.adb")

echo
echo "== 完成 =="
echo "  目录   : $OUT"
echo "  包数   : $CNT"
echo "  索引   : $IDX 字节"
echo "  总体积 : $((SZ / 1048576)).$(( (SZ % 1048576) * 10 / 1048576 )) MiB"
