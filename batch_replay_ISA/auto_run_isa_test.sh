#!/bin/bash

# ================= 配置区域 =================
# 参考真值文件夹名称 (请在此处修改)，默认使用指定的基准版本
REF_FOLDER_NAME="2026_01_05_12_54_59"

# Docker 执行命令 (指定用户和工作目录)
DOCKER_CMD="docker exec -u dingxingyu -w /apollo byd_ird_dingxingyu"
# ===========================================

# 获取脚本所在目录的绝对路径
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
# 假设脚本在 modules/util/batch_replay_ISA/ 下，向上回退 3 层到工作区根目录
WORKSPACE_DIR="$(dirname "$(dirname "$(dirname "$SCRIPT_DIR")")")"

echo "========================================"
echo "开始执行 ISA 自动化回归测试"
echo "参考真值: $REF_FOLDER_NAME"
echo "工作区: $WORKSPACE_DIR"
echo "========================================"

# 1. 编译
echo "[1/3] 正在编译..."
$DOCKER_CMD python3 modules/util/batch_replay_ISA/build_isa.py
if [ $? -ne 0 ]; then
    echo "编译失败，退出。"
    exit 1
fi

# 2. 回放并生成结果
echo "[2/3] 正在执行批量回放..."
# 记录开始时间，用于查找新生成的文件夹
START_TIME=$(date +%s)
$DOCKER_CMD python3 modules/util/batch_replay_ISA/batch_replay_isa.py
if [ $? -ne 0 ]; then
    echo "回放执行失败，退出。"
    exit 1
fi

# 3. 查找最新生成的测试结果文件夹
# 假设结果生成在 data/batch_replay_isa/ 下
DATA_DIR="$WORKSPACE_DIR/data/batch_replay_isa"
# 获取最新的文件夹 (按修改时间排序)
LATEST_TEST_FOLDER=$(ls -td "$DATA_DIR"/*/ | head -1 | xargs basename)

if [ -z "$LATEST_TEST_FOLDER" ]; then
    echo "错误: 未找到生成的测试结果文件夹。"
    exit 1
fi

echo "检测到最新的测试结果: $LATEST_TEST_FOLDER"

# 4. 执行对比
echo "[3/3] 正在执行结果对比..."
$DOCKER_CMD python3 modules/util/batch_replay_ISA/compare_isa_results.py --ref "$REF_FOLDER_NAME" --test "$LATEST_TEST_FOLDER"

if [ $? -eq 0 ]; then
    echo "========================================"
    echo "自动化测试完成！"
    echo "对比结果已生成在: data/batch_replay_isa/comparison_results_..."
    echo "========================================"
else
    echo "对比脚本执行失败。"
    exit 1
fi
