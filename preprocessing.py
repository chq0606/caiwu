"""
科大讯飞财务数据 - 缺失值与异常值处理
"""

import pandas as pd
import numpy as np
from scipy import stats
from scipy.stats.mstats import winsorize
import warnings
warnings.filterwarnings('ignore')

# ==================== 配置 ====================
PROFIT_PATH = r"E:\vscode_python\科大讯飞财务数据\利润表.xlsx"
SEGMENT_PATH = r"E:\vscode_python\kuaijianli\分赛道(1).xlsx"
BALANCE_PATH = r"E:\vscode_python\科大讯飞财务数据\资产负债表.xlsx"
WORKING_CAPITAL_PATH = r"E:\vscode_python\kuaijianli\营运资本指标.xlsx"
CASHFLOW_PATH = r"D:\科大讯飞财务数据\现金流量表.xlsx"
EVENT_PATH = r"E:\vscode_python\kuaijianli\科大讯飞事件哑变量.xlsx"
OUTPUT_PATH = r"E:\vscode_python\kuaijianli\数据处理报告.xlsx"

# 核心分析范围
CORE_START = "2021Q1"
CORE_END = "2025Q3"


# ==================== 工具函数 ====================
def col_to_quarter(col):
    """列名转季度：20250930 -> 2025Q3"""
    s = str(col).strip()
    if len(s) == 8 and s.isdigit():
        year, month = s[:4], int(s[4:6])
        return f"{year}Q{(month-1)//3+1}"
    return s

def clean_value(val):
    """清洗单个值为数值"""
    if pd.isna(val):
        return np.nan
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip()
    if s in ['', '-', '--', '—', 'nan', 'None', 'N/A']:
        return np.nan
    # 去除逗号和空格
    s = s.replace(',', '').replace(' ', '').replace('，', '')
    try:
        return float(s)
    except:
        return np.nan

def read_横表_to_季度序列(df, row_name):
    """从横向表格（行是科目，列是日期）提取某行数据，转为季度序列"""
    # 找到目标行
    mask = df.iloc[:, 0].astype(str).str.contains(row_name, na=False)
    if mask.sum() == 0:
        print(f"  警告：未找到 '{row_name}'")
        return pd.Series(dtype=float)
    
    row = df[mask].iloc[0, 1:]  # 第一列是科目名，跳过
    
    # 转换列名为季度
    result = {}
    for col, val in row.items():
        q = col_to_quarter(col)
        if 'Q' in str(q):
            result[q] = clean_value(val)
    
    return pd.Series(result)

def filter_core_period(series):
    """筛选核心分析期间 2021Q1-2025Q3"""
    quarters = []
    for y in range(2021, 2026):
        for q in range(1, 5):
            qtr = f"{y}Q{q}"
            quarters.append(qtr)
            if qtr == CORE_END:
                break
        if y == 2025:
            break
    
    return series.reindex([q for q in quarters if q in series.index])


# ==================== 异常值检测 ====================
def detect_outliers(series, name=""):
    """
    双重检测：Z-score + IQR
    返回异常值索引列表
    """
    s = series.dropna()
    if len(s) < 4:
        return []
    
    outliers = []
    
    # 方法1: Z-score (|z| > 3)
    z_scores = np.abs(stats.zscore(s))
    z_outliers = set(s.index[z_scores > 3])
    
    # 方法2: IQR (1.5倍四分位距)
    Q1, Q3 = s.quantile(0.25), s.quantile(0.75)
    IQR = Q3 - Q1
    lower, upper = Q1 - 1.5 * IQR, Q3 + 1.5 * IQR
    iqr_outliers = set(s.index[(s < lower) | (s > upper)])
    
    # 两种方法都认为异常的才标记（保守策略）
    # 但对于财务数据，单一方法检出也记录，供人工判断
    for idx in z_outliers | iqr_outliers:
        is_both = idx in z_outliers and idx in iqr_outliers
        outliers.append({
            'quarter': idx,
            'value': s[idx],
            'z_score': z_scores[s.index.get_loc(idx)] if idx in s.index else np.nan,
            'lower_bound': lower,
            'upper_bound': upper,
            'method': 'Z+IQR' if is_both else ('Z-score' if idx in z_outliers else 'IQR'),
            'confidence': '高' if is_both else '中'
        })
    
    return outliers

def suggest_replacement(series, idx, event_df=None):
    """
    建议替换值
    优先级：1.前后均值 2.中位数 3.Winsorize边界值
    """
    s = series.dropna()
    val = series[idx]
    
    # 检查是否有重大事件
    has_major_event = False
    if event_df is not None and idx in event_df.index:
        has_major_event = event_df.loc[idx, 'major_event'] == 1
    
    # 前后期均值
    quarters = list(series.index)
    pos = quarters.index(idx) if idx in quarters else -1
    neighbors = []
    if pos > 0 and not pd.isna(series.iloc[pos-1]):
        neighbors.append(series.iloc[pos-1])
    if pos < len(quarters)-1 and not pd.isna(series.iloc[pos+1]):
        neighbors.append(series.iloc[pos+1])
    
    neighbor_mean = np.mean(neighbors) if neighbors else np.nan
    median_val = s.median()
    
    # Winsorize边界
    Q1, Q3 = s.quantile(0.25), s.quantile(0.75)
    IQR = Q3 - Q1
    lower, upper = Q1 - 1.5 * IQR, Q3 + 1.5 * IQR
    winsor_val = np.clip(val, lower, upper)
    
    # 选择建议值
    if has_major_event:
        suggestion = "保留原值（重大事件季度）"
        suggested_val = val
        reason = f"该季度有重大事件，异常可能是真实业务波动"
    elif not pd.isna(neighbor_mean):
        suggested_val = round(neighbor_mean, 2)
        suggestion = f"前后期均值: {suggested_val}"
        reason = "使用相邻季度均值平滑"
    else:
        suggested_val = round(median_val, 2)
        suggestion = f"中位数: {suggested_val}"
        reason = "无相邻有效值，使用序列中位数"
    
    return suggested_val, suggestion, reason


# ==================== 主处理流程 ====================
def main():
    print("=" * 60)
    print("科大讯飞财务数据 - 缺失值与异常值处理")
    print("=" * 60)
    
    all_data = {}  # 存储所有序列
    missing_report = []  # 缺失值报告
    outlier_report = []  # 异常值报告
    
    # ---------- 1. 读取事件哑变量 ----------
    print("\n[1] 读取事件哑变量...")
    try:
        event_df = pd.read_excel(EVENT_PATH, sheet_name='季度哑变量')
        event_df = event_df.set_index('quarter')
        print(f"  已加载 {len(event_df)} 个季度的事件数据")
    except Exception as e:
        print(f"  警告：事件数据加载失败 - {e}")
        event_df = None
    
    # ---------- 2. 读取利润表数据 ----------
    print("\n[2] 读取利润表...")
    try:
        profit_df = pd.read_excel(PROFIT_PATH, sheet_name='Sheet1', header=0)
        
        # 提取各科目
        items_profit = {
            '营业收入': '营业收入',
            '营业成本': '营业成本',
            '销售费用': '销售费用',
            '研发费用': '研发费用',
            '管理费用': '管理费用',
            '归母净利润': '归属于母公司所有者的净利润|归属于母公司股东的净利润|归属于上市公司股东的净利润'
        }
        
        for key, pattern in items_profit.items():
            for p in pattern.split('|'):
                s = read_横表_to_季度序列(profit_df, p)
                if len(s) > 0:
                    all_data[key] = filter_core_period(s)
                    print(f"  {key}: {len(all_data[key])} 个季度")
                    break
    except Exception as e:
        print(f"  错误：{e}")
    
    # ---------- 3. 读取毛利率 (Sheet2) ----------
    print("\n[3] 读取毛利率...")
    try:
        gross_df = pd.read_excel(PROFIT_PATH, sheet_name='Sheet2', header=0)
        s = read_横表_to_季度序列(gross_df, '毛利率')
        if len(s) > 0:
            all_data['毛利率'] = filter_core_period(s)
            print(f"  毛利率: {len(all_data['毛利率'])} 个季度")
    except Exception as e:
        print(f"  警告：{e}")
    
    # ---------- 4. 读取分赛道收入 ----------
    print("\n[4] 读取分赛道收入...")
    try:
        segment_df = pd.read_excel(SEGMENT_PATH, sheet_name='分季度')
        # 假设第一列是时间，后面是各赛道金额和占比
        segment_df.columns = segment_df.columns.astype(str)
        
        # 查找包含"金额"的列
        for col in segment_df.columns:
            if '智慧教育' in str(col) and '金额' in str(col):
                s = pd.Series(segment_df[col].values, index=segment_df.iloc[:, 0])
                s = s.apply(clean_value)
                s.index = s.index.map(str)
                all_data['智慧教育收入'] = s
                print(f"  智慧教育收入: {len(s)} 个季度")
                break
        
        # 尝试按列位置读取（根据你的截图结构）
        if '智慧教育收入' not in all_data and len(segment_df.columns) > 2:
            time_col = segment_df.iloc[:, 0]
            edu_col = segment_df.iloc[:, 1]  # B列是智慧教育金额
            s = pd.Series(edu_col.apply(clean_value).values, index=time_col.astype(str))
            all_data['智慧教育收入'] = s
            print(f"  智慧教育收入: {len(s)} 个季度")
            
    except Exception as e:
        print(f"  警告：{e}")
    
    # ---------- 5. 读取资产负债表 ----------
    print("\n[5] 读取资产负债表...")
    try:
        balance_df = pd.read_excel(BALANCE_PATH, sheet_name=0, header=0)
        
        items_balance = ['应收账款', '存货', '应付账款']
        for item in items_balance:
            s = read_横表_to_季度序列(balance_df, item)
            if len(s) > 0:
                all_data[item] = filter_core_period(s)
                print(f"  {item}: {len(all_data[item])} 个季度")
    except Exception as e:
        print(f"  错误：{e}")
    
    # ---------- 6. 读取营运资本指标 ----------
    print("\n[6] 读取营运资本指标...")
    try:
        wc_df = pd.read_excel(WORKING_CAPITAL_PATH, sheet_name='Sheet2', header=0)
        
        for item in ['DSO', 'DIO', 'DPO']:
            s = read_横表_to_季度序列(wc_df, item)
            if len(s) > 0:
                all_data[item] = filter_core_period(s)
                print(f"  {item}: {len(all_data[item])} 个季度")
    except Exception as e:
        print(f"  警告：{e}")
    
    # ---------- 7. 读取现金流量表 ----------
    print("\n[7] 读取现金流量表...")
    try:
        cf_df = pd.read_excel(CASHFLOW_PATH, sheet_name=0, header=0)
        s = read_横表_to_季度序列(cf_df, '经营活动产生的现金流量净额')
        if len(s) > 0:
            all_data['经营活动现金流净额'] = filter_core_period(s)
            print(f"  经营活动现金流净额: {len(all_data['经营活动现金流净额'])} 个季度")
    except Exception as e:
        print(f"  警告：{e}")
    
    # ==================== 分析处理 ====================
    print("\n" + "=" * 60)
    print("开始缺失值与异常值分析...")
    print("=" * 60)
    
    summary_data = []  # 汇总统计
    
    for name, series in all_data.items():
        print(f"\n>>> 分析: {name}")
        
        # 缺失值检测
        missing_idx = series[series.isna()].index.tolist()
        missing_count = len(missing_idx)
        
        if missing_count > 0:
            print(f"  缺失值: {missing_count} 个 - {missing_idx}")
            for idx in missing_idx:
                suggested_val, suggestion, reason = suggest_replacement(series, idx, event_df)
                missing_report.append({
                    '数据来源': get_source_file(name),
                    '科目': name,
                    '季度': idx,
                    '原值': '缺失',
                    '建议值': suggested_val,
                    '处理方法': suggestion,
                    '原因': reason
                })
        
        # 异常值检测
        outliers = detect_outliers(series, name)
        if outliers:
            print(f"  异常值: {len(outliers)} 个")
            for o in outliers:
                idx = o['quarter']
                suggested_val, suggestion, reason = suggest_replacement(series, idx, event_df)
                
                # 检查是否重大事件季度
                is_event = False
                if event_df is not None and idx in event_df.index:
                    is_event = event_df.loc[idx, 'major_event'] == 1
                
                outlier_report.append({
                    '数据来源': get_source_file(name),
                    '科目': name,
                    '季度': idx,
                    '原值': round(o['value'], 2),
                    'Z分数': round(o['z_score'], 2) if not pd.isna(o['z_score']) else '-',
                    'IQR下界': round(o['lower_bound'], 2),
                    'IQR上界': round(o['upper_bound'], 2),
                    '检测方法': o['method'],
                    '置信度': o['confidence'],
                    '重大事件季度': '是' if is_event else '否',
                    '建议值': suggested_val if not is_event else o['value'],
                    '处理建议': '保留原值' if is_event else suggestion,
                    '原因': reason
                })
                print(f"    {idx}: {o['value']:.2f} ({o['method']}, 置信度:{o['confidence']})")
        
        # 计算环比/同比
        series_clean = series.dropna()
        if len(series_clean) > 1:
            qoq = series_clean.pct_change() * 100  # 环比
            yoy = series_clean.pct_change(4) * 100  # 同比（4个季度）
            
            qoq_mean = qoq.mean()
            qoq_std = qoq.std()
            
            summary_data.append({
                '科目': name,
                '数据量': len(series),
                '缺失数': missing_count,
                '异常数': len(outliers),
                '均值': round(series_clean.mean(), 2),
                '中位数': round(series_clean.median(), 2),
                '标准差': round(series_clean.std(), 2),
                '最小值': round(series_clean.min(), 2),
                '最大值': round(series_clean.max(), 2),
                '平均环比%': round(qoq_mean, 2) if not pd.isna(qoq_mean) else '-',
                '环比波动%': round(qoq_std, 2) if not pd.isna(qoq_std) else '-'
            })
    
    # ==================== 输出报告 ====================
    print("\n" + "=" * 60)
    print(f"生成报告: {OUTPUT_PATH}")
    print("=" * 60)
    
    with pd.ExcelWriter(OUTPUT_PATH, engine='openpyxl') as writer:
        # Sheet1: 汇总统计
        if summary_data:
            pd.DataFrame(summary_data).to_excel(writer, sheet_name='汇总统计', index=False)
        
        # Sheet2: 缺失值报告
        if missing_report:
            pd.DataFrame(missing_report).to_excel(writer, sheet_name='缺失值处理建议', index=False)
            print(f"  缺失值: {len(missing_report)} 条记录")
        else:
            pd.DataFrame({'说明': ['未发现缺失值']}).to_excel(writer, sheet_name='缺失值处理建议', index=False)
            print("  缺失值: 无")
        
        # Sheet3: 异常值报告
        if outlier_report:
            pd.DataFrame(outlier_report).to_excel(writer, sheet_name='异常值处理建议', index=False)
            print(f"  异常值: {len(outlier_report)} 条记录")
        else:
            pd.DataFrame({'说明': ['未发现异常值']}).to_excel(writer, sheet_name='异常值处理建议', index=False)
            print("  异常值: 无")
        
        # Sheet4: 原始数据汇总
        all_df = pd.DataFrame(all_data)
        all_df.index.name = 'quarter'
        all_df.to_excel(writer, sheet_name='原始数据汇总')
        
        # Sheet5: 事件关联分析
        if event_df is not None and outlier_report:
            event_analysis = []
            for o in outlier_report:
                q = o['季度']
                if q in event_df.index:
                    event_analysis.append({
                        '季度': q,
                        '科目': o['科目'],
                        '异常值': o['原值'],
                        '重大事件': event_df.loc[q, 'major_event'],
                        '事件数': event_df.loc[q, 'event_count'],
                        '最高重要性': event_df.loc[q, 'max_importance'],
                        '事件描述': event_df.loc[q, 'major_events_desc'] if 'major_events_desc' in event_df.columns else ''
                    })
            if event_analysis:
                pd.DataFrame(event_analysis).to_excel(writer, sheet_name='异常值与事件关联', index=False)
    
    print("\n✅ 处理完成！")
    print(f"   报告已保存至: {OUTPUT_PATH}")
    
    # 打印关键发现
    print("\n" + "=" * 60)
    print("关键发现摘要:")
    print("=" * 60)
    
    if outlier_report:
        high_conf = [o for o in outlier_report if o['置信度'] == '高']
        event_related = [o for o in outlier_report if o['重大事件季度'] == '是']
        print(f"  - 高置信度异常: {len(high_conf)} 个")
        print(f"  - 重大事件关联异常: {len(event_related)} 个（建议保留原值）")
        print(f"  - 建议修改: {len(outlier_report) - len(event_related)} 个")


def get_source_file(name):
    """根据科目名返回数据来源文件"""
    if name in ['营业收入', '营业成本', '销售费用', '研发费用', '管理费用', '归母净利润', '毛利率']:
        return '利润表.xlsx'
    elif name in ['应收账款', '存货', '应付账款']:
        return '资产负债表.xlsx'
    elif name in ['DSO', 'DIO', 'DPO']:
        return '营运资本指标.xlsx'
    elif name == '经营活动现金流净额':
        return '现金流量表.xlsx'
    elif '收入' in name:
        return '分赛道(1).xlsx'
    return '未知'


if __name__ == "__main__":
    main()