"""
科大讯飞事件哑变量处理脚本
"""

import pandas as pd
from docx import Document
from datetime import datetime
from openai import OpenAI
import json
import re
import time

# ========== 配置 ==========
API_KEY = "sk-1"
client = OpenAI(
    api_key=API_KEY,
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
)

FILE1 = r"E:\vscode_python\kuaijianli\担保.docx"
FILE2 = r"E:\vscode_python\kuaijianli\重大事件.docx"
OUTPUT = r"E:\vscode_python\kuaijianli\科大讯飞事件哑变量.xlsx"

# 事件类型定义
EVENT_TYPES = [
    'financing',        # 融资（非公开发行、回购等）
    'guarantee',        # 担保
    'equity_incentive', # 股权激励
    'spinoff',          # 分拆上市
    'executive',        # 高管变动/承诺
    'product_tech',     # 产品/技术发布
    'regulatory',       # 监管/政策
    'dividend',         # 分红派息
    'related_party',    # 关联交易
    'other'             # 其他
]


# ========== 读取文档 ==========
def read_docx(file_path):
    """读取Word文档全部文本"""
    doc = Document(file_path)
    return "\n".join([p.text for p in doc.paragraphs if p.text.strip()])


# ========== 提取事件 ==========
def extract_events(text):
    """从文本中提取日期+事件描述"""
    events = []
    
    # 匹配格式：2021年1月18日——xxx 或 2021年1月18日 - xxx
    pattern = r'(\d{4})年(\d{1,2})月(\d{1,2})日[——\-–\s]+(.+?)(?=\n|$)'
    
    for match in re.finditer(pattern, text):
        year, month, day, desc = match.groups()
        
        # 清理描述文本
        desc = desc.strip()
        if not desc or len(desc) < 5:
            continue
            
        events.append({
            'date': f"{year}-{int(month):02d}-{int(day):02d}",
            'year': int(year),
            'quarter': f"{year}Q{(int(month)-1)//3 + 1}",
            'description': desc
        })
    
    return events


# ========== AI分析事件 ==========
def analyze_events_batch(events):
    """批量分析事件的重要性和类型"""
    
    events_text = "\n".join([f"[{e['date']}] {e['description']}" for e in events])
    
    prompt = f"""请分析以下科大讯飞公司事件，为每个事件判断：
1. 重要性（1-5分）：5=战略级重大事件，4=重要事件，3=一般，2=较不重要，1=例行公告
2. 事件类型（只能选一个）：
   - financing: 融资相关（非公开发行、增发、回购、募集资金）
   - guarantee: 担保相关
   - equity_incentive: 股权激励（限制性股票、期权）
   - spinoff: 分拆上市
   - executive: 高管变动/承诺/增持
   - product_tech: 产品发布/技术突破/大模型
   - regulatory: 监管审批/政策
   - dividend: 分红派息
   - related_party: 关联交易
   - other: 其他

重要性判断参考：
- 5分：分拆上市完成、重大融资完成、星火大模型发布、被列入实体清单
- 4分：股权激励授予、大额担保（>1亿）、非公开发行获批、重要战略合作
- 3分：常规担保、日常关联交易预计、限售股解禁
- 2分：小额担保、例行会议
- 1分：纯程序性公告

事件列表：
{events_text}

返回JSON数组格式（只返回JSON，无其他内容）：
[{{"date":"2021-01-18","importance":4,"type":"financing","brief":"非公开发行预案"}},...]"""

    try:
        resp = client.chat.completions.create(
            model="qwen-plus",
            messages=[
                {'role': 'system', 'content': '你是专业的上市公司公告分析师，精准判断事件重要性。'},
                {'role': 'user', 'content': prompt}
            ],
            temperature=0.1
        )
        
        text = resp.choices[0].message.content
        # 提取JSON
        start = text.find('[')
        end = text.rfind(']') + 1
        if start >= 0 and end > start:
            return json.loads(text[start:end])
    except Exception as e:
        print(f"AI分析出错: {e}")
    
    return None


# ========== 生成季度哑变量 ==========
def generate_quarterly_dummies(df):
    """按季度聚合，生成哑变量表"""
    
    quarters = sorted(df['quarter'].unique())
    result = []
    
    for q in quarters:
        q_df = df[df['quarter'] == q]
        row = {'quarter': q}
        
        # 各类型哑变量（该季度是否发生该类事件）
        for et in EVENT_TYPES:
            row[et] = 1 if (q_df['type'] == et).any() else 0
        
        # 重大事件哑变量（重要性>=4）
        row['major_event'] = 1 if (q_df['importance'] >= 4).any() else 0
        
        # 统计信息
        row['event_count'] = len(q_df)
        row['max_importance'] = q_df['importance'].max() if len(q_df) > 0 else 0
        row['importance_sum'] = q_df['importance'].sum()  # 可用于加权
        
        # 重大事件描述（重要性>=4的事件）
        major = q_df[q_df['importance'] >= 4]['brief'].tolist()
        row['major_events_desc'] = '；'.join(major) if major else ''
        
        result.append(row)
    
    return pd.DataFrame(result)


# ========== 主函数 ==========
def main():
    print("=" * 50)
    print("科大讯飞事件哑变量处理")
    print("=" * 50)
    
    # 1. 读取文档
    print("\n[1/4] 读取Word文档...")
    text1 = read_docx(FILE1)
    text2 = read_docx(FILE2)
    print(f"  担保.docx: {len(text1)} 字符")
    print(f"  重大事件.docx: {len(text2)} 字符")
    
    # 2. 提取事件
    print("\n[2/4] 提取事件...")
    events1 = extract_events(text1)
    events2 = extract_events(text2)
    
    # 合并去重（按日期+描述前20字）
    all_events = events1 + events2
    seen = set()
    unique_events = []
    for e in all_events:
        key = e['date'] + e['description'][:20]
        if key not in seen:
            seen.add(key)
            unique_events.append(e)
    
    print(f"  担保文档: {len(events1)} 条")
    print(f"  重大事件文档: {len(events2)} 条")
    print(f"  去重后: {len(unique_events)} 条")
    
    # 3. AI分析（分批）
    print("\n[3/4] AI分析事件重要性...")
    analyzed = []
    batch_size = 30
    
    for i in range(0, len(unique_events), batch_size):
        batch = unique_events[i:i+batch_size]
        print(f"  处理 {i+1}-{min(i+batch_size, len(unique_events))} / {len(unique_events)}...")
        
        result = analyze_events_batch(batch)
        if result:
            analyzed.extend(result)
        else:
            # AI失败时用默认值
            for e in batch:
                analyzed.append({
                    'date': e['date'],
                    'importance': 2,
                    'type': 'other',
                    'brief': e['description'][:50]
                })
        
        time.sleep(1)  # 避免请求过快
    
    # 创建明细DataFrame
    detail_df = pd.DataFrame(analyzed)
    detail_df['quarter'] = detail_df['date'].apply(
        lambda x: f"{x[:4]}Q{(int(x[5:7])-1)//3 + 1}"
    )
    detail_df = detail_df.sort_values('date').reset_index(drop=True)
    
    # 4. 生成季度哑变量
    print("\n[4/4] 生成季度哑变量...")
    quarterly_df = generate_quarterly_dummies(detail_df)
    
    # 保存Excel
    print(f"\n保存到: {OUTPUT}")
    with pd.ExcelWriter(OUTPUT, engine='openpyxl') as writer:
        # Sheet1: 季度哑变量（模型训练用）
        quarterly_df.to_excel(writer, sheet_name='季度哑变量', index=False)
        
        # Sheet2: 事件明细（核查用）
        detail_df.to_excel(writer, sheet_name='事件明细', index=False)
        
        # Sheet3: 统计汇总
        summary = pd.DataFrame({
            '统计项': ['总事件数', '重大事件数(≥4分)', '季度数', '平均每季度事件数'],
            '数值': [
                len(detail_df),
                (detail_df['importance'] >= 4).sum(),
                len(quarterly_df),
                round(len(detail_df) / len(quarterly_df), 1)
            ]
        })
        summary.to_excel(writer, sheet_name='统计汇总', index=False)
    
    # 打印预览
    print("\n" + "=" * 50)
    print("季度哑变量预览（前10行）：")
    print(quarterly_df[['quarter', 'financing', 'guarantee', 'spinoff', 
                        'equity_incentive', 'major_event', 'event_count']].head(10).to_string())
    
    print("\n重大事件预览（重要性≥4）：")
    major = detail_df[detail_df['importance'] >= 4][['date', 'type', 'importance', 'brief']]
    print(major.head(15).to_string())
    
    print(f"\n✅ 完成！共 {len(quarterly_df)} 个季度，{len(detail_df)} 条事件")


if __name__ == "__main__":
    main()