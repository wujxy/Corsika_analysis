#!/bin/bash
# CORSIKA DAT -> ROOT 转换脚本
# 用法: readcsk2root.sh <input_DAT_file> [output_root_file]

set -euo pipefail

PLOTTER="/home/NagaiYoru/Toy/cosmo_ray_sim/corsika-78050/src/utils/coast/CorsikaRead/CorsikaPlotter_new"
ROOTSYS="/home/NagaiYoru/packages/root"

if [ $# -lt 1 ]; then
    echo "用法: $0 <input_DAT_file> [output_root_file]"
    echo "  input_DAT_file   : CORSIKA 二进制文件路径 (如 run/DAT000006)"
    echo "  output_root_file : 输出 ROOT 文件路径 (默认: 当前目录下 <basename>.root)"
    exit 1
fi

INPUT="$(realpath "$1")"
if [ ! -f "$INPUT" ]; then
    echo "错误: 输入文件不存在: $INPUT" >&2
    exit 1
fi

BASENAME="$(basename "$INPUT")"
if [ $# -ge 2 ]; then
    OUTPUT="$(cd "$(dirname "$2")" && realpath "$(basename "$2")")"
else
    OUTPUT="$(pwd)/${BASENAME}.root"
fi

export ROOTSYS
export PATH="$ROOTSYS/bin:$PATH"
export LD_LIBRARY_PATH="$ROOTSYS/lib:${LD_LIBRARY_PATH:-}"

# CorsikaPlotter 在当前工作目录下生成 <basename>.root
TMPDIR="$(mktemp -d)"
trap 'rm -rf "$TMPDIR"' EXIT

cd "$TMPDIR"
echo "$PLOTTER" "$INPUT"
"$PLOTTER" "$INPUT"

mv "${BASENAME}.root" "$OUTPUT"
echo "输出: $OUTPUT"
