import argparse
import os
from pathlib import Path
import re
import time
from glob import glob
from collections import defaultdict
import multiprocessing

import numpy as np
import pandas as pd
from skimage import io
import matplotlib.pyplot as plt
import seaborn as sns

# =============================================================================
# 1. 用户配置区域 (USER CONFIGURATION)
# =============================================================================

# --- 输入和输出路径 ---
DATA_DIR = ""
RESULTS_DIR = str(Path(__file__).resolve().parent / "results")

# --- 实验参数 ---
FILENAME_PATTERN = re.compile(r".*t(\d{2})xy(\d{2})_Simple Segmentation\.tif")
TIME_INTERVAL_MINUTES = None
INTERVENTION_FRAME = None

# --- 实验分组 (手动指定) ---
GROUP_1_SITES = []
GROUP_1_NAME = None
GROUP_2_NAME = None

# --- 数据过滤 ---
SITES_TO_EXCLUDE = []


# =============================================================================
# 2. 核心分析函数 (修改为计算细胞区域)
# =============================================================================
def process_site(args):
    """
    处理单个成像视野(Site)的所有时间点图像。
    计算细胞区域占总图像面积的百分比。
    """
    site_id, file_paths, condition = args
    print(f"开始处理: {condition} - {site_id} ({len(file_paths)} frames)")

    site_data = []
    file_paths.sort()

    for fpath in file_paths:
        match = FILENAME_PATTERN.match(fpath)
        if not match: continue
        frame_num = int(match.group(1))
        try:
            image_mask = io.imread(fpath)
            total_pixels = image_mask.size
            if total_pixels == 0:
                print(f"警告: 图像 {fpath} 为空. 跳过.")
                continue

            # 修改：计算非背景像素（即细胞像素）
            # 假设背景像素值为2，细胞像素值为其他值（通常为0或1）
            cell_pixels = np.sum(image_mask != 2)
            cell_percentage = (cell_pixels / total_pixels) * 100

            site_data.append({
                'condition': condition,
                'site': site_id,
                'frame': frame_num,
                'cell_percentage': cell_percentage  # 改为cell_percentage
            })
        except Exception as e:
            print(f"错误: 无法读取文件 {fpath}. 跳过. 错误信息: {e}")

    return pd.DataFrame(site_data) if site_data else pd.DataFrame()


# =============================================================================
# 3. 主执行函数 (修改相关变量名)
# =============================================================================
def main(argv=None):
    global DATA_DIR, RESULTS_DIR, TIME_INTERVAL_MINUTES, INTERVENTION_FRAME
    global GROUP_1_SITES, GROUP_1_NAME, GROUP_2_NAME, SITES_TO_EXCLUDE
    parser = argparse.ArgumentParser(description="Quantify cell-covered area in labelled segmentation images.")
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path(RESULTS_DIR))
    parser.add_argument("--frame-interval-minutes", type=float, required=True)
    parser.add_argument("--intervention-frame", type=int, required=True)
    parser.add_argument("--group1-name", required=True)
    parser.add_argument("--group2-name", required=True)
    parser.add_argument("--group1-sites", nargs="+", required=True)
    parser.add_argument("--exclude-sites", nargs="*", default=[])
    args = parser.parse_args(argv)
    if not args.input_dir.is_dir():
        parser.error("--input-dir must be an existing directory.")
    if not np.isfinite(args.frame_interval_minutes) or args.frame_interval_minutes <= 0:
        parser.error("--frame-interval-minutes must be a finite positive number.")
    if args.intervention_frame < 2:
        parser.error("--intervention-frame must be at least 2 to leave baseline frames.")
    if args.group1_name == args.group2_name:
        parser.error("Group names must be distinct.")
    DATA_DIR = str(args.input_dir.resolve())
    RESULTS_DIR = str(args.output_dir.resolve())
    TIME_INTERVAL_MINUTES = args.frame_interval_minutes
    INTERVENTION_FRAME = args.intervention_frame
    GROUP_1_NAME, GROUP_2_NAME = args.group1_name, args.group2_name
    GROUP_1_SITES, SITES_TO_EXCLUDE = args.group1_sites, args.exclude_sites
    start_time = time.time()

    # --- 文件发现 ---
    print("步骤 1: 正在查找文件...")
    all_files = glob(os.path.join(DATA_DIR, '**', '*.tif'), recursive=True)
    sites_in_data = defaultdict(list)
    for f in all_files:
        match = FILENAME_PATTERN.match(f)
        if match:
            site_id = f"xy{match.group(2)}"
            sites_in_data[site_id].append(f)
    if not sites_in_data:
        print("错误: 在指定目录下未找到符合命名规则的文件。");
        return

    # --- 手动排除 ---
    if SITES_TO_EXCLUDE:
        print(f"\n步骤 1.1: 根据 SITES_TO_EXCLUDE 列表进行手动过滤...")
        for site_to_exclude in SITES_TO_EXCLUDE:
            if site_to_exclude in sites_in_data:
                del sites_in_data[site_to_exclude];
                print(f"  - 已排除视野: {site_to_exclude}")

    print(f"\n在数据文件夹中发现 {len(sites_in_data)} 个有效视野。")

    # --- 动态生成分组 ---
    print("\n步骤 1.5: 正在根据规则动态分组...")
    group_1_sites_def = set(GROUP_1_SITES)
    all_found_sites = set(sites_in_data.keys())
    actual_group_1_sites = sorted(list(all_found_sites.intersection(group_1_sites_def)))
    actual_group_2_sites = sorted(list(all_found_sites - group_1_sites_def))
    GROUP_MAPPING = {GROUP_1_NAME: actual_group_1_sites, GROUP_2_NAME: actual_group_2_sites}
    print("分组完成:")
    print(f"  - {GROUP_1_NAME}: {GROUP_MAPPING.get(GROUP_1_NAME, [])}")
    print(f"  - {GROUP_2_NAME}: {GROUP_MAPPING.get(GROUP_2_NAME, [])}")

    # --- 并行处理 ---
    print("\n步骤 2: 开始并行处理...")
    site_to_condition = {site: cond for cond, sites in GROUP_MAPPING.items() for site in sites}
    tasks = [(sid, files, site_to_condition[sid]) for sid, files in sites_in_data.items() if sid in site_to_condition]
    if not tasks:
        print("No sites remain for analysis.")
        return
    with multiprocessing.Pool(processes=min(len(tasks), multiprocessing.cpu_count())) as pool:
        results_list = pool.map(process_site, tasks)

    # --- 数据整合与后处理 ---
    print("\n步骤 3: 正在整合与进行基线校正...")
    if not results_list: print("错误：没有成功处理任何数据。"); return
    df_raw = pd.concat(results_list, ignore_index=True)
    if df_raw.empty: print("错误: 所有任务都未能成功处理。"); return

    # 修改：使用cell_percentage而不是background_percentage
    baseline_frames_df = df_raw[df_raw['frame'] < INTERVENTION_FRAME]
    baseline_means = baseline_frames_df.groupby(['condition', 'site'])['cell_percentage'].mean().rename(
        'baseline_cell_percentage').reset_index()
    df_processed = pd.merge(df_raw, baseline_means, on=['condition', 'site'])
    df_processed['percentage_change_from_baseline'] = df_processed['cell_percentage'] - df_processed[
        'baseline_cell_percentage']
    df_processed['time_minutes'] = (df_processed['frame'] - 1) * TIME_INTERVAL_MINUTES
    print("数据处理与校正完成。")

    # --- 保存结果 ---
    print("\n步骤 4: 正在保存处理后的数据...")
    os.makedirs(RESULTS_DIR, exist_ok=True)
    csv_path = os.path.join(RESULTS_DIR, 'processed_cell_area_baseline_corrected_data.csv')
    df_processed.to_csv(csv_path, index=False)
    print(f"数据已保存至: {csv_path}")

    # --- 准备用于绘图和Prism输出的数据 ---
    # 1. 获取终点数据 (每个site最后一帧的细胞百分比)
    # 先找出每个site的最大帧号，然后获取对应的数据
    max_frame_per_site = df_processed.groupby(['condition', 'site'])['frame'].max().reset_index()
    max_frame_per_site.rename(columns={'frame': 'max_frame'}, inplace=True)

    # 合并以获取每个site最后一帧的数据
    df_end_points = pd.merge(df_processed, max_frame_per_site,
                             left_on=['condition', 'site', 'frame'],
                             right_on=['condition', 'site', 'max_frame'])

    # 如果仍有重复，取每个site的平均值（防止同一帧有多个记录）
    df_end_points = df_end_points.groupby(['condition', 'site']).agg({
        'cell_percentage': 'mean'  # 如果有重复，取平均
    }).reset_index()
    df_end_points['timepoint'] = 'End_Point'

    # 2. 获取起点数据 (使用已计算的基线平均值作为原始细胞百分比)
    df_start_points = baseline_means.copy()
    df_start_points['timepoint'] = 'Start_Point'
    df_start_points.rename(columns={'baseline_cell_percentage': 'cell_percentage'}, inplace=True)

    # 3. 合并起点和终点数据到一个DataFrame中
    df_for_plot_and_prism = pd.concat([
        df_start_points,
        df_end_points[['condition', 'site', 'timepoint', 'cell_percentage']]
    ], ignore_index=True)

    # --- 生成用于 Prism 的起点-终点数据 CSV ---
    print("\n步骤 4.6: 正在生成用于 Prism 的起点-终点数据 CSV...")
    try:
        # 将长格式数据转换为宽格式，每组（如VEcad_Start, VEcad_End）一列
        prism_data_dict = {}
        for (condition, timepoint), group in df_for_plot_and_prism.groupby(['condition', 'timepoint']):
            column_name = f"{condition}_{timepoint}"
            values = group['cell_percentage'].reset_index(drop=True)
            prism_data_dict[column_name] = values

        df_for_prism_start_end = pd.DataFrame(prism_data_dict)

        # 确保列的顺序是 Start, End, Start, End...
        desired_order = []
        conditions_in_order = [GROUP_1_NAME, GROUP_2_NAME]
        for cond in conditions_in_order:
            start_col = f"{cond}_Start_Point"
            end_col = f"{cond}_End_Point"
            if start_col in df_for_prism_start_end.columns:
                desired_order.append(start_col)
            if end_col in df_for_prism_start_end.columns:
                desired_order.append(end_col)

        df_for_prism_start_end = df_for_prism_start_end[desired_order]

        prism_csv_path = os.path.join(RESULTS_DIR, 'cell_area_start_end_comparison_for_prism.csv')
        df_for_prism_start_end.to_csv(prism_csv_path, index=False)
        print(f"为 Prism 准备的起点-终点数据已保存至: {prism_csv_path}")

    except Exception as e:
        print(f"错误: 无法生成用于 Prism 的起点-终点 CSV 文件。错误信息: {e}")

    # --- 数据可视化 ---
    print("\n步骤 5: 正在生成可视化图表...")
    plot_dir = os.path.join(RESULTS_DIR, 'plots')
    os.makedirs(plot_dir, exist_ok=True)

    # 起点与终点细胞百分比对比图
    print("正在生成起点-终点比较图...")
    plt.figure(figsize=(8, 7))
    sns.set_style("ticks")

    sns.stripplot(
        data=df_for_plot_and_prism,
        x='condition',
        y='cell_percentage',
        hue='timepoint',
        jitter=True,
        dodge=True,
        alpha=0.8,
        size=6
    )

    sns.despine()
    plt.title('Cell Area Percentage at Start vs. End Points', fontsize=16)
    plt.xlabel('Condition', fontsize=12)
    plt.ylabel('Cell Area (%)', fontsize=12)
    plt.legend(title='Timepoint', frameon=False)
    plt.tight_layout()
    plt.savefig(os.path.join(plot_dir, 'cell_area_start_end_comparison_stripplot.png'), dpi=300)
    plt.close()
    print("起点-终点比较图已保存。")

    end_time = time.time()
    print(f"\n✅ 分析完成！总耗时: {end_time - start_time:.2f} 秒。")


# --- 脚本执行入口 ---
if __name__ == '__main__':
    multiprocessing.freeze_support()
    main()
