#!/usr/bin/env python3

import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import glob
import math
import time
import argparse
import sys

def get_workspace_root():
    """
    自动获取工作区根目录
    兼容本地环境和 Apollo Docker 环境
    """
    # 1. 检查是否在 Apollo Docker 中 (通常根目录是 /apollo)
    if os.path.exists("/apollo/WORKSPACE"):
        return "/apollo"
    
    # 2. 尝试从当前目录向上查找 WORKSPACE 文件
    current_dir = os.path.abspath(os.getcwd())
    while current_dir != "/":
        if os.path.exists(os.path.join(current_dir, "WORKSPACE")):
            return current_dir
        parent_dir = os.path.dirname(current_dir)
        if parent_dir == current_dir:
            break
        current_dir = parent_dir
        
    # 3. 如果找不到，默认使用当前目录
    return os.getcwd()

# ================= 配置区域 =================
WORKSPACE_ROOT = get_workspace_root()
DATA_BASE_DIR = os.path.join(WORKSPACE_ROOT, "data", "batch_replay_isa")

# 默认值 (如果命令行未指定)
DEFAULT_REF_FOLDER = "2026_01_06_08_21_58" # 基准版本文件夹名 (请确保该文件夹存在于 data/batch_replay_isa/ 下)
DEFAULT_TEST_FOLDER = "2026_01_06_10_13_06" # 测试版本文件夹名 (用于与基准版本进行对比)

# 解析命令行参数
parser = argparse.ArgumentParser(description='Compare ISA results.')
parser.add_argument('--ref', type=str, default=DEFAULT_REF_FOLDER, help='Reference folder name')
parser.add_argument('--test', type=str, default=DEFAULT_TEST_FOLDER, help='Test folder name')
args, unknown = parser.parse_known_args()

REF_FOLDER_NAME = args.ref
TEST_FOLDER_NAME = args.test

# 设置要进行比对的文件类型 (可选: "isa_mapmatch", "gnss_single", "fusion")
COMPARE_TYPES = ["isa_mapmatch"]#, "gnss_single", "fusion"]

# 自动构建完整路径
REF_DIR = os.path.join(DATA_BASE_DIR, REF_FOLDER_NAME)
TEST_DIR = os.path.join(DATA_BASE_DIR, TEST_FOLDER_NAME)

# 结果输出路径
timestamp = time.strftime("%Y_%m_%d_%H_%M_%S")
OUTPUT_DIR = os.path.join(DATA_BASE_DIR, f"comparison_results_{timestamp}")

# 经纬度差值阈值 (小于此值视为0, 单位: 度)
# 1e-5 deg ~= 1.1m
# 1e-6 deg ~= 11cm (推荐: 过滤回放时序带来的系统噪声)
# 1e-7 deg ~= 1.1cm (严格: 仅允许浮点误差)
DIFF_THRESHOLD = 1e-6

# 距离差值阈值 (小于此值视为0, 单位: 米)
# 建议与经纬度精度对齐，0.1m 对应约 1e-6 度
DISTANCE_THRESHOLD = 0.1
# ===========================================

def ensure_dir(directory):
    if not os.path.exists(directory):
        os.makedirs(directory)

def haversine_distance(lat1, lon1, lat2, lon2):
    """
    计算地球上两点之间的大圆距离 (输入为十进制度数)
    返回单位: 米
    """
    # 将十进制度数转换为弧度
    lat1, lon1, lat2, lon2 = map(np.radians, [lat1, lon1, lat2, lon2])

    # Haversine 公式
    dlon = lon2 - lon1 
    dlat = lat2 - lat1 
    a = np.sin(dlat/2)**2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon/2)**2
    c = 2 * np.arctan(np.sqrt(a), np.sqrt(1-a)) 
    r = 6371000 # 地球半径 (米)
    return c * r

def plot_diff(df, x_col, y_cols, title, ylabel, output_path):
    plt.figure(figsize=(12, 6))
    
    x_data = df[x_col]
    xlabel = 'Timestamp'
    
    # 如果是时间戳，转换为相对时间 (从0开始)
    if x_col == 'timestamp' and not df.empty:
        x_data = x_data - x_data.iloc[0]
        xlabel = 'Relative Time (s)'

    for y_col in y_cols:
        plt.plot(x_data, df[y_col], label=y_col)
    
    plt.title(title)
    plt.xlabel(xlabel)
    plt.ylabel(ylabel)
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.savefig(output_path)
    plt.close()

def process_isa_comparison(ref_file, test_file, output_subdir):
    print(f"Processing ISA comparison: {os.path.basename(test_file)}")
    try:
        df_ref = pd.read_csv(ref_file)
        df_test = pd.read_csv(test_file)
    except Exception as e:
        print(f"Error reading files: {e}")
        return

    # 基于 timestamp 进行合并 (取交集)
    df_merged = pd.merge(df_ref, df_test, on='timestamp', suffixes=('_ref', '_test'), how='inner')
    
    if df_merged.empty:
        print("No matching timestamps found for ISA comparison.")
        return

    # 1. 对比 proj_lon, proj_lat -> 计算经纬度差值
    # 假设 proj_lon/lat 是经纬度
    if 'proj_lat_ref' in df_merged.columns and 'proj_lon_ref' in df_merged.columns:
        df_merged['diff_proj_lon'] = df_merged['proj_lon_test'] - df_merged['proj_lon_ref']
        df_merged['diff_proj_lat'] = df_merged['proj_lat_test'] - df_merged['proj_lat_ref']
        
        # Calculate distance difference (meters)
        df_merged['diff_dist'] = haversine_distance(
            df_merged['proj_lat_ref'], df_merged['proj_lon_ref'],
            df_merged['proj_lat_test'], df_merged['proj_lon_test']
        )
        
        # Apply threshold
        df_merged.loc[df_merged['diff_proj_lon'].abs() < DIFF_THRESHOLD, 'diff_proj_lon'] = 0
        df_merged.loc[df_merged['diff_proj_lat'].abs() < DIFF_THRESHOLD, 'diff_proj_lat'] = 0
        df_merged.loc[df_merged['diff_dist'] < DISTANCE_THRESHOLD, 'diff_dist'] = 0
    else:
        print("Warning: proj_lat/proj_lon columns missing")
        return

    # 2. 对比 local_id
    if 'local_id_ref' in df_merged.columns and 'local_id_test' in df_merged.columns:
        # 转换为字符串比较，避免类型不一致
        df_merged['local_id_match'] = (df_merged['local_id_ref'].astype(str) == df_merged['local_id_test'].astype(str)).astype(int)
    else:
        print("Warning: local_id column missing")
        df_merged['local_id_match'] = 0

    # 绘图
    base_name = os.path.basename(test_file).replace('.csv', '')
    
    # 绘制经纬度差值图
    plot_diff(df_merged, 'timestamp', ['diff_proj_lon', 'diff_proj_lat'], 
              f'{base_name} - Lat/Lon Diff (deg)', 'Diff (deg)', 
              os.path.join(output_subdir, f'{base_name}_latlon_diff.png'))
              
    # 绘制距离差值图
    plot_diff(df_merged, 'timestamp', ['diff_dist'], 
              f'{base_name} - Distance Diff (m)', 'Diff (m)', 
              os.path.join(output_subdir, f'{base_name}_dist_diff.png'))
              
    # 绘制 Local ID 匹配图
    plt.figure(figsize=(12, 4))
    
    # 使用相对时间
    rel_time = df_merged['timestamp'] - df_merged['timestamp'].iloc[0]
    
    plt.plot(rel_time, df_merged['local_id_match'], 'g.', label='Match (1=Yes, 0=No)')
    plt.title(f'{base_name} - Local ID Match')
    plt.xlabel('Relative Time (s)')
    plt.ylabel('Match Status')
    plt.yticks([0, 1])
    plt.grid(True)
    plt.tight_layout()
    plt.savefig(os.path.join(output_subdir, f'{base_name}_id_match.png'))
    plt.close()
    
    # 保存对比结果 CSV
    out_csv = os.path.join(output_subdir, f'{base_name}_comparison.csv')
    cols_to_save = ['timestamp', 'proj_lon_ref', 'proj_lon_test', 'diff_proj_lon', 
                    'proj_lat_ref', 'proj_lat_test', 'diff_proj_lat', 'diff_dist',
                    'local_id_ref', 'local_id_test', 'local_id_match']
    # 仅保存存在的列
    cols_to_save = [c for c in cols_to_save if c in df_merged.columns]
    df_merged[cols_to_save].to_csv(out_csv, index=False)
    print(f"Saved comparison to {out_csv}")

def process_gnss_fusion_comparison(ref_file, test_file, output_subdir):
    print(f"Processing GNSS/Fusion comparison: {os.path.basename(test_file)}")
    try:
        df_ref = pd.read_csv(ref_file)
        df_test = pd.read_csv(test_file)
    except Exception as e:
        print(f"Error reading files: {e}")
        return

    # 基于 timestamp 进行合并
    df_merged = pd.merge(df_ref, df_test, on='timestamp', suffixes=('_ref', '_test'), how='inner')
    
    if df_merged.empty:
        print("No matching timestamps found.")
        return

    # 对比 lon, lat
    if 'lat_ref' in df_merged.columns and 'lon_ref' in df_merged.columns:
        df_merged['diff_lon'] = df_merged['lon_test'] - df_merged['lon_ref']
        df_merged['diff_lat'] = df_merged['lat_test'] - df_merged['lat_ref']
        
        # Calculate distance difference (meters)
        df_merged['diff_dist'] = haversine_distance(
            df_merged['lat_ref'], df_merged['lon_ref'],
            df_merged['lat_test'], df_merged['lon_test']
        )
        
        # Apply threshold
        df_merged.loc[df_merged['diff_lon'].abs() < DIFF_THRESHOLD, 'diff_lon'] = 0
        df_merged.loc[df_merged['diff_lat'].abs() < DIFF_THRESHOLD, 'diff_lat'] = 0
        df_merged.loc[df_merged['diff_dist'] < DISTANCE_THRESHOLD, 'diff_dist'] = 0
    else:
        print("Warning: lat/lon columns missing")
        return

    # 绘图
    base_name = os.path.basename(test_file).replace('.csv', '')
    
    # 绘制经纬度差值图
    plot_diff(df_merged, 'timestamp', ['diff_lon', 'diff_lat'], 
              f'{base_name} - Lat/Lon Diff (deg)', 'Diff (deg)', 
              os.path.join(output_subdir, f'{base_name}_latlon_diff.png'))

    # 绘制距离差值图
    plot_diff(df_merged, 'timestamp', ['diff_dist'], 
              f'{base_name} - Distance Diff (m)', 'Diff (m)', 
              os.path.join(output_subdir, f'{base_name}_dist_diff.png'))

    # 保存对比结果 CSV
    out_csv = os.path.join(output_subdir, f'{base_name}_comparison.csv')
    cols_to_save = ['timestamp', 'lon_ref', 'lon_test', 'diff_lon', 
                    'lat_ref', 'lat_test', 'diff_lat', 'diff_dist']
    cols_to_save = [c for c in cols_to_save if c in df_merged.columns]
    df_merged[cols_to_save].to_csv(out_csv, index=False)
    print(f"Saved comparison to {out_csv}")

def analyze_local_id_mismatches(input_dir, output_file="inconsistent_local_id_summary.csv"):
    """
    Search for *_isa_mapmatch_comparison.csv files in input_dir,
    find rows where local_id_match is 0, and save summary to output_file.
    """
    print(f"\n[Analysis] Searching for inconsistent Local IDs in: {input_dir}")
    search_pattern = os.path.join(input_dir, "*_isa_mapmatch_comparison.csv")
    all_files = glob.glob(search_pattern)
    
    if not all_files:
        print(f"No files matching pattern '*_isa_mapmatch_comparison.csv' found.")
        return

    mismatch_frames = []
    total_mismatches = 0
    
    for filepath in all_files:
        filename = os.path.basename(filepath)
        try:
            df = pd.read_csv(filepath)
            if 'local_id_match' not in df.columns:
                continue
            
            # Filter rows where local_id_match is 0
            mismatches = df[df['local_id_match'].astype(int) == 0]
            
            if not mismatches.empty:
                mismatches = mismatches.copy()
                mismatches.insert(0, 'source_file', filename)
                mismatch_frames.append(mismatches)
                count = len(mismatches)
                total_mismatches += count
                print(f"[Analysis] Found {count} mismatches in {filename}")
                
        except Exception as e:
            print(f"[Analysis] Failed to process {filename}: {e}")

    if mismatch_frames:
        result = pd.concat(mismatch_frames, ignore_index=True)
        
        # Sort by source_file and then timestamp
        sort_cols = ['source_file']
        if 'timestamp' in result.columns:
            sort_cols.append('timestamp')
        result.sort_values(by=sort_cols, inplace=True)

        # Handle output path
        if os.path.dirname(output_file) == "":
            output_path = os.path.join(input_dir, output_file)
        else:
            output_path = output_file
            
        result.to_csv(output_path, index=False)
        print(f"[Analysis] DONE. Found total {total_mismatches} inconsistent records.")
        print(f"[Analysis] Summary saved to: {output_path}")
    else:
        print("[Analysis] Finished. No inconsistent records found.")

def main():
    if not os.path.exists(REF_DIR) or not os.path.exists(TEST_DIR):
        print(f"Error: Reference or Test directory does not exist.")
        print(f"Ref: {REF_DIR}")
        print(f"Test: {TEST_DIR}")
        print("Please edit the script to set REF_DIR and TEST_DIR correctly.")
        return

    ensure_dir(OUTPUT_DIR)
    print(f"Comparing results from:\nRef: {REF_DIR}\nTest: {TEST_DIR}")
    print(f"Output directory: {OUTPUT_DIR}")
    
    # 获取测试文件夹中的所有 CSV 文件
    test_files = glob.glob(os.path.join(TEST_DIR, "*.csv"))
    
    if not test_files:
        print(f"No CSV files found in {TEST_DIR}")
        return

    for test_file in test_files:
        filename = os.path.basename(test_file)
        
        # Check if file type is in COMPARE_TYPES
        should_process = False
        for type_name in COMPARE_TYPES:
            if type_name in filename:
                should_process = True
                break
        
        if not should_process:
            continue

        ref_file = os.path.join(REF_DIR, filename)
        
        # 保护逻辑: 检查参考文件是否存在
        if not os.path.exists(ref_file):
            print(f"Skipping {filename}: Not found in reference directory.")
            continue
            
        # 保护逻辑: 检查文件是否为空
        if os.path.getsize(test_file) == 0:
            print(f"Skipping {filename}: Test file is empty.")
            continue
            
        if os.path.getsize(ref_file) == 0:
            print(f"Skipping {filename}: Reference file is empty.")
            continue
            
        if "isa_mapmatch" in filename:
            process_isa_comparison(ref_file, test_file, OUTPUT_DIR)
        elif "gnss_single" in filename or "fusion" in filename:
            process_gnss_fusion_comparison(ref_file, test_file, OUTPUT_DIR)
        else:
            print(f"Skipping {filename}: Unknown file type (not isa/gnss/fusion).")

    # Run Analysis automatically
    analyze_local_id_mismatches(OUTPUT_DIR)

if __name__ == "__main__":
    main()
