#!/usr/bin/env python3

import os
import pandas as pd
import json
import argparse
import sys

def convert_isa_map_to_geojson(input_file, output_file):
    print(f"Converting {input_file} to {output_file}...")
    
    if not os.path.exists(input_file):
        print(f"Error: Input file {input_file} not found.")
        return False

    try:
        # 读取数据 (使用 Pandas 读取 CSV)
        df = pd.read_csv(input_file)
        
        if df.empty:
            print("Warning: Input file is empty.")
            return False

        # 清理列名 (预防列名包含空格)
        df.columns = df.columns.str.strip()

        # 按 host_tile_id 和 local_id 分组
        grouped = df.groupby(['host_tile_id', 'local_id'])

        features = []

        # 遍历每个分组，构建 GeoJSON Feature
        for (tile_id, local_id), group in grouped:
            # 提取经纬度坐标
            coordinates = group[['lon', 'lat']].values.tolist()
            
            if len(coordinates) < 2:
                # 忽略点数少于2的无效线条
                continue

            # 确保 direction 存在
            direction_val = int(group['direction'].iloc[0]) if 'direction' in group.columns else 0

            # 创建 GeoJSON Feature 对象 (模拟 shapely/geopandas 输出结构)
            feature = {
                "type": "Feature",
                "geometry": {
                    "type": "LineString",
                    "coordinates": coordinates
                },
                "properties": {
                    "host_tile_id": int(tile_id),
                    "local_id": int(local_id),
                    "direction": direction_val
                }
            }
            features.append(feature)

        if not features:
            print("Warning: No valid geometries found to convert.")
            return False

        # 创建 FeatureCollection 对象
        geojson_obj = {
            "type": "FeatureCollection",
            "features": features
        }

        # 导出为 GeoJSON 文件
        # 使用 json.dump 生成
        with open(output_file, 'w') as f:
            json.dump(geojson_obj, f, indent=2)
            
        print(f"Successfully generated: {output_file}")
        print(f"Total features: {len(features)}")
        return True

    except Exception as e:
        print(f"Error during conversion: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    parser = argparse.ArgumentParser(description="Convert isa_map.txt to GeoJSON")
    parser.add_argument("--input", default="/apollo/isa_map.txt", help="Input txt file path")
    parser.add_argument("--output-dir", default=".", help="Output directory for GeoJSON")
    parser.add_argument("--dataset-name", required=True, help="Name of the dataset (used for output filename)")
    
    args = parser.parse_args()

    output_filename = f"map_{args.dataset_name}.geojson"
    output_path = os.path.join(args.output_dir, output_filename)

    convert_isa_map_to_geojson(args.input, output_path)

if __name__ == "__main__":
    main()
