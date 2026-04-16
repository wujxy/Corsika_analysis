#!/bin/bash

#===============================================================================
# CORSIKA 二进制文件转 ASCII 工具
#
# 用法: ./readcsk2asci.sh <input_file> [output_file]
#
# 参数:
#   $1 - CORSIKA 二进制输入文件 (如: DAT000006 或完整路径)
#   $2 - 输出 ASCII 文件 (可选，默认自动生成)
#===============================================================================

set -e  # 遇到错误立即退出

#-------------------------------------------------------------------------------
# 配置
#-------------------------------------------------------------------------------
READCSK2ASCI="/home/NagaiYoru/Toy/cosmo_ray_sim/corsika-78050/src/utils/readcsk2asci"
CORSIKA_RUN_DIR="/home/NagaiYoru/Toy/cosmo_ray_sim/corsika-78050/run"

#-------------------------------------------------------------------------------
# 参数检查
#-------------------------------------------------------------------------------
if [ $# -lt 1 ]; then
    echo "错误: 参数不足"
    echo "用法: $0 <input_file> [output_file]"
    echo ""
    echo "参数说明:"
    echo "  input_file  - CORSIKA 二进制文件 (如: DAT000006)"
    echo "  output_file - 输出 ASCII 文件 (可选，默认为 input_file.ascistnd)"
    exit 1
fi

INPUT_FILE="$1"

# 获取输入文件名（处理路径）
INPUT_BASENAME=$(basename "$INPUT_FILE")
INPUT_DIR=$(dirname "$INPUT_FILE")

# 如果输入文件不在 run 目录，创建符号链接或处理路径
if [ "$INPUT_DIR" != "." ] && [ "$INPUT_DIR" != "$CORSIKA_RUN_DIR" ]; then
    # 检查文件是否存在
    if [ ! -f "$INPUT_FILE" ]; then
        echo "错误: 输入文件不存在: $INPUT_FILE"
        exit 1
    fi
    # 在 run 目录创建临时符号链接
    TEMP_LINK="$CORSIKA_RUN_DIR/$INPUT_BASENAME"
    ln -sf "$(realpath "$INPUT_FILE")" "$TEMP_LINK"
    USE_LINK=true
else
    # 切换到 run 目录
    cd "$CORSIKA_RUN_DIR"
    # 检查文件是否存在
    if [ ! -f "$INPUT_BASENAME" ]; then
        echo "错误: 输入文件不存在: $INPUT_BASENAME"
        exit 1
    fi
    USE_LINK=false
fi

# 确定输出文件名
if [ -n "$2" ]; then
    OUTPUT_FILE="$2"
else
    OUTPUT_FILE="${INPUT_BASENAME}.ascistnd"
fi

#-------------------------------------------------------------------------------
# 打印运行信息
#-------------------------------------------------------------------------------
echo "========================================"
echo "CORSIKA 二进制转 ASCII 工具"
echo "========================================"
echo "输入文件: $INPUT_FILE"
echo "输出文件: $OUTPUT_FILE"
echo "========================================"
echo ""

#-------------------------------------------------------------------------------
# 切换到 CORSIKA 运行目录
#-------------------------------------------------------------------------------
cd "$CORSIKA_RUN_DIR"

#-------------------------------------------------------------------------------
# 创建 readcsk2asci 输入文件
#-------------------------------------------------------------------------------
TEMP_INPUT=$(mktemp)
cat > "$TEMP_INPUT" << EOF
1
1
$INPUT_BASENAME
1
EOF

#-------------------------------------------------------------------------------
# 运行转换
#-------------------------------------------------------------------------------
echo "开始转换..."
echo ""

if "$READCSK2ASCI" < "$TEMP_INPUT" > /dev/null 2>&1; then
    echo "转换成功！"
    echo ""

    # 移动输出文件到指定位置
    GENERATED_FILE="${CORSIKA_RUN_DIR}/${INPUT_BASENAME}.ascistnd"

    # 如果输出文件名与默认不同，重命名
    if [ "$OUTPUT_FILE" != "${INPUT_BASENAME}.ascistnd" ]; then
        # 检查是否需要移动到不同目录
        OUTPUT_DIR=$(dirname "$OUTPUT_FILE")
        if [ "$OUTPUT_DIR" != "." ] && [ "$OUTPUT_DIR" != "$CORSIKA_RUN_DIR" ]; then
            mkdir -p "$OUTPUT_DIR"
            mv "$GENERATED_FILE" "$OUTPUT_FILE"
            GENERATED_FILE="$OUTPUT_FILE"
        elif [ -f "$GENERATED_FILE" ]; then
            mv "$GENERATED_FILE" "$OUTPUT_FILE"
            GENERATED_FILE="$OUTPUT_FILE"
        fi
    fi

    # 显示文件信息
    echo "========================================"
    echo "转换完成！"
    echo "========================================"
    echo "输出文件: $GENERATED_FILE"
    ls -lh "$GENERATED_FILE" | awk '{print "文件大小: " $5}'

    EXIT_CODE=0
else
    echo ""
    echo "========================================"
    echo "转换失败！"
    echo "========================================"
    EXIT_CODE=1
fi

#-------------------------------------------------------------------------------
# 清理临时文件
#-------------------------------------------------------------------------------
rm -f "$TEMP_INPUT"
if [ "$USE_LINK" = true ]; then
    rm -f "$TEMP_LINK"
fi

exit $EXIT_CODE
