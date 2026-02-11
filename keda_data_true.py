import requests
import pandas as pd
import time
import re
from bs4 import BeautifulSoup
import os
import warnings
warnings.filterwarnings('ignore')

# 设置请求头
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Referer': 'https://vip.stock.finance.sina.com.cn/',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
    'Connection': 'keep-alive',
}

stock_id = '002230'
stock_name = '科大讯飞'

# 生成季度列表（从2016Q1到2025Q3）
def generate_quarters():
    quarters = []
    for year in range(2016, 2026):
        for month in ['0331', '0630', '0930', '1231']:
            date_str = f"{year}{month}"
            # 2025年目前只到Q3（0930）
            if year == 2025 and month == '1231':
                continue
            quarters.append(date_str)
    return quarters

quarters = generate_quarters()
print(f"需要爬取的季度: {len(quarters)} 个")
print(f"从 {quarters[0]} 到 {quarters[-1]}")


def fetch_financial_report(stock_id, report_type, quarter):
    """
    获取单个季度的财务报表数据
    
    report_type:
        - 'BalanceSheet' - 资产负债表
        - 'ProfitStatement' - 利润表
        - 'CashFlow' - 现金流量表
        - 'FinanceSummary' - 关键指标/财务摘要
    """
    
    url = f"https://money.finance.sina.com.cn/corp/go.php/vFD_{report_type}/stockid/{stock_id}/ctrl/{quarter}/displaytype/4.phtml"
    
    try:
        response = requests.get(url, headers=headers, timeout=30)
        response.encoding = 'gb2312'
        
        if response.status_code != 200:
            print(f"  请求失败: HTTP {response.status_code}")
            return None
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # 查找主数据表格 - 尝试多种方式
        data = {}
        
        # 方法1: 通过特定ID查找表格
        table_ids = [
            f'{report_type}NewTable0',
            'BalanceSheetNewTable0',
            'ProfitStatementNewTable0', 
            'CashFlowNewTable0',
            'FinanceSummaryNewTable0'
        ]
        
        table = None
        for tid in table_ids:
            table = soup.find('table', {'id': tid})
            if table:
                break
        
        # 方法2: 通过class查找
        if not table:
            tables = soup.find_all('table', class_='tbont')
            if tables:
                table = tables[0]
        
        # 方法3: 查找包含数据的表格
        if not table:
            all_tables = soup.find_all('table')
            for t in all_tables:
                rows = t.find_all('tr')
                if len(rows) > 5:  # 至少有5行数据
                    first_cell = rows[0].find(['td', 'th'])
                    if first_cell:
                        text = first_cell.get_text(strip=True)
                        if text and ('报告' in text or '资产' in text or '收入' in text or '流动' in text):
                            table = t
                            break
        
        if table:
            rows = table.find_all('tr')
            for row in rows:
                cols = row.find_all(['td', 'th'])
                if len(cols) >= 2:
                    item_name = cols[0].get_text(strip=True)
                    # 获取第二列的值（当前季度数据）
                    item_value = cols[1].get_text(strip=True)
                    
                    # 清理科目名称
                    item_name = re.sub(r'\s+', '', item_name)
                    
                    # 排除无效项
                    if item_name and item_name not in ['', '报表日期', '报告日期', '截止日期', '项目', '科目']:
                        data[item_name] = item_value
        
        # 如果上述方法都没有获取到数据，尝试用pandas直接解析
        if not data:
            try:
                dfs = pd.read_html(response.text, encoding='gb2312')
                for df in dfs:
                    if len(df) > 3 and len(df.columns) >= 2:
                        for idx, row in df.iterrows():
                            item_name = str(row.iloc[0]).strip()
                            item_value = str(row.iloc[1]).strip() if pd.notna(row.iloc[1]) else ''
                            
                            item_name = re.sub(r'\s+', '', item_name)
                            
                            if item_name and item_name not in ['nan', '', '报表日期', '报告日期', '项目']:
                                data[item_name] = item_value
            except:
                pass
        
        return data
        
    except Exception as e:
        print(f"  获取数据时出错: {e}")
        return None


def fetch_all_quarters_data(stock_id, report_type, quarters_list, report_name):
    """获取所有季度的数据"""
    print(f"\n{'='*50}")
    print(f"开始爬取【{report_name}】")
    print(f"{'='*50}")
    
    all_data = {}  # {科目名称: {季度: 值}}
    
    for i, quarter in enumerate(quarters_list):
        print(f"[{i+1}/{len(quarters_list)}] 正在获取 {quarter}...", end=' ')
        
        data = fetch_financial_report(stock_id, report_type, quarter)
        
        if data:
            print(f"获取到 {len(data)} 个科目")
            for item_name, item_value in data.items():
                if item_name not in all_data:
                    all_data[item_name] = {}
                all_data[item_name][quarter] = item_value
        else:
            print("未获取到数据")
        
        time.sleep(0.3)  # 降低请求频率
    
    return all_data


def data_to_dataframe(data_dict, quarters_list):
    """将数据字典转换为DataFrame格式"""
    if not data_dict:
        return pd.DataFrame()
    
    # 构建DataFrame
    rows = []
    for item_name, quarter_values in data_dict.items():
        row = {'科目名称': item_name}
        for q in quarters_list:
            row[q] = quarter_values.get(q, '')
        rows.append(row)
    
    df = pd.DataFrame(rows)
    
    # 重新排列列顺序：科目名称在前，然后按时间倒序排列季度
    cols = ['科目名称'] + sorted([c for c in df.columns if c != '科目名称'], reverse=True)
    df = df[cols]
    
    return df


def save_excel(df, filepath, sheet_name='Sheet1'):
    """保存DataFrame到Excel"""
    if df.empty:
        print(f"警告: 数据为空，跳过保存 {filepath}")
        return False
    
    try:
        df.to_excel(filepath, index=False, sheet_name=sheet_name, engine='openpyxl')
        print(f"✓ 已保存: {filepath}")
        print(f"  - 科目数量: {len(df)}")
        print(f"  - 季度数量: {len(df.columns) - 1}")
        return True
    except Exception as e:
        print(f"✗ 保存失败: {e}")
        return False


# ==================== 主程序开始 ====================

if __name__ == "__main__":
    print("\n" + "=" * 60)
    print(f"  {stock_name}({stock_id}) 财务数据爬虫")
    print(f"  时间范围: 2020Q1 - 2025Q3")
    print("=" * 60)
    
    # 创建输出目录
    output_dir = f"{stock_name}财务数据"
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        print(f"创建输出目录: {output_dir}")
    
    # 报表类型配置
    reports = [
        ('FinanceSummary', '关键指标'),
        ('ProfitStatement', '利润表'),
        ('BalanceSheet', '资产负债表'),
        ('CashFlow', '现金流量表'),
    ]
    
    results = {}
    
    for report_type, report_name in reports:
        # 获取数据
        data = fetch_all_quarters_data(stock_id, report_type, quarters, report_name)
        
        # 转换为DataFrame
        df = data_to_dataframe(data, quarters)
        results[report_name] = df
        
        # 保存到Excel
        filepath = os.path.join(output_dir, f"{report_name}.xlsx")
        save_excel(df, filepath)
        
        print(f"完成【{report_name}】爬取\n")
        time.sleep(1)
    
    # 打印汇总信息
    print("\n" + "=" * 60)
    print("  爬取完成！汇总信息：")
    print("=" * 60)
    for report_name, df in results.items():
        if not df.empty:
            print(f"  {report_name}: {len(df)} 个科目 × {len(df.columns)-1} 个季度")
        else:
            print(f"  {report_name}: 无数据")
    
    print(f"\n所有文件已保存到: {os.path.abspath(output_dir)}")
    print("=" * 60)