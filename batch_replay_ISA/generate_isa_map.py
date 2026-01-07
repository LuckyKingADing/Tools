#!/usr/bin/env python3

import os
import subprocess
import time
import glob
import sys
import argparse

# Configuration
DEFAULT_DATA_ROOT = "data/Record_data/Spain/tmp"

# ISA现有的问题数据集列表
DEFAULT_DATASETS = [
    "20251122-17-33-40",
    "20251126-18-22-29",
    "question5",
    "question_6_7_8",
    "question9",
    "question10",
    "question11",
    "question_12_13",
    "question14",
    "question15",
    "question16",
    "question18",
    "question19",
    "question20",
    "question21",
    "question22",
    "question24",
    "question25",
    "question26",
    "question27",
    "question28",
    "question29",
] 
CHANNELS = [
    "/drivers/imu/raw",
    "/drivers/gnss/raw",
    "/drivers/canbus/vehicle_info",
    "/localization/dr"
]

# Mainboard 启动命令
# 优先使用绝对路径，如果不在 PATH 中
MAINBOARD_BIN = "./bazel-bin/cyber_release/mainboard"
if not os.path.exists(MAINBOARD_BIN):
    # 尝试其他常见路径
    alt_paths = [
        "cyber_release/bin/x86_64/mainboard",
        "cyber_release/bin/mainboard",
        "mainboard"
    ]
    for p in alt_paths:
        if os.path.exists(p) or p == "mainboard":
            MAINBOARD_BIN = p
            break

MAINBOARD_CMDS = [
    f"{MAINBOARD_BIN} -d modules/localization/dag/tcmsf.dag",
    f"{MAINBOARD_BIN} -d modules/mpc/mpc_drv_ctap_noa_map/dag/baidu_noa_map_city.dag"
]

# 设置环境变量
env = os.environ.copy()
cwd = os.getcwd()

# 检查是否在 Docker 环境中运行
if not os.path.exists("/.dockerenv"):
    print("WARNING: It seems you are NOT running inside the Apollo docker container.")
    print("Please run this script inside the container for correct environment setup.")
    print("You can enter the container using: bash docker/scripts/cyber_into.sh")
    # 继续执行，但可能会失败

# 设置 GLOG 日志目录
log_dir = os.path.join(cwd, "data/log")
if not os.path.exists(log_dir):
    os.makedirs(log_dir)
env["GLOG_log_dir"] = log_dir
env["GLOG_alsologtostderr"] = "0" # 日志写入文件时不输出到 stderr

# 设置 LD_LIBRARY_PATH 动态库路径
cyber_lib = os.path.join(cwd, "cyber_release/lib/x86_64")
fastrtps_lib = os.path.join(cwd, "third_party/fastrtps/fast-rtps/lib/x86_64")
absl_lib = os.path.join(cwd, "third_party/absl/lib/x86_64")
protobuf_lib = os.path.join(cwd, "third_party/protobuf/lib/x86_64")
glog_lib = os.path.join(cwd, "third_party/glog_gflags/lib/x86_64")
coords_lib = os.path.join(cwd, "third_party/coords/x86")
ocm_lib = os.path.join(cwd, "modules/mpc/mpc_drv_ctap_noa_map/src/ocm-access-manager-cpp/lib_x86/here")

extra_libs = [cyber_lib, fastrtps_lib, absl_lib, protobuf_lib, glog_lib, coords_lib, ocm_lib]
extra_lib_path = ":".join(extra_libs)

if "LD_LIBRARY_PATH" in env:
    env["LD_LIBRARY_PATH"] = f"{extra_lib_path}:{env['LD_LIBRARY_PATH']}"
else:
    env["LD_LIBRARY_PATH"] = extra_lib_path

# 设置 CYBER_PATH
env["CYBER_PATH"] = os.path.join(cwd, "cyber_release")

def clear_cache():
    # 清理 here 缓存
    # 同时尝试绝对路径和相对路径
    cache_dirs = ["/data/here_cache", "data/here_cache"]
    
    for cache_dir in cache_dirs:
        if os.path.exists(cache_dir):
            print(f"Clearing cache directory: {cache_dir}")
            subprocess.call(f"rm -rf {cache_dir}/*", shell=True)

def start_mainboard():
    print("Starting mainboard processes...")
    for cmd in MAINBOARD_CMDS:
        print(f"Executing: {cmd}")
        # 后台运行
        subprocess.Popen(cmd, shell=True, env=env)
    
    # 等待进程初始化
    time.sleep(5)

def stop_mainboard():
    print("Stopping mainboard processes...")
    # 终止 mainboard 进程
    subprocess.call("pkill -f mainboard", shell=True)

def play_record(dataset_path):
    # 查找 record 文件
    full_path = os.path.abspath(dataset_path)
    files = glob.glob(os.path.join(full_path, "*"))
    # 过滤掉文件夹
    files = [f for f in files if os.path.isfile(f)]
    
    # 排序以保证按顺序播放
    files.sort()
    
    if not files:
        print(f"No record files found in {full_path}")
        return

    print(f"Playing records for {dataset_path}...")
    
    CYBER_RECORDER_BIN = "./bazel-bin/cyber_release/cyber_recorder"
    if not os.path.exists(CYBER_RECORDER_BIN):
        # 尝试其他路径
        alt_paths = [
            "cyber_release/bin/x86_64/cyber_recorder",
            "cyber_release/bin/cyber_recorder",
            "cyber_recorder"
        ]
        for p in alt_paths:
            if os.path.exists(p) or p == "cyber_recorder": # 假设在 PATH 中
                CYBER_RECORDER_BIN = p
                break

    # 构建播放命令
    # -f: 文件列表, -c: 通道列表
    cmd = [CYBER_RECORDER_BIN, "play", "-f"] + files + ["-c"] + CHANNELS
    
    # 运行 cyber_recorder
    print(f"Command: {' '.join(cmd)}")
    # 等待播放完成
    subprocess.call(cmd, env=env)
    
    # 播放完成后等待消息处理
    time.sleep(3)

def process_map_data(dataset_name, output_dir="results"):
    # 转换 isa_map.txt 为 GeoJSON (如果存在)
    isa_map_txt = "/apollo/isa_map.txt"
    if os.path.exists(isa_map_txt):
        print(f"Found {isa_map_txt}, converting to GeoJSON...")
        convert_script = "modules/util/batch_replay_ISA/convert_isa_map.py"
        if os.path.exists(convert_script):
            cmd = ["python3", convert_script, "--input", isa_map_txt, "--output-dir", output_dir, "--dataset-name", dataset_name]
            subprocess.call(cmd)
            # 重命名原始 txt 文件并移动到输出目录
            os.rename(isa_map_txt, os.path.join(output_dir, f"{dataset_name}_isa_map.txt"))
        else:
            print(f"Warning: Conversion script {convert_script} not found.")
    else:
        print(f"Note: {isa_map_txt} not found. Make sure DEBUG_ISAMAP is enabled in C++ code.")

def main():
    parser = argparse.ArgumentParser(description="Generate ISA Map GeoJSON script")
    parser.add_argument("--data-root", default=DEFAULT_DATA_ROOT, help="Root directory for data")
    parser.add_argument("--datasets", nargs="+", default=DEFAULT_DATASETS, help="List of dataset folder names")
    
    args = parser.parse_args()

    # Check if we are in the right directory
    if not os.path.exists("main.sh"):
        print("Warning: main.sh not found in current directory. Please run from workspace root.")

    # Create output directory with timestamp
    timestamp = time.strftime("%Y_%m_%d_%H_%M_%S")
    # Use absolute path based on cwd (workspace root) to ensure it goes to /apollo/data (or workspace/data)
    output_base_dir = os.path.join(cwd, "data", "isa_map_geojson", timestamp)
    if not os.path.exists(output_base_dir):
        os.makedirs(output_base_dir)
    print(f"Results will be saved to: {output_base_dir}")

    # Loop through datasets
    for dataset in args.datasets:
        dataset_path = os.path.join(args.data_root, dataset)
        
        # Check if directory exists
        if not os.path.exists(dataset_path):
            print(f"Skipping {dataset}: Directory not found at {dataset_path}")
            continue

        # Check if directory contains any files
        files = glob.glob(os.path.join(dataset_path, "*"))
        files = [f for f in files if os.path.isfile(f)]
        if not files:
            print(f"Skipping {dataset}: No files found in {dataset_path}")
            continue

        print(f"\nProcessing dataset: {dataset}")
        
        # Clear cache before processing each dataset
        clear_cache()

        # Clean up any previous instances
        stop_mainboard()
        time.sleep(5)
        
        # Start mainboard
        start_mainboard()
        
        # Play record
        play_record(dataset_path)
        
        # Stop mainboard
        stop_mainboard()
        
        # Process map data
        process_map_data(dataset, output_dir=output_base_dir)
        
        print(f"Finished dataset: {dataset}")
        # Increase sleep time between datasets to ensure cleanup
        time.sleep(5)

if __name__ == "__main__":
    main()
