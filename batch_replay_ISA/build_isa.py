#!/usr/bin/env python3

import os
import subprocess
import sys

# 编译指令列表
BUILD_COMMANDS = [
    "./main.sh build cyber_release/...",
    "./main.sh build modules/localization:libTCMSF_component.so --config=release_build",
    "./main.sh build modules/mpc/mpc_drv_ctap_noa_map:libisa_map_component.so --config=release_build"
]

def run_build():
    # 检查当前路径是否为工作区根目录 (通过 main.sh 判断)
    if not os.path.exists("main.sh"):
        print("Warning: main.sh not found in current directory. Please run from workspace root.")

    print("Starting build process...")
    # 依次执行编译命令
    for cmd in BUILD_COMMANDS:
        print(f"Executing: {cmd}")
        ret = subprocess.call(cmd, shell=True)
        if ret != 0:
            print(f"Build failed: {cmd}")
            sys.exit(1)
    print("Build finished successfully.")

if __name__ == "__main__":
    run_build()
