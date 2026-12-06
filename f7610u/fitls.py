#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""列出 FIT uImage (.itb) 内的镜像段信息（依赖 dtc）。"""
import os
import re
import subprocess
import sys

if len(sys.argv) < 2:
    sys.exit(f"用法: {sys.argv[0]} <fit.itb>")

path = sys.argv[1]
if not os.path.isfile(path):
    sys.exit(f"文件不存在: {path}")

dts = subprocess.check_output(
    ["dtc", "-q", "-I", "dtb", "-O", "dts", "-s", path],
    text=True, errors="replace"
)

cur = None
for line in dts.splitlines():
    s = line.strip()
    m = re.match(r"^([A-Za-z0-9_@.-]+)\s*\{\s*$", s)
    if m and not s.startswith("images") and not s.startswith("configurations"):
        cur = m.group(1)
    elif cur and any(s.startswith(k) for k in ("description =", "type =", "arch =", "os =", "compression =", "load =", "entry =", "data-size =")):
        print(f"[{cur}] {s}")
