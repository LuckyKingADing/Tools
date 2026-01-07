#!/usr/bin/env python3

import os
import subprocess
import time
import glob
import sys
import argparse

# 数据路径配置
DEFAULT_DATA_ROOT = "data/Record_data/Spain/tmp"

# # ISA现有的问题数据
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

# 编译指令列表 (现已弃用，请使用 build_isa.py)
# BUILD_COMMANDS = [
#     "./main.sh build cyber_release/...",
#     "./main.sh build modules/localization:libTCMSF_component.so --config=release_build",
#     "./main.sh build modules/mpc/mpc_drv_ctap_noa_map:libisa_map_component.so --config=release_build"
# ]

# 查找 Mainboard 可执行文件
# 如果不在 PATH 中，则使用绝对路径或工作区相对路径
MAINBOARD_BIN = "./bazel-bin/cyber_release/mainboard"
if not os.path.exists(MAINBOARD_BIN):
    # 尝试替代路径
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

# 检查是否在 Docker 中运行
if not os.path.exists("/.dockerenv"):
    print("WARNING: It seems you are NOT running inside the Apollo docker container.")
    print("Please run this script inside the container for correct environment setup.")
    print("You can enter the container using: bash docker/scripts/cyber_into.sh")
    # 警告后继续执行，可能会失败

# 设置 GLOG 日志目录
log_dir = os.path.join(cwd, "data/log")
if not os.path.exists(log_dir):
    os.makedirs(log_dir)
env["GLOG_log_dir"] = log_dir
env["GLOG_alsologtostderr"] = "0" # 日志输出到文件，不占用标准错误输出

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
    # 清除 here 缓存
    # 同时尝试绝对路径与相对路径
    cache_dirs = ["/data/here_cache", "data/here_cache"]
    
    for cache_dir in cache_dirs:
        if os.path.exists(cache_dir):
            print(f"Clearing cache directory: {cache_dir}")
            subprocess.call(f"rm -rf {cache_dir}/*", shell=True)

def run_build():
    print("Build step is moved to build_isa.py. Skipping build.")
    # print("Starting build process...")
    # for cmd in BUILD_COMMANDS:
    #     print(f"Executing: {cmd}")
    #     ret = subprocess.call(cmd, shell=True, env=env)
    #     if ret != 0:
    #         print(f"Build failed: {cmd}")
    #         sys.exit(1)
    # print("Build finished successfully.")

def start_mainboard():
    print("Starting mainboard processes...")
    for cmd in MAINBOARD_CMDS:
        print(f"Executing: {cmd}")
        # 在后台运行进程
        subprocess.Popen(cmd, shell=True, env=env)
    
    # 等待初始化
    time.sleep(5)

def stop_mainboard():
    print("Stopping mainboard processes...")
    # 终止 mainboard 进程
    subprocess.call("pkill -f mainboard", shell=True)

def play_record(dataset_path):
    # 查找 record 文件
    full_path = os.path.abspath(dataset_path)
    files = glob.glob(os.path.join(full_path, "*"))
    # 过滤目录，仅保留文件
    files = [f for f in files if os.path.isfile(f)]
    
    # 排序以确保按顺序播放
    files.sort()
    
    if not files:
        print(f"No record files found in {full_path}")
        return

    print(f"Playing records for {dataset_path}...")
    
    CYBER_RECORDER_BIN = "./bazel-bin/cyber_release/cyber_recorder"
    if not os.path.exists(CYBER_RECORDER_BIN):
        # 尝试替代路径
        alt_paths = [
            "cyber_release/bin/x86_64/cyber_recorder",
            "cyber_release/bin/cyber_recorder",
            "cyber_recorder"
        ]
        for p in alt_paths:
            if os.path.exists(p) or p == "cyber_recorder": # 假设在 PATH 中
                CYBER_RECORDER_BIN = p
                break

    # 构造播放命令
    # -k: 跳过 record 头检查 (如有需要)
    # -f: 指定文件列表
    # -c: 指定通道列表
    cmd = [CYBER_RECORDER_BIN, "play", "-f"] + files + ["-c"] + CHANNELS
    
    # 执行 cyber_recorder
    print(f"Command: {' '.join(cmd)}")
    # 等待回放结束
    subprocess.call(cmd, env=env)
    
    # 回放结束后等待消息处理完毕
    time.sleep(3)

def extract_isa_results(dataset_name, start_time_threshold=0, output_dir="results"):
    # 查找最新的 noa_map 日志和 TCMSF 日志
    # 检查常见日志路径
    possible_log_dirs = ["data/log", "."]
    
    latest_noa_log = None
    latest_noa_time = 0
    
    latest_tcmsf_log = None
    latest_tcmsf_time = 0
    
    for log_dir in possible_log_dirs:
        if not os.path.exists(log_dir):
            continue
        
        # 匹配 noa_map 日志: noa_map.log.INFO.*
        log_files = glob.glob(os.path.join(log_dir, "noa_map.log.INFO.*"))
        for f in log_files:
            mtime = os.path.getmtime(f)
            if mtime > latest_noa_time and mtime > start_time_threshold:
                latest_noa_time = mtime
                latest_noa_log = f

        # 匹配 TCMSF 日志: TCMSF.log.INFO.*
        log_files = glob.glob(os.path.join(log_dir, "TCMSF.log.INFO.*"))
        for f in log_files:
            mtime = os.path.getmtime(f)
            if mtime > latest_tcmsf_time and mtime > start_time_threshold:
                latest_tcmsf_time = mtime
                latest_tcmsf_log = f
    
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    output_file_isa = os.path.join(output_dir, f"{dataset_name}_isa_mapmatch.csv")
    output_file_gnss = os.path.join(output_dir, f"{dataset_name}_gnss_single.csv")
    output_file_fusion = os.path.join(output_dir, f"{dataset_name}_fusion.csv")

    count_isa = 0
    count_gnss = 0
    count_fusion = 0

    # 从 noa_map 日志提取 ISA 结果
    if latest_noa_log:
        print(f"Extracting ISA results from {latest_noa_log}...")
        try:
            with open(latest_noa_log, 'r') as f_in, open(output_file_isa, 'w') as f_isa:
                f_isa.write("timestamp,lon,lat,proj_lon,proj_lat,yaw,yaw_std,host_tile_id,local_id,version,offset,direction\n")
                for line in f_in:
                    # 获取 ISA 结果
                    if "[ISAResult]" in line:
                        try:
                            parts = line.split("[ISAResult]")
                            if len(parts) > 1:
                                data = parts[1].strip()
                                f_isa.write(data + "\n")
                                count_isa += 1
                        except Exception as e:
                            print(f"Error parsing ISA line: {line}. Error: {e}")
                    # 兼容旧格式 (以逗号开头)
                    elif "] ," in line:
                        try:
                            parts = line.split("] ,")
                            if len(parts) > 1:
                                data = "," + parts[1].strip()
                                if data.startswith(","):
                                    data = data[1:]
                                f_isa.write(data + "\n")
                                count_isa += 1
                        except Exception as e:
                            print(f"Error parsing line: {line}. Error: {e}")
        except Exception as e:
            print(f"Error reading noa_map log file: {e}")
    else:
        print("No noa_map log files found.")

    # 从 TCMSF 日志提取 GNSS 和 Fusion 结果
    if latest_tcmsf_log:
        print(f"Extracting GNSS and Fusion results from {latest_tcmsf_log}...")
        try:
            with open(latest_tcmsf_log, 'r') as f_in, \
                 open(output_file_gnss, 'w') as f_gnss, \
                 open(output_file_fusion, 'w') as f_fusion:
                
                f_gnss.write("timestamp,lat,lon,alt,vel_x,vel_y,vel_z,hdg,num_sats,status,lat_mars,lon_mars,std_lat,std_lon,std_alt,std_vel_x,std_vel_y,std_vel_z,std_hdg,rtk_status,align_type,inno_pos_x,inno_pos_y,inno_pos_z,inno_vel_x,inno_vel_y,inno_vel_z,inno_hdg,std_lat_ego,std_lon_ego,std_alt_ego,std_vel_x_ego,std_vel_y_ego,std_vel_z_ego\n")
                f_fusion.write("timestamp,lat,lon,alt,vel_x,vel_y,vel_z,roll,pitch,yaw,std_pos_x,std_pos_y,std_pos_z,std_vel_x,std_vel_y,std_vel_z,std_att_x,std_att_y,std_att_z\n")
                
                line_count = 0
                for line in f_in:
                    line_count += 1
                    # 调试: 打印前几行以验证内容
                    if line_count <= 3:
                        print(f"DEBUG: Line {line_count}: {line.strip()}")

                    # GNSS 单点定位结果
                    if "[GNSSSingleResult]" in line:
                        try:
                            parts = line.split("[GNSSSingleResult]")
                            if len(parts) > 1:
                                data = parts[1].strip()
                                f_gnss.write(data + "\n")
                                count_gnss += 1
                        except Exception as e:
                            print(f"Error parsing GNSS line: {line}. Error: {e}")

                    # 融合定位结果
                    if "[FusionResult]" in line:
                        try:
                            parts = line.split("[FusionResult]")
                            if len(parts) > 1:
                                data = parts[1].strip()
                                f_fusion.write(data + "\n")
                                count_fusion += 1
                        except Exception as e:
                            print(f"Error parsing Fusion line: {line}. Error: {e}")
                
                print(f"Processed {line_count} lines from {latest_tcmsf_log}")
        except Exception as e:
            print(f"Error reading TCMSF log file: {e}")
    else:
        print("No TCMSF log files found.")
        
    print(f"Extracted {count_isa} ISA records to {output_file_isa}")
    print(f"Extracted {count_gnss} GNSS records to {output_file_gnss}")
    print(f"Extracted {count_fusion} Fusion records to {output_file_fusion}")

def main():
    parser = argparse.ArgumentParser(description="Batch replay script for ISA project")
    parser.add_argument("--build", action="store_true", help="Run build step (deprecated, use build_isa.py)")
    parser.add_argument("--data-root", default=DEFAULT_DATA_ROOT, help="Root directory for data")
    parser.add_argument("--datasets", nargs="+", default=DEFAULT_DATASETS, help="List of dataset folder names")
    
    args = parser.parse_args()

    # 检查是否为工作区根目录
    if not os.path.exists("main.sh"):
        print("Warning: main.sh not found in current directory. Please run from workspace root.")

    # 创建带时间戳的输出目录
    timestamp = time.strftime("%Y_%m_%d_%H_%M_%S")
    # 使用基于 cwd 的绝对路径 (工作区根目录) 确保保存到 /apollo/data (或 workspace/data)
    output_base_dir = os.path.join(cwd, "data", "batch_replay_isa", timestamp)
    if not os.path.exists(output_base_dir):
        os.makedirs(output_base_dir)
    print(f"Results will be saved to: {output_base_dir}")

    # 1. 编译
    if args.build:
        run_build()

    # 2. 遍历数据集
    for dataset in args.datasets:
        dataset_start_time = time.time()
        dataset_path = os.path.join(args.data_root, dataset)
        
        # 检查目录是否存在
        if not os.path.exists(dataset_path):
            print(f"Skipping {dataset}: Directory not found at {dataset_path}")
            continue

        # 检查目录是否包含文件
        files = glob.glob(os.path.join(dataset_path, "*"))
        files = [f for f in files if os.path.isfile(f)]
        if not files:
            print(f"Skipping {dataset}: No files found in {dataset_path}")
            continue

        print(f"\nProcessing dataset: {dataset}")
        
        # 每次处理数据集前清除缓存
        clear_cache()

        # 清理之前的进程
        stop_mainboard()
        time.sleep(5)
        
        # 启动 mainboard
        start_mainboard()
        
        # 播放 record
        play_record(dataset_path)
        
        # 停止 mainboard
        stop_mainboard()
        
        # 提取结果
        extract_isa_results(dataset, start_time_threshold=dataset_start_time, output_dir=output_base_dir)
        
        print(f"Finished dataset: {dataset}")
        # 增加数据集间的等待时间以确保清理完成
        time.sleep(5)

if __name__ == "__main__":
    main()
