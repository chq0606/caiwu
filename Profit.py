"""
科大讯飞利润表财务预测
预测期间：2026-2028年
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.ticker import FuncFormatter
import warnings
warnings.filterwarnings('ignore')

# 设置中文字体
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'SimSun']
plt.rcParams['axes.unicode_minus'] = False

# ==================== 第一部分：数据读取 ====================
print("=" * 60)
print("第一部分：数据读取")
print("=" * 60)

# 1. 读取分赛道收入数据
revenue_path = r"E:\vscode_python\kuaijianli\分赛道(1).xlsx"
df_revenue = pd.read_excel(revenue_path, sheet_name='分季度', header=1)
print("\n分季度收入数据列名：", df_revenue.columns.tolist())
print(df_revenue.head())

# 2. 读取业务量变现率数据
biz_path = r"E:\vscode_python\kuaijianli\业务量变现率.xlsx"
df_biz = pd.read_excel(biz_path, sheet_name='Sheet1', header=None)
print("\n业务量变现率数据：")
print(df_biz)

# 3. 读取分产品成本毛利率数据
df_cost = pd.read_excel(revenue_path, sheet_name='分产品', header=1)
print("\n分产品成本毛利率数据列名：", df_cost.columns.tolist())
print(df_cost.head())
print("11111111111111111111111111111111111111")
print(df_cost)
# 4. 读取利润表数据
income_path = r"E:\vscode_python\kuaijianli\科大讯飞财务数据\利润表.xlsx"
df_income = pd.read_excel(income_path, sheet_name='Sheet1')
print("\n利润表数据列名：", df_income.columns.tolist())
print(df_income.head())

# 5. 读取研发数据
df_rd = pd.read_excel(revenue_path, sheet_name='研发', header=0)
print("\n研发数据：")
print(df_rd)

# ==================== 第二部分：数据预处理 ====================
print("\n" + "=" * 60)
print("第二部分：数据预处理")
print("=" * 60)

# 清理时间列中的NaN值
df_revenue = df_revenue.dropna(subset=[df_revenue.columns[0]])  # 删除时间列为空的行

# 处理分季度收入数据
# 根据图片，列结构为：时间, 智慧教育(金额,占比), 开放平台及消费者业务(金额,占比), 智慧城市(金额,占比), 其他(金额,占比), 总收入
df_revenue.columns = ['时间', '智慧教育_金额', '智慧教育_占比', '开放平台_金额', '开放平台_占比', '智慧城市_金额', '智慧城市_占比', '其他_金额', '其他_占比', '总收入']

# 清理数据，确保数值列为数值类型
for col in ['智慧教育_金额', '开放平台_金额', '智慧城市_金额', '其他_金额', '总收入']:
    df_revenue[col] = pd.to_numeric(df_revenue[col], errors='coerce')

print("\n处理后的分季度收入数据：")
print(df_revenue)

# 处理业务量变现率数据
# 根据图片结构：第一行是年份(2021-2024)，后面是各业务的数量指标
# 重新构建业务量数据
years = [2021, 2022, 2023, 2024]
biz_data = {
    '年份': years,
    '智慧教育_地级市数量': [87, 99, 108, 127],  # 从图片读取
    '开放平台_开发者团队数_万': [293, 398.15, 788, 802],  # 从图片读取
    '其他_汽车累计出货量_万': [3900, 4610, 5360, 6300]  # 从图片读取
}
df_biz_clean = pd.DataFrame(biz_data)
print("\n处理后的业务量数据：")
print(df_biz_clean)

# 季节性分部比例
seasonal_ratio = {
    '智慧教育': {'Q1': 0.142, 'Q2': 0.231, 'Q3': 0.251, 'Q4': 0.376},
    '开放平台': {'Q1': 0.176, 'Q2': 0.243, 'Q3': 0.261, 'Q4': 0.319},
    '智慧城市': {'Q1': 0.113, 'Q2': 0.264, 'Q3': 0.187, 'Q4': 0.436},
    '其他': {'Q1': 0.203, 'Q2': 0.203, 'Q3': 0.267, 'Q4': 0.327}
}

# ==================== 第三部分：收入预测 ====================
print("\n" + "=" * 60)
print("第三部分：收入预测")
print("=" * 60)

# 3.1 计算各赛道年度收入（2021-2024）
def get_annual_revenue(df_revenue, track_name):
    """计算某赛道的年度收入"""
    annual_rev = {}
    for year in [2021, 2022, 2023, 2024]:
        year_data = df_revenue[df_revenue['时间'].str.contains(str(year))]
        annual_rev[year] = year_data[f'{track_name}_金额'].sum()
    return annual_rev

# 智慧教育年度收入
edu_annual = get_annual_revenue(df_revenue, '智慧教育')
print("\n智慧教育年度收入：", edu_annual)

# 开放平台年度收入
platform_annual = get_annual_revenue(df_revenue, '开放平台')
print("开放平台年度收入：", platform_annual)

# 智慧城市年度收入
city_annual = get_annual_revenue(df_revenue, '智慧城市')
print("智慧城市年度收入：", city_annual)

# 其他业务年度收入
other_annual = get_annual_revenue(df_revenue, '其他')
print("其他业务年度收入：", other_annual)

# 3.2 智慧教育收入预测（地级市数量 × 单个地级市平均收入）
print("\n--- 智慧教育收入预测 ---")
edu_cities = df_biz_clean['智慧教育_地级市数量'].values  # [87, 99, 108, 127]
edu_rev_list = [edu_annual[y] for y in years]

# 计算单个地级市平均收入
edu_arpu = [edu_rev_list[i] / edu_cities[i] for i in range(4)]
print(f"地级市数量: {edu_cities}")
print(f"年度收入: {edu_rev_list}")
print(f"单个地级市平均收入: {edu_arpu}")

# 计算增长率
edu_city_growth = [(edu_cities[i+1] / edu_cities[i] - 1) for i in range(3)]
edu_arpu_growth = [(edu_arpu[i+1] / edu_arpu[i] - 1) for i in range(3)]
print(f"地级市数量增长率: {edu_city_growth}")
print(f"单个地级市平均收入增长率: {edu_arpu_growth}")

# 加权平均增长率：0.5×最近一年 + 0.3×前一年 + 0.2×再前一年
edu_city_growth_pred = 0.5 * edu_city_growth[2] + 0.3 * edu_city_growth[1] + 0.2 * edu_city_growth[0]
edu_arpu_growth_pred = 0.5 * edu_arpu_growth[2] + 0.3 * edu_arpu_growth[1] + 0.2 * edu_arpu_growth[0]
print(f"预测用地级市数量增长率: {edu_city_growth_pred:.4f}")
print(f"预测用单个地级市平均收入增长率: {edu_arpu_growth_pred:.4f}")

# 预测2025-2028年
edu_pred = {}
last_cities = edu_cities[-1]
last_arpu = edu_arpu[-1]
for year in [2025, 2026, 2027, 2028]:
    last_cities = last_cities * (1 + edu_city_growth_pred)
    last_arpu = last_arpu * (1 + edu_arpu_growth_pred)
    edu_pred[year] = last_cities * last_arpu
print(f"智慧教育预测年度收入: {edu_pred}")

# 3.3 开放平台收入预测（开发者团队数 × 单个开发者团队平均收入）
print("\n--- 开放平台收入预测 ---")
platform_devs = [293., 398.15, 578., 802.]  # 手动更新数据
print(f"校正后的开发者团队数(万): {platform_devs}")
platform_rev_list = [platform_annual[y] for y in years]

# 计算单个开发者团队平均收入
platform_arpu = [platform_rev_list[i] / platform_devs[i] for i in range(4)]
print(f"开发者团队数(万): {platform_devs}")
print(f"年度收入: {platform_rev_list}")
print(f"单个开发者团队平均收入: {platform_arpu}")

# 计算增长率
platform_dev_growth = [(platform_devs[i+1] / platform_devs[i] - 1) for i in range(3)]
platform_arpu_growth = [(platform_arpu[i+1] / platform_arpu[i] - 1) for i in range(3)]
print(f"开发者团队数增长率: {platform_dev_growth}")
print(f"单个开发者团队平均收入增长率: {platform_arpu_growth}")

# 加权平均增长率
platform_dev_growth_pred = 0.5 * platform_dev_growth[2] + 0.3 * platform_dev_growth[1] + 0.2 * platform_dev_growth[0]
platform_arpu_growth_pred = 0.5 * platform_arpu_growth[2] + 0.3 * platform_arpu_growth[1] + 0.2 * platform_arpu_growth[0]
print(f"预测用开发者团队数增长率: {platform_dev_growth_pred:.4f}")
print(f"预测用单个开发者团队平均收入增长率: {platform_arpu_growth_pred:.4f}")

# 预测2025-2028年
platform_pred = {}
last_devs = platform_devs[-1]
last_arpu_p = platform_arpu[-1]
for year in [2025, 2026, 2027, 2028]:
    last_devs = last_devs * (1 + platform_dev_growth_pred)
    last_arpu_p = last_arpu_p * (1 + platform_arpu_growth_pred)
    platform_pred[year] = last_devs * last_arpu_p
print(f"开放平台预测年度收入: {platform_pred}")

# 3.4 其他业务收入预测（汽车累计出货量 × 单位出货量平均收入）
print("\n--- 其他业务收入预测 ---")
other_cars = df_biz_clean['其他_汽车累计出货量_万'].values
other_rev_list = [other_annual[y] for y in years]

# 计算单位出货量平均收入
other_arpu = [other_rev_list[i] / other_cars[i] for i in range(4)]
print(f"汽车累计出货量(万): {other_cars}")
print(f"年度收入: {other_rev_list}")
print(f"单位出货量平均收入: {other_arpu}")

# 计算增长率
other_car_growth = [(other_cars[i+1] / other_cars[i] - 1) for i in range(3)]
other_arpu_growth = [(other_arpu[i+1] / other_arpu[i] - 1) for i in range(3)]
print(f"汽车出货量增长率: {other_car_growth}")
print(f"单位出货量平均收入增长率: {other_arpu_growth}")

# 加权平均增长率
other_car_growth_pred = 0.5 * other_car_growth[2] + 0.3 * other_car_growth[1] + 0.2 * other_car_growth[0]
other_arpu_growth_pred = 0.5 * other_arpu_growth[2] + 0.3 * other_arpu_growth[1] + 0.2 * other_arpu_growth[0]
print(f"预测用汽车出货量增长率: {other_car_growth_pred:.4f}")
print(f"预测用单位出货量平均收入增长率: {other_arpu_growth_pred:.4f}")

# 预测2025-2028年
other_pred = {}
last_cars = other_cars[-1]
last_arpu_o = other_arpu[-1]
for year in [2025, 2026, 2027, 2028]:
    last_cars = last_cars * (1 + other_car_growth_pred)
    last_arpu_o = last_arpu_o * (1 + other_arpu_growth_pred)
    other_pred[year] = last_cars * last_arpu_o
print(f"其他业务预测年度收入: {other_pred}")

# 3.5 智慧城市收入预测（季度同比增速均值回归）
print("\n--- 智慧城市收入预测 ---")
# 使用年度数据进行预测
city_rev_list = [city_annual[y] for y in years]
print(f"智慧城市年度收入: {city_rev_list}")

# 计算年度同比增速
city_yoy_growth = [(city_rev_list[i+1] / city_rev_list[i] - 1) for i in range(3)]
print(f"智慧城市年度同比增速: {city_yoy_growth}")

# 截尾均值（去掉最大最小值后的均值，如果只有3个值则取中位数）
city_growth_trimmed = np.median(city_yoy_growth)
print(f"截尾均值增速: {city_growth_trimmed:.4f}")

# 均值回归预测：a=0.6
alpha = 0.6
city_pred = {}
last_growth = city_yoy_growth[-1]  # 最近一年的增速
last_rev = city_rev_list[-1]

for year in [2025, 2026, 2027, 2028]:
    # 均值回归：预测增速 = a × 最近增速 + (1-a) × 截尾均值
    pred_growth = alpha * last_growth + (1 - alpha) * city_growth_trimmed
    last_rev = last_rev * (1 + pred_growth)
    city_pred[year] = last_rev
    last_growth = pred_growth  # 更新最近增速
    print(f"{year}:{last_growth}")
print(f"智慧城市预测年度收入: {city_pred}")

# 3.6 汇总年度收入预测并按季度分解
print("\n--- 汇总年度收入预测 ---")

# 历史年度收入
historical_annual = {
    2021: {'智慧教育': edu_annual[2021], '开放平台': platform_annual[2021], 
           '智慧城市': city_annual[2021], '其他': other_annual[2021]},
    2022: {'智慧教育': edu_annual[2022], '开放平台': platform_annual[2022], 
           '智慧城市': city_annual[2022], '其他': other_annual[2022]},
    2023: {'智慧教育': edu_annual[2023], '开放平台': platform_annual[2023], 
           '智慧城市': city_annual[2023], '其他': other_annual[2023]},
    2024: {'智慧教育': edu_annual[2024], '开放平台': platform_annual[2024], 
           '智慧城市': city_annual[2024], '其他': other_annual[2024]},
}

# 2025年需要特殊处理（已有Q1、Q2数据）
# 从df_revenue获取2025年已有数据
rev_2025_q1q2 = df_revenue[df_revenue['时间'].str.contains('2025')]
edu_2025_h1 = rev_2025_q1q2['智慧教育_金额'].sum()
platform_2025_h1 = rev_2025_q1q2['开放平台_金额'].sum()
city_2025_h1 = rev_2025_q1q2['智慧城市_金额'].sum()
other_2025_h1 = rev_2025_q1q2['其他_金额'].sum()

print(f"2025年上半年已有数据：")
print(f"  智慧教育: {edu_2025_h1:.2f}")
print(f"  开放平台: {platform_2025_h1:.2f}")
print(f"  智慧城市: {city_2025_h1:.2f}")
print(f"  其他: {other_2025_h1:.2f}")

# 根据季节性比例推算2025年全年
# H1占比 = Q1占比 + Q2占比
edu_h1_ratio = seasonal_ratio['智慧教育']['Q1'] + seasonal_ratio['智慧教育']['Q2']
platform_h1_ratio = seasonal_ratio['开放平台']['Q1'] + seasonal_ratio['开放平台']['Q2']
city_h1_ratio = seasonal_ratio['智慧城市']['Q1'] + seasonal_ratio['智慧城市']['Q2']
other_h1_ratio = seasonal_ratio['其他']['Q1'] + seasonal_ratio['其他']['Q2']

# 推算2025年全年收入
edu_2025_full = edu_2025_h1 / edu_h1_ratio
platform_2025_full = platform_2025_h1 / platform_h1_ratio
city_2025_full = city_2025_h1 / city_h1_ratio
other_2025_full = other_2025_h1 / other_h1_ratio

historical_annual[2025] = {
    '智慧教育': edu_2025_full,
    '开放平台': platform_2025_full,
    '智慧城市': city_2025_full,
    '其他': other_2025_full
}

# 预测年度收入
predicted_annual = {
    2026: {'智慧教育': edu_pred[2026], '开放平台': platform_pred[2026], 
           '智慧城市': city_pred[2026], '其他': other_pred[2026]},
    2027: {'智慧教育': edu_pred[2027], '开放平台': platform_pred[2027], 
           '智慧城市': city_pred[2027], '其他': other_pred[2027]},
    2028: {'智慧教育': edu_pred[2028], '开放平台': platform_pred[2028], 
           '智慧城市': city_pred[2028], '其他': other_pred[2028]},
}

# 合并所有年度数据
all_annual = {**historical_annual, **predicted_annual}

# 按季度分解
def decompose_to_quarters(annual_data, seasonal_ratio):
    """将年度数据按季节性比例分解为季度数据"""
    quarterly_data = []
    for year, tracks in annual_data.items():
        for q in ['Q1', 'Q2', 'Q3', 'Q4']:
            row = {'时间': f'{year}{q}'}
            for track in ['智慧教育', '开放平台', '智慧城市', '其他']:
                row[f'{track}_金额'] = tracks[track] * seasonal_ratio[track][q]
            row['总收入'] = sum([row[f'{t}_金额'] for t in ['智慧教育', '开放平台', '智慧城市', '其他']])
            quarterly_data.append(row)
    return pd.DataFrame(quarterly_data)

# 生成完整的季度收入预测表
df_revenue_pred = decompose_to_quarters(all_annual, seasonal_ratio)

# 对于2025年，使用实际的Q1、Q2数据
for idx, row in df_revenue.iterrows():
    if '2025' in str(row['时间']):
        time_val = row['时间']
        mask = df_revenue_pred['时间'] == time_val
        if mask.any():
            df_revenue_pred.loc[mask, '智慧教育_金额'] = row['智慧教育_金额']
            df_revenue_pred.loc[mask, '开放平台_金额'] = row['开放平台_金额']
            df_revenue_pred.loc[mask, '智慧城市_金额'] = row['智慧城市_金额']
            df_revenue_pred.loc[mask, '其他_金额'] = row['其他_金额']
            df_revenue_pred.loc[mask, '总收入'] = row['总收入']

# 对于2021-2024年，使用实际数据
for idx, row in df_revenue.iterrows():
    time_val = row['时间']
    if any(str(y) in str(time_val) for y in [2021, 2022, 2023, 2024]):
        mask = df_revenue_pred['时间'] == time_val
        if mask.any():
            df_revenue_pred.loc[mask, '智慧教育_金额'] = row['智慧教育_金额']
            df_revenue_pred.loc[mask, '开放平台_金额'] = row['开放平台_金额']
            df_revenue_pred.loc[mask, '智慧城市_金额'] = row['智慧城市_金额']
            df_revenue_pred.loc[mask, '其他_金额'] = row['其他_金额']
            df_revenue_pred.loc[mask, '总收入'] = row['总收入']

print("\n完整季度收入预测表：")
print(df_revenue_pred)

# ==================== 第四部分：毛利率与成本预测 ====================

print("\n" + "=" * 60)
print("第四部分：毛利率与成本预测")
print("=" * 60)

# 4.0 首先处理利润表数据（提前处理，因为需要用到营业成本）
# 转置利润表，使科目为列，时间为行
df_income_t = df_income.set_index(df_income.columns[0]).T
df_income_t.index.name = '时间'
df_income_t = df_income_t.reset_index()

# 将所有数值列转换为数值类型（除了'时间'列）
for col in df_income_t.columns:
    if col != '时间':
        # 如果是字符串类型，先去除逗号
        if df_income_t[col].dtype == 'object':  # 注意：Series用.dtype，不是.dtypes
            df_income_t[col] = df_income_t[col].astype(str).str.replace(',', '')
        
        # 转换为数值类型
        df_income_t[col] = pd.to_numeric(df_income_t[col], errors='coerce')

print("\n利润表数据处理完成")
print("利润表列名：", df_income_t.columns.tolist()[:10])  # 显示前10个列名

# 创建季度到利润表时间的映射（这里要先定义！）
quarter_to_income_time = {
    '2021Q1': '20210331',
    '2021Q2': '20210630',
    '2021Q3': '20210930',
    '2021Q4': '20211231',
    '2022Q1': '20220331',
    '2022Q2': '20220630',
    '2022Q3': '20220930',
    '2022Q4': '20221231',
    '2023Q1': '20230331',
    '2023Q2': '20230630',
    '2023Q3': '20230930',
    '2023Q4': '20231231',
    '2024Q1': '20240331',
    '2024Q2': '20240630',
    '2024Q3': '20240930',
    '2024Q4': '20241231',
    '2025Q1': '20250331',
    '2025Q2': '20250630',
    '2025Q3': '20250930',
}

# 4.1 读取分产品毛利率数据
cost_path = r"E:\vscode_python\kuaijianli\分赛道.xlsx"
df_product = pd.read_excel(cost_path, sheet_name='分产品', header=1)
print("\n分产品数据列名：", df_product.columns.tolist())
print(df_product.head())

# 重命名列以便使用
df_product.columns = ['时间', '教育_毛利率', '教育_成本', '开放_毛利率', '开放_成本']
df_product = df_product.dropna(subset=['时间'])

# 确保毛利率是数值类型
df_product['教育_毛利率'] = pd.to_numeric(df_product['教育_毛利率'], errors='coerce')
df_product['开放_毛利率'] = pd.to_numeric(df_product['开放_毛利率'], errors='coerce')

# 4.2 创建时期到季度的毛利率映射
period_to_quarters = {
    '2021中期': ['2021Q1', '2021Q2'],
    '2021年度': ['2021Q3', '2021Q4'],
    '2022中期': ['2022Q1', '2022Q2'],
    '2022年度': ['2022Q3', '2022Q4'],
    '2023中期': ['2023Q1', '2023Q2'],
    '2023年度': ['2023Q3', '2023Q4'],
    '2024中期': ['2024Q1', '2024Q2'],
    '2024年度': ['2024Q3', '2024Q4'],
    '2025中期': ['2025Q1', '2025Q2'],
}

# 创建季度毛利率映射表
quarter_margins = {}
for idx, row in df_product.iterrows():
    period = row['时间']
    if period in period_to_quarters:
        for quarter in period_to_quarters[period]:
            quarter_margins[quarter] = {
                '教育_毛利率': row['教育_毛利率'],
                '开放_毛利率': row['开放_毛利率']
            }

print("\n季度毛利率映射：")
for q, margins in quarter_margins.items():
    if pd.notna(margins['教育_毛利率']) and pd.notna(margins['开放_毛利率']):
        print(f"{q}: 教育={margins['教育_毛利率']:.2%}, 开放={margins['开放_毛利率']:.2%}")

# 4.3 获取智慧教育和开放平台的历史毛利率（从年报/半年报人工收集）
historical_margins = {
    '智慧教育': [0.5456,0.5166,0.5216,0.4943,0.4864,0.5659,0.5176,0.5494,0.5192],  
    '开放平台': [0.2358,0.2121,0.2915,0.2823,0.2555,0.2135,0.1641,0.1844,0.1655]   
}

# 计算智慧教育和开放平台的平均毛利率
edu_avg_margin = np.mean(historical_margins['智慧教育'])
platform_avg_margin = np.mean(historical_margins['开放平台'])

print(f"\n智慧教育平均毛利率: {edu_avg_margin:.4f}")
print(f"开放平台平均毛利率: {platform_avg_margin:.4f}")

# 4.4 计算历史各赛道成本
# 为收入数据添加成本列
df_revenue['智慧教育_成本'] = 0.0
df_revenue['开放平台_成本'] = 0.0
df_revenue['智慧城市_成本'] = 0.0
df_revenue['其他_成本'] = 0.0
df_revenue['智慧教育_毛利率'] = 0.0
df_revenue['开放平台_毛利率'] = 0.0
df_revenue['智慧城市_毛利率'] = 0.0
df_revenue['其他_毛利率'] = 0.0

# 为每个季度计算成本
for idx, row in df_revenue.iterrows():
    quarter = row['时间']
    
    # 获取对应的利润表总成本
    if quarter in quarter_to_income_time:
        income_time = quarter_to_income_time[quarter]
        income_row = df_income_t[df_income_t['时间'] == income_time]
        
        if not income_row.empty and '营业成本' in income_row.columns:
            total_cost = income_row['营业成本'].values[0]
            if pd.notna(total_cost) and total_cost > 0:
                # 获取各赛道收入
                edu_rev = row['智慧教育_金额']
                platform_rev = row['开放平台_金额']
                city_rev = row['智慧城市_金额']
                other_rev = row['其他_金额']
                
                # 步骤1：使用平均毛利率计算智慧教育和开放平台的成本
                edu_cost = edu_rev * (1 - edu_avg_margin) if edu_rev > 0 else 0
                platform_cost = platform_rev * (1 - platform_avg_margin) if platform_rev > 0 else 0
                
                # 步骤2：计算剩余成本
                remaining_cost = total_cost - edu_cost - platform_cost
                
                # 步骤3：使用成本驱动因子分配剩余成本
                # 智慧城市业务偏向硬件集成，成本率高，权重1.2
                # 其他业务偏向技术授权，成本率低，权重1.0
                city_weight = city_rev * 1.2
                other_weight = other_rev * 1.0
                total_weight = city_weight + other_weight
                
                if total_weight > 0:
                    city_cost = remaining_cost * (city_weight / total_weight)
                    other_cost = remaining_cost * (other_weight / total_weight)
                else:
                    # 如果权重为0，按收入比例分配
                    if city_rev + other_rev > 0:
                        city_cost = remaining_cost * (city_rev / (city_rev + other_rev))
                        other_cost = remaining_cost * (other_rev / (city_rev + other_rev))
                    else:
                        city_cost = 0
                        other_cost = 0
                
                # 确保所有成本为正
                edu_cost = max(0, edu_cost)
                platform_cost = max(0, platform_cost)
                city_cost = max(0, city_cost)
                other_cost = max(0, other_cost)
                
                # 微调以确保总和等于总成本（处理浮点误差）
                calculated_total = edu_cost + platform_cost + city_cost + other_cost
                if calculated_total > 0 and abs(calculated_total - total_cost) > 0.01:
                    adjustment_factor = total_cost / calculated_total
                    edu_cost *= adjustment_factor
                    platform_cost *= adjustment_factor
                    city_cost *= adjustment_factor
                    other_cost *= adjustment_factor
                
                # 赋值成本
                df_revenue.loc[idx, '智慧教育_成本'] = edu_cost
                df_revenue.loc[idx, '开放平台_成本'] = platform_cost
                df_revenue.loc[idx, '智慧城市_成本'] = city_cost
                df_revenue.loc[idx, '其他_成本'] = other_cost
                
                # 计算各赛道毛利率
                df_revenue.loc[idx, '智慧教育_毛利率'] = (1 - edu_cost / edu_rev) if edu_rev > 0 else 0
                df_revenue.loc[idx, '开放平台_毛利率'] = (1 - platform_cost / platform_rev) if platform_rev > 0 else 0
                df_revenue.loc[idx, '智慧城市_毛利率'] = (1 - city_cost / city_rev) if city_rev > 0 else 0
                df_revenue.loc[idx, '其他_毛利率'] = (1 - other_cost / other_rev) if other_rev > 0 else 0

# 计算总成本
df_revenue['总成本'] = (df_revenue['智慧教育_成本'] + df_revenue['开放平台_成本'] + 
                        df_revenue['智慧城市_成本'] + 
                        df_revenue['其他_成本'])

# 计算总毛利率
df_revenue['总毛利率'] = df_revenue.apply(
    lambda x: 1 - x['总成本'] / x['总收入'] if x['总收入'] > 0 else 0, axis=1)

print("\n历史各赛道成本和毛利率：")
print(df_revenue[['时间', '智慧教育_成本', '开放平台_成本', '智慧城市_成本', '其他_成本','智慧教育_毛利率', '开放平台_毛利率', '智慧城市_毛利率', '其他_毛利率', '总毛利率']])

# 4.5 计算各赛道基线毛利率（用于预测）
# 使用2021-2025年历史数据计算平均毛利率
baseline_margins = {}
for track in ['智慧教育', '开放平台', '智慧城市', '其他']:
    margin_col = f'{track}_毛利率'
    # 过滤掉0值和异常值
    valid_margins = df_revenue[df_revenue[margin_col] > 0][margin_col]
    if len(valid_margins) > 0:
        baseline_margins[track] = valid_margins.mean()
    else:
        # 如果没有有效数据，使用默认值
        if track == '智慧教育':
            baseline_margins[track] = edu_avg_margin
        elif track == '开放平台':
            baseline_margins[track] = platform_avg_margin
        elif track == '智慧城市':
            baseline_margins[track] = 0.35
        else:  # 其他
            baseline_margins[track] = 0.40

print(f"\n各赛道基线毛利率（用于预测）：")
for track, margin in baseline_margins.items():
    print(f"  {track}: {margin:.4f}")

# 4.6 应用均值回归逻辑到预测数据
# 定义均值回归参数 lambda（向长期平均收敛的速度）
lambda_convergence = 0.5

# 为预测数据添加成本和毛利率列
for col in ['智慧教育_成本', '开放平台_成本', '智慧城市_成本', '其他_成本',
            '智慧教育_毛利率', '开放平台_毛利率', '智慧城市_毛利率', '其他_毛利率']:
    if col not in df_revenue_pred.columns:
        df_revenue_pred[col] = 0.0

# 处理每个时间点
for idx, row in df_revenue_pred.iterrows():
    time_val = row['时间']
    
    # 判断是历史还是预测
    if any(str(y) in str(time_val) for y in [2021, 2022, 2023, 2024]) or \
       (str(2025) in str(time_val) and ('Q1' in str(time_val) or 'Q2' in str(time_val))):
        # 历史数据（2021-2025Q2）：直接使用历史值
        hist_row = df_revenue[df_revenue['时间'] == time_val]
        if not hist_row.empty:
            for track in ['智慧教育', '开放平台', '智慧城市', '其他']:
                df_revenue_pred.loc[idx, f'{track}_成本'] = hist_row[f'{track}_成本'].values[0]
                df_revenue_pred.loc[idx, f'{track}_毛利率'] = hist_row[f'{track}_毛利率'].values[0]
    else:
        # 预测数据（2025Q3及之后）：使用均值回归
        # 获取上一期的毛利率
        if idx > 0:
            prev_margins = {
                '智慧教育': df_revenue_pred.loc[idx-1, '智慧教育_毛利率'],
                '开放平台': df_revenue_pred.loc[idx-1, '开放平台_毛利率'],
                '智慧城市': df_revenue_pred.loc[idx-1, '智慧城市_毛利率'],
                '其他': df_revenue_pred.loc[idx-1, '其他_毛利率']
            }
        else:
            # 如果是第一期预测，使用基线毛利率
            prev_margins = baseline_margins.copy()
        
        # 对每个赛道应用均值回归
        for track in ['智慧教育', '开放平台', '智慧城市', '其他']:
            # 均值回归公式：GM_j,t = λ × GM_j,baseline + (1-λ) × GM_j,t-1
            predicted_margin = (lambda_convergence * baseline_margins[track] + (1 - lambda_convergence) * prev_margins[track])
            # 计算成本
            revenue = row[f'{track}_金额']
            cost = revenue * (1 - predicted_margin) if revenue > 0 else 0
            
            # 赋值
            df_revenue_pred.loc[idx, f'{track}_毛利率'] = predicted_margin
            df_revenue_pred.loc[idx, f'{track}_成本'] = cost

# 计算总成本和总毛利率
df_revenue_pred['总成本'] = (df_revenue_pred['智慧教育_成本'] + 
                            df_revenue_pred['开放平台_成本'] + 
                            df_revenue_pred['智慧城市_成本'] + 
                            df_revenue_pred['其他_成本'])

df_revenue_pred['总毛利率'] = df_revenue_pred.apply(
    lambda x: 1 - x['总成本'] / x['总收入'] if x['总收入'] > 0 else 0, axis=1)

# 计算毛利
df_revenue_pred['毛利'] = df_revenue_pred['总收入'] - df_revenue_pred['总成本']

print("\n完整预测表（含成本和毛利率）：")
print(df_revenue_pred[['时间', '总收入', '总成本', '毛利', '总毛利率',
                       '智慧教育_毛利率', '开放平台_毛利率', '智慧城市_毛利率', '其他_毛利率']])

# ==================== 第五部分：税金及附加预测 ====================
print("\n" + "=" * 60)
print("第五部分：税金及附加预测")
print("=" * 60)

# 查找营业收入和营业税金及附加列
revenue_col = None
tax_col = None
for col in df_income_t.columns:
    if '营业收入' == str(col).strip():# 精确匹配"营业收入"
        revenue_col = col
    if '税金及附加' in str(col):
        tax_col = col

# 如果没找到精确匹配，尝试模糊匹配
if revenue_col is None:
    for col in df_income_t.columns:
        if '营业收入' in str(col) and '总' not in str(col):
            revenue_col = col
            break

print(f"营业收入列: {revenue_col}")
print(f"税金及附加列: {tax_col}")

# 计算税金及附加率
if revenue_col and tax_col:
    # 确保数据是数值类型
    df_income_t[tax_col] = pd.to_numeric(df_income_t[tax_col], errors='coerce')
    df_income_t[revenue_col] = pd.to_numeric(df_income_t[revenue_col], errors='coerce')
    print(df_income_t[tax_col])
    print(df_income_t[revenue_col])

    df_income_t['税金及附加率'] = df_income_t[tax_col] / df_income_t[revenue_col]
    # 取最近8个季度的中位数
    recent_tax_rates = df_income_t['税金及附加率'].dropna().head(8)
    tax_rate_pred = recent_tax_rates.median()
    print(f"\n最近8个季度税金及附加率中位数: {tax_rate_pred:.6f}")
else:
    # 如果找不到列，使用默认值
    tax_rate_pred = 0.006  # 约0.6%
    print(f"\n使用默认税金及附加率: {tax_rate_pred:.6f}")

# 预测税金及附加
df_revenue_pred['税金及附加'] = df_revenue_pred['总收入'] * tax_rate_pred

print("\n税金及附加预测：")
print(df_revenue_pred[['时间', '总收入', '税金及附加']].head(16))

# ==================== 第六部分：期间费用预测 ====================
print("\n" + "=" * 60)
print("第六部分：期间费用预测")
print("=" * 60)

# 6.1 销售费用和管理费用
# 查找销售费用和管理费用列
sales_expense_col = None
admin_expense_col = None
for col in df_income_t.columns:
    if '销售费用' in str(col):
        sales_expense_col = col
    if '管理费用' in str(col):
        admin_expense_col = col

print(f"销售费用列: {sales_expense_col}")
print(f"管理费用列: {admin_expense_col}")

if sales_expense_col and admin_expense_col and revenue_col:
    # 确保数据是数值类型
    df_income_t[sales_expense_col] = pd.to_numeric(df_income_t[sales_expense_col], errors='coerce')
    df_income_t[admin_expense_col] = pd.to_numeric(df_income_t[admin_expense_col], errors='coerce')
    
    df_income_t['销售费用率'] = df_income_t[sales_expense_col] / df_income_t[revenue_col]
    df_income_t['管理费用率'] = df_income_t[admin_expense_col] / df_income_t[revenue_col]
    
    # 取最近12个季度的均值
    sales_rate_pred = df_income_t['销售费用率'].dropna().head(12).mean()
    admin_rate_pred = df_income_t['管理费用率'].dropna().head(12).mean()

    print(f"\n销售费用率（最近12季度均值）: {sales_rate_pred:.4f}")
    print(f"管理费用率（最近12季度均值）: {admin_rate_pred:.4f}")
    
else:
    sales_rate_pred = 0.18  # 约18%
    admin_rate_pred = 0.06  # 约6%
    print(f"\n使用默认销售费用率: {sales_rate_pred:.4f}")
    print(f"使用默认管理费用率: {admin_rate_pred:.4f}")

# 预测销售费用和管理费用
df_revenue_pred['销售费用'] = df_revenue_pred['总收入'] * sales_rate_pred
df_revenue_pred['管理费用'] = df_revenue_pred['总收入'] * admin_rate_pred

# 6.2 研发费用
print("\n--- 研发费用预测 ---")

# 从研发表读取数据（年报数据）
# 根据图片，研发表结构：年份行，研发投入金额、占比、资本化金额、资本化占比
rd_years = [2024, 2023, 2022, 2021]
rd_total = [4580118447.89, 3836822735.77, 3355146722.67, 2935836674.77]  # 研发投入总额（元）
rd_ratio = [0.1962, 0.1953, 0.1783, 0.1603]  # 研发投入占营业收入比例
rd_cap = [1996233407.86, 1602462883.60, 1412519566.40, 1129996985.31]  # 资本化金额（元）
rd_cap_ratio = [0.4358, 0.4177, 0.4210, 0.3849]  # 资本化率

df_rd_clean = pd.DataFrame({
    '年份': rd_years,
    '研发投入总额': rd_total,
    '研发投入占比': rd_ratio,
    '资本化金额': rd_cap,
    '资本化率': rd_cap_ratio
})
df_rd_clean = df_rd_clean.sort_values('年份').reset_index(drop=True)
print("\n处理后的研发数据：")
print(df_rd_clean)

# 计算平均投入强度和资本化率
avg_rd_intensity = df_rd_clean['研发投入占比'].mean()
avg_cap_rate = df_rd_clean['资本化率'].mean()

print(f"\n平均研发投入强度: {avg_rd_intensity:.4f}")
print(f"平均资本化率: {avg_cap_rate:.4f}")

# 计算预测年度的总收入（用于计算年度研发费用）
annual_revenue_for_rd = {}
for year in [2025, 2026, 2027, 2028]:
    year_data = df_revenue_pred[df_revenue_pred['时间'].str.contains(str(year), na=False)]
    annual_revenue_for_rd[year] = year_data['总收入'].sum()

print(f"\n预测年度总收入（用于研发费用计算）：")
for year, rev in annual_revenue_for_rd.items():
    print(f"  {year}: {rev:,.2f}")

# 预测研发费用（费用化部分）
# 总研发投入 = 收入 × 平均投入强度
# 资本化部分 = 总投入 × 资本化率
# 费用化部分 = 总投入 - 资本化部分 = 总投入 × (1 - 资本化率)
rd_expense_rate = avg_rd_intensity * (1 - avg_cap_rate)  # 费用化研发占收入比例
print(f"研发费用率（费用化部分占收入比例）: {rd_expense_rate:.4f}")

# 预测研发费用
df_revenue_pred['研发费用'] = df_revenue_pred['总收入'] * rd_expense_rate

# 6.3 财务费用
print("\n--- 财务费用预测 ---")

# 查找财务费用列
fin_expense_col = None
for col in df_income_t.columns:
    if '财务费用' in str(col):
        fin_expense_col = col
        break

if fin_expense_col and revenue_col:
    df_income_t[fin_expense_col] = pd.to_numeric(df_income_t[fin_expense_col], errors='coerce')
    
    # 计算财务费用率（使用绝对值处理负值情况）
    df_income_t['财务费用率'] = df_income_t[fin_expense_col] / df_income_t[revenue_col]
    
    # 取最近8个季度的中位数
    recent_fin_rates = df_income_t['财务费用率'].dropna().head(8)
    fin_rate_long = recent_fin_rates.median()
    fin_rate_latest = recent_fin_rates.iloc[-1] if len(recent_fin_rates) > 0 else fin_rate_long
    
    # 均值回归：alpha=0.6
    alpha_fin = 0.6
    fin_rate_pred = alpha_fin * fin_rate_latest + (1 - alpha_fin) * fin_rate_long
    
    print(f"财务费用率（长期中位数）: {fin_rate_long:.6f}")
    print(f"财务费用率（最近一期）: {fin_rate_latest:.6f}")
    print(f"财务费用率（预测用）: {fin_rate_pred:.6f}")
else:
    fin_rate_pred = 0.005  # 约0.5%
    print(f"使用默认财务费用率: {fin_rate_pred:.6f}")

# 预测财务费用
df_revenue_pred['财务费用'] = df_revenue_pred['总收入'] * fin_rate_pred

print("\n期间费用预测：")
print(df_revenue_pred[['时间', '销售费用', '管理费用', '研发费用', '财务费用']].head(16))

# ==================== 第七部分：其他损益项目预测 ====================

print("\n" + "=" * 60)
print("第七部分：其他损益项目预测")
print("=" * 60)

# 查找相关列
fair_value_col = None
invest_income_col = None
non_op_income_col = None
non_op_expense_col = None

for col in df_income_t.columns:
    if '公允价值变动' in str(col):
        fair_value_col = col
    if '投资收益' in str(col) and '联营' not in str(col) and '合营' not in str(col):
        invest_income_col = col
    if '营业外收入' in str(col):
        non_op_income_col = col
    if '营业外支出' in str(col):
        non_op_expense_col = col

print(f"公允价值变动列: {fair_value_col}")
print(f"投资收益列: {invest_income_col}")
print(f"营业外收入列: {non_op_income_col}")
print(f"营业外支出列: {non_op_expense_col}")

# 使用最近12个季度的中位数
def get_median_value(df, col, n_periods=12):
    if col and col in df.columns:
        values = pd.to_numeric(df[col], errors='coerce').dropna().head(n_periods)
        return values.median() if len(values) > 0 else 0
    return 0

fair_value_pred = get_median_value(df_income_t, fair_value_col)
invest_income_pred = get_median_value(df_income_t, invest_income_col)
non_op_income_pred = get_median_value(df_income_t, non_op_income_col)
non_op_expense_pred = get_median_value(df_income_t, non_op_expense_col)

print(f"\n公允价值变动（中位数，万元）: {fair_value_pred:,.2f}")
print(f"投资收益（中位数，万元）: {invest_income_pred:,.2f}")
print(f"营业外收入（中位数，万元）: {non_op_income_pred:,.2f}")
print(f"营业外支出（中位数，万元）: {non_op_expense_pred:,.2f}")

# 添加到预测表（注意：利润表单位为万元，预测表单位为元，需要转换）
df_revenue_pred['公允价值变动'] = fair_value_pred * 10000  # 转换为元
df_revenue_pred['投资收益'] = invest_income_pred * 10000
df_revenue_pred['营业外收入'] = non_op_income_pred * 10000
df_revenue_pred['营业外支出'] = non_op_expense_pred * 10000

#==================== 第八部分：所得税费用预测 ====================
print("\n" + "=" * 60)
print("第八部分：所得税费用预测")
print("=" * 60)

# 查找所得税费用和利润总额列
income_tax_col = None
profit_before_tax_col = None

for col in df_income_t.columns:
    if '所得税' in str(col):
        income_tax_col = col
    if '利润总额' in str(col):
        profit_before_tax_col = col

print(f"所得税费用列: {income_tax_col}")
print(f"利润总额列: {profit_before_tax_col}")

if income_tax_col and profit_before_tax_col:
    # 计算有效税率（剔除亏损季度）
    df_income_t['利润总额_num'] = pd.to_numeric(df_income_t[profit_before_tax_col], errors='coerce')
    df_income_t['所得税_num'] = pd.to_numeric(df_income_t[income_tax_col], errors='coerce')
    
    # 只取利润为正的季度
    positive_profit = df_income_t[df_income_t['利润总额_num'] > 0].copy()
    if len(positive_profit) > 0:
        positive_profit['有效税率'] = positive_profit['所得税_num'] / positive_profit['利润总额_num']
        
        # 取最近8-12个季度的中位数，并设置上下限
        recent_tax_rates = positive_profit['有效税率'].dropna().head(12)
        effective_tax_rate = recent_tax_rates.median()
        effective_tax_rate = max(0.10, min(0.25, effective_tax_rate))  # 限制在10%-25%
        
        print(f"有效税率（中位数，限制在10%-25%）: {effective_tax_rate:.4f}")
    else:
        effective_tax_rate = 0.15
        print(f"没有盈利季度，使用默认有效税率: {effective_tax_rate:.4f}")
else:
    effective_tax_rate = 0.15
    print(f"使用默认有效税率: {effective_tax_rate:.4f}")

# ==================== 第九部分：构建完整利润表 ====================
print("\n" + "=" * 60)
print("第九部分：构建完整利润表")
print("=" * 60)

# 计算营业利润
df_revenue_pred['营业利润'] = (df_revenue_pred['毛利'] - df_revenue_pred['税金及附加']
                            - df_revenue_pred['销售费用']
                            - df_revenue_pred['管理费用']
                            - df_revenue_pred['研发费用']
                            - df_revenue_pred['财务费用']
                            + df_revenue_pred['公允价值变动']
                            + df_revenue_pred['投资收益'])

# 计算利润总额
df_revenue_pred['利润总额'] = (df_revenue_pred['营业利润'] 
                            + df_revenue_pred['营业外收入']
                            - df_revenue_pred['营业外支出'])

# 计算所得税费用
df_revenue_pred['所得税费用'] = df_revenue_pred['利润总额'].apply(
    lambda x: x * effective_tax_rate if x > 0 else 0
)

# 计算净利润
df_revenue_pred['净利润'] = df_revenue_pred['利润总额'] - df_revenue_pred['所得税费用']

print("\n完整利润表预测（季度）：")
print(df_revenue_pred[['时间', '总收入', '总成本', '毛利', '税金及附加', '销售费用', '管理费用', '研发费用', '财务费用', '营业利润', '利润总额', '净利润']].head(16))

# ==================== 第十部分：汇总年度利润表 ====================

print("\n" + "=" * 60)
print("第十部分：汇总年度利润表")
print("=" * 60)

# 按年度汇总
def aggregate_annual(df, year):
    """汇总某年的数据"""
    year_data = df[df['时间'].str.contains(str(year), na=False)]
    return year_data.sum(numeric_only=True)

annual_income_statement = []
for year in [2021, 2022, 2023, 2024, 2025, 2026, 2027, 2028]:
    annual_data = aggregate_annual(df_revenue_pred, year)
    annual_data['年份'] = year
    annual_income_statement.append(annual_data)

df_annual_income = pd.DataFrame(annual_income_statement)

# 确保列顺序正确
columns_order = ['年份', '总收入', '总成本', '毛利', '税金及附加', '销售费用', '管理费用', '研发费用', '财务费用', '公允价值变动', '投资收益', '营业利润',
                 '营业外收入', '营业外支出', '利润总额', '所得税费用', '净利润']

# 只选择存在的列
existing_cols = [col for col in columns_order if col in df_annual_income.columns]
df_annual_income = df_annual_income[existing_cols]

print("\n年度利润表：")
print(df_annual_income)

# ==================== 第十一部分：保存到Excel ====================
print("\n" + "=" * 60)
print("第十一部分：保存数据到Excel")
print("=" * 60)

output_path = r"E:\vscode_python\kuaijianli\科大讯飞财务预测结果.xlsx"

with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
    # 1. 季度收入预测表
    df_revenue_pred[['时间', '智慧教育_金额', '开放平台_金额', '智慧城市_金额', '其他_金额', '总收入']].to_excel(
        writer, sheet_name='季度收入预测', index=False)
    
    # 2. 季度成本预测表
    df_revenue_pred[['时间', '智慧教育_成本', '开放平台_成本', '智慧城市_成本', '其他_成本', '总成本']].to_excel(
        writer, sheet_name='季度成本预测', index=False)
    
    # 3. 季度利润表
    df_revenue_pred.to_excel(writer, sheet_name='季度利润表', index=False)
    
    # 4. 年度利润表
    df_annual_income.to_excel(writer, sheet_name='年度利润表', index=False)
    
    # 5. 补齐后的分产品成本表
    df_cost.to_excel(writer, sheet_name='分产品成本毛利率', index=False)
    
    # 6. 预测参数汇总
    params_df = pd.DataFrame({
        '参数': ['智慧教育基线毛利率', '开放平台基线毛利率', '智慧城市基线毛利率', '其他业务基线毛利率',
                '税金及附加率', '销售费用率', '管理费用率', '研发投入强度', '资本化率',
                '财务费用率', '有效税率'],
        '数值': [baseline_margins['智慧教育'], baseline_margins['开放平台'], baseline_margins['智慧城市'], baseline_margins['其他'],
                tax_rate_pred, sales_rate_pred, admin_rate_pred, avg_rd_intensity, avg_cap_rate,
                fin_rate_pred, effective_tax_rate]
    })
    params_df.to_excel(writer, sheet_name='预测参数', index=False)

print(f"\n数据已保存到: {output_path}")

# ==================== 第十二部分：更新分产品表到原Excel ====================
print("\n" + "=" * 60)
print("第十三部分：更新分产品成本毛利率表")
print("=" * 60)

# 将补齐后的分产品表写回原Excel
try:
    with pd.ExcelWriter(revenue_path, engine='openpyxl', mode='a', if_sheet_exists='replace') as writer:
        df_cost.to_excel(writer, sheet_name='分产品', index=False)
    print(f"已更新分产品表到: {revenue_path}")
except Exception as e:
    print(f"更新分产品表时出错: {e}")
    # 如果无法更新原文件，保存到新文件
    df_cost.to_excel(r'E:\vscode_python\kuaijianli\分产品成本毛利率_补齐.xlsx', index=False)
    print("已保存到新文件：分产品成本毛利率_补齐.xlsx")

# ==================== 第十三部分：输出最终利润表 ====================
print("\n" + "=" * 60)
print("第十四部分：最终利润表输出")
print("=" * 60)

# 创建标准格式的利润表（2026-2028年预测）
final_income_statement = df_annual_income[df_annual_income['年份'].isin([2026, 2027, 2028])].copy()
final_income_statement = final_income_statement.set_index('年份').T

# 重命名索引为标准利润表科目名称
index_mapping = {
    '总收入': '一、营业收入',
    '总成本': '减：营业成本',
    '毛利': '毛利润',
    '税金及附加': '税金及附加',
    '销售费用': '销售费用',
    '管理费用': '管理费用',
    '研发费用': '研发费用',
    '财务费用': '财务费用',
    '公允价值变动': '加：公允价值变动收益',
    '投资收益': '投资收益',
    '营业利润': '二、营业利润',
    '营业外收入': '加：营业外收入',
    '营业外支出': '减：营业外支出',
    '利润总额': '三、利润总额',
    '所得税费用': '减：所得税费用',
    '净利润': '四、净利润'
}

final_income_statement.index = final_income_statement.index.map(lambda x: index_mapping.get(x, x))

# 转换单位为万元
final_income_statement = final_income_statement / 10000

print("\n科大讯飞利润表预测（2026-2028年）")
print("单位：万元")
print("=" * 60)
print(final_income_statement)

# 保存最终利润表
with pd.ExcelWriter(output_path, engine='openpyxl', mode='a', if_sheet_exists='replace') as writer:
    final_income_statement.to_excel(writer, sheet_name='预测利润表(2026-2028)')

print(f"\n最终利润表已保存到: {output_path}")

# ==================== 流程总结 ====================
print("\n" + "=" * 60)
print("流程总结")
print("=" * 60)

summary = """
【科大讯飞财务预测流程总结】

一、收入预测
1. 智慧教育业务：
   - 使用"地级市数量× 单个地级市平均收入"模型
   - 历史数据：2021-2024年年报数据
   - 增长率计算：加权平均法（0.5×最近一年 + 0.3×前一年 + 0.2×再前一年）
   - 地级市数量增长率：{:.2%}
   - 单个地级市平均收入增长率：{:.2%}

2. 开放平台及消费者业务：
   - 使用"开发者团队数 × 单个开发者团队平均收入"模型
   - 历史数据：2021-2024年年报数据
   - 开发者团队数增长率：{:.2%}
   - 单个开发者团队平均收入增长率：{:.2%}

3. 智慧城市业务：
   - 使用"季度同比增速均值回归"模型
   - 均值回归参数α=0.6
   - 截尾均值增速：{:.2%}

4. 其他业务：
   - 使用"汽车累计出货量 × 单位出货量平均收入"模型
   - 汽车出货量增长率：{:.2%}
   - 单位出货量平均收入增长率：{:.2%}

5. 季节性分解：
   - 智慧教育：Q1={:.1%}, Q2={:.1%}, Q3={:.1%}, Q4={:.1%}
   - 开放平台：Q1={:.1%}, Q2={:.1%}, Q3={:.1%}, Q4={:.1%}
   - 智慧城市：Q1={:.1%}, Q2={:.1%}, Q3={:.1%}, Q4={:.1%}
   - 其他：Q1={:.1%}, Q2={:.1%}, Q3={:.1%}, Q4={:.1%}

二、成本与毛利率预测
1. 毛利率计算方法：
   - 智慧教育、开放平台：直接使用年报披露数据
   - 智慧城市、其他业务：按65:35比例分配剩余成本后计算

2. 基线毛利率（用于预测）：
   - 公式：基线毛利率 = 0.5 × (最近一期毛利率 - 平均毛利率) + 平均毛利率
   - 智慧教育：{:.2%}
   - 开放平台：{:.2%}
   - 智慧城市：{:.2%}
   - 其他业务：{:.2%}

三、期间费用预测
1. 税金及附加率：{:.4%}（最近8季度中位数）
2. 销售费用率：{:.2%}（最近12季度均值）
3. 管理费用率：{:.2%}（最近12季度均值）
4. 研发费用：
   - 研发投入强度：{:.2%}（历史均值）
   - 资本化率：{:.2%}（历史均值）
5. 财务费用率：{:.4%}（均值回归法）

四、所得税预测
- 有效税率：{:.2%}（剔除亏损季度后的中位数，限制在10%-25%）

五、输出文件
- Excel工作簿：科大讯飞财务预测结果.xlsx
  - 季度收入预测
  - 季度成本预测
  - 季度利润表
  - 年度利润表
  - 分产品成本毛利率
  - 预测参数
  - 预测利润表(2026-2028)

- 可视化图表：
  - 收入趋势与构成图.png
  - 成本趋势与构成图.png
  - 期间费用趋势图.png
  - 年度财务指标趋势图.png
  - 财务预测综合仪表盘.png
""".format(
    edu_city_growth_pred, edu_arpu_growth_pred,
    platform_dev_growth_pred, platform_arpu_growth_pred,
    city_growth_trimmed,
    other_car_growth_pred, other_arpu_growth_pred,
    seasonal_ratio['智慧教育']['Q1'], seasonal_ratio['智慧教育']['Q2'], seasonal_ratio['智慧教育']['Q3'], seasonal_ratio['智慧教育']['Q4'],
    seasonal_ratio['开放平台']['Q1'], seasonal_ratio['开放平台']['Q2'], seasonal_ratio['开放平台']['Q3'], seasonal_ratio['开放平台']['Q4'],
    seasonal_ratio['智慧城市']['Q1'], seasonal_ratio['智慧城市']['Q2'], seasonal_ratio['智慧城市']['Q3'], seasonal_ratio['智慧城市']['Q4'],
    seasonal_ratio['其他']['Q1'], seasonal_ratio['其他']['Q2'], seasonal_ratio['其他']['Q3'], seasonal_ratio['其他']['Q4'],
    baseline_margins['智慧教育'], baseline_margins['开放平台'], baseline_margins['智慧城市'], baseline_margins['其他'],
    tax_rate_pred, sales_rate_pred, admin_rate_pred,
    avg_rd_intensity, avg_cap_rate, fin_rate_pred,
    effective_tax_rate
)

print(summary)

print("\n" + "=" * 60)
print("程序执行完成！")
print("=" * 60)