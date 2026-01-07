# ISA 批量离线回灌与自动化测试工具使用指南

本工具集用于 ISA (Intelligent Speed Assistance) 项目的批量数据离线回灌、结果提取、自动化对比和地图生成。

## 1. 快速上手

在 Apollo Docker 环境中运行以下命令：

### 1.1 自动化回归测试 
一键完成编译、批量回放、结果提取和与基准版本 (Baseline) 的自动对比。
```bash
bash modules/util/batch_replay_ISA/auto_run_isa_test.sh
```

### 1.2 仅执行批量回灌
执行编译并批量回放指定数据集，提取 CSV 结果。
```bash
# 1. 编译
python3 modules/util/batch_replay_ISA/build_isa.py

# 2. 批量回灌
python3 modules/util/batch_replay_ISA/batch_replay_isa.py
```

### 1.3 仅生成 Map GeoJSON
批量回放并提取 `isa_map.txt` 转换为可视化 GeoJSON 文件。
```bash
python3 modules/util/batch_replay_ISA/generate_isa_map.py
```

---

## 2. 详细配置说明

### 2.1 修改测试数据集
编辑 `modules/util/batch_replay_ISA/batch_replay_isa.py`：
```python
# 修改数据根目录
DEFAULT_DATA_ROOT = "data/Record_data/Spain/tmp"

# 修改需要回灌的数据集文件夹名称列表
DEFAULT_DATASETS = [
    "question22",
    "question27",
    # ... 添加更多
]
```

### 2.2 修改回归测试基准版本
编辑 `modules/util/batch_replay_ISA/auto_run_isa_test.sh`：
```bash
# 修改参考真值文件夹名称 (位于 data/batch_replay_isa/ 下)
REF_FOLDER_NAME="2026_01_05_12_54_59"
```

---

## 3. 输出结果

所有结果默认保存在 `data/batch_replay_isa/<时间戳>/` 目录下：

*   **`*_isa_mapmatch.csv`**: ISA 匹配结果 (经纬度、LocalID 等)
*   **`*_gnss_single.csv`**: GNSS 定位数据
*   **`*_fusion.csv`**: 融合定位数据
*   **`inconsistent_local_id_summary.csv`**: 如果运行了对比脚本，会自动生成 LocalID 不一致的汇总表。
*   **`comparison_results_.../`**: 包含详细的对比图表 (误差曲线、LocalID 匹配状态图)。

---

## 4. 适配其他项目指南

如果需要将此工具移植到其他项目 (如 NOA, APA 等)，请重点修改以下内容：

### 4.1 进程与调度配置
在 `batch_replay_isa.py` 和 `generate_isa_map.py` 中修改：
*   **Mainboard 启动命令 (`MAINBOARD_CMDS`)**:
    *   修改为目标项目需要的 DAG 文件路径。
    *   例如：`modules/planning/dag/planning.dag`。
*   **动态库依赖 (`extra_libs`)**:
    *   不同项目可能依赖不同的第三方库 (如 TensorRT, CUDA 等)。
    *   检查并修改 `LD_LIBRARY_PATH` 设置部分，确保所有 `.so` 库都能被找到。

### 4.2 编译配置
在 `build_isa.py` 中修改：
*   **编译目标 (`BUILD_COMMANDS`)**:
    *   修改为目标项目对应的组件库 (Component so)。
    *   例如：`./main.sh build modules/planning:planning_component_lib.so ...`

### 4.3 数据提取逻辑
在 `batch_replay_isa.py` 的 `extract_isa_results` 函数中：
*   **日志文件名**: 修改为目标模块的日志文件 (如 `planning.log.INFO`).
*   **提取关键字**: 修改 `if "[ISAResult]" in line:` 等逻辑，适配目标模块的日志格式。
*   **CSV 字段**: 根据新的日志内容调整 CSV 表头和解析逻辑。

### 4.4 topic配置
在 `batch_replay_isa.py` 中修改：
*   **回放 Channel (`CHANNELS`)**:
    *   列出目标模块运行所需的所有输入 Topic。
    *   例如：`/apollo/perception/obstacles`, `/apollo/routing/response` 等。

---

## 5. 附录：如何查找动态库路径 (LD_LIBRARY_PATH)

在配置 `batch_replay_isa.py` 的 `LD_LIBRARY_PATH` 时，需要找到组件依赖的所有 `.so` 文件路径。以下是查找方法：

### 5.1 方法一：分析 BUILD 文件 (查找专用库)
对于项目特有的库 (如本例中的 `ocm_lib`)，必须查看组件的 `BUILD` 文件。

**以 ISA 为例：**
1.  **定位 BUILD 文件**：查看目标组件的 BUILD 文件，例如 `modules/mpc/mpc_drv_ctap_noa_map/src/BUILD`。
2.  **查找依赖规则**：找到 `cc_binary` 或 `cc_library` 规则，查看 `deps` (依赖) 或 `srcs` (源文件)。
3.  **追踪路径**：在该 BUILD 文件中，发现 `libs_here_x86` 规则，它引用了文件 `ocm-access-manager-cpp/lib_x86/here/libocm-access-manager-cpp.so` 等。
4.  **确定物理路径**：根据 BUILD 文件中的相对路径，确定其在工作区中的绝对位置：`modules/mpc/mpc_drv_ctap_noa_map/src/ocm-access-manager-cpp/lib_x86/here`。

**您的新项目操作步骤：**
1.  找到您要回放的模块目录 (如 `modules/planning`).
2.  打开其目录下的 `BUILD` 文件。
3.  搜索 `.so` 引用，或查看 `deps` 中引用的第三方库名称。
4.  在终端使用 `ls -R <目录> | grep .so` 确认该路径下确实存在动态库。

### 5.2 方法二：查看 third_party 目录 (查找通用库)
对于 Apollo 通用的第三方库 (如 `fastrtps`, `protobuf`)，直接在工作区的 `third_party` 目录下查找。

**常用库路径示例：**
*   **Cyber RT 核心库**: `cyber_release/lib/x86_64` (固定位置)
*   **FastRTPS**: `third_party/fastrtps/fast-rtps/lib/x86_64` (查看 `third_party/fastrtps` 目录结构确定)
*   **Protobuf**: `third_party/protobuf/lib/x86_64`
*   **Glog**: `third_party/glog_gflags/lib/x86_64`
*   **Coords**: `third_party/coords/x86` (注意有些库区分 x86/arm 子目录)

**配置原则：**
将所有找到的、包含 `.so` 文件的**目录路径**，添加到脚本的 `extra_libs` 列表及 `LD_LIBRARY_PATH` 环境变量中。

