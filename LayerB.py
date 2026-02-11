import pandas as pd
import numpy as np
import warnings
from pathlib import Path
from datetime import datetime
import os
# 时序模型相关
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.arima.model import ARIMA
from prophet import Prophet
import lightgbm as lgb
# 评估相关
from sklearn.metrics import mean_absolute_percentage_error
from sklearn.model_selection import TimeSeriesSplit

warnings.filterwarnings('ignore')

# ========== 1. 数据加载与准备 ==========
print("正在加载数据...")

# 设置文件路径
data_path = r"E:\vscode_python\kuaijianli\科大讯飞财务预测结果2.xlsx"
event_path = r"E:\vscode_python\kuaijianli\科大讯飞事件哑变量.xlsx"

# 读取三个主要数据表
df_revenue = pd.read_excel(data_path, sheet_name="季度收入预测")
df_cost = pd.read_excel(data_path, sheet_name="季度成本预测") 

# 读取事件哑变量表
df_events = pd.read_excel(event_path, sheet_name="季度哑变量")

# 将时间列设置为索引
df_revenue['时间'] = pd.to_datetime(df_revenue['时间'].str.replace('Q', '-Q'))
df_cost['时间'] = pd.to_datetime(df_cost['时间'].str.replace('Q', '-Q'))
df_events['quarter'] = pd.to_datetime(df_events['quarter'].str.replace('Q', '-Q'))

df_revenue.set_index('时间', inplace=True)
df_cost.set_index('时间', inplace=True)
df_events.set_index('quarter', inplace=True)

# 定义历史数据截止点（2025Q3）
cutoff_date = pd.Timestamp('2025-07-01')  # 2025Q3的起始日期

# 分离历史数据和未来预测数据
revenue_hist = df_revenue[:cutoff_date].copy()
cost_hist = df_cost[:cutoff_date].copy()
events_hist = df_events[:cutoff_date].copy()

# 未来需要预测的时间段
future_dates = df_revenue[cutoff_date:].index
# QS表示季度开始日期
n_future = len(future_dates)

print(f"历史数据期间: {revenue_hist.index[0]} 到 {revenue_hist.index[-1]}")
print(f"需要预测期间: {future_dates[0]} 到 {future_dates[-1]}, 共{n_future}个季度")

# ========== 2. 定义需要建模的科目 ==========
# 收入相关科目
revenue_cols = ['智慧教育_金额', '开放平台_金额', '智慧城市_金额', '其他_金额']
# 成本相关科目  
cost_cols = ['智慧教育_金额', '开放平台_金额', '智慧城市_金额', '其他_金额']

# ========== 3. 特征工程函数 ==========
def create_features(series, events_df=None):
    """
    为时间序列创建特征
    包括滞后项、移动平均、季节性特征、事件特征等
    """
    df = pd.DataFrame({'y': series})
    
    # 滞后特征（1期、4期年同比）
    df['lag1'] = series.shift(1)
    df['lag2'] = series.shift(2) 
    df['lag4'] = series.shift(4)  # 年同比
    
    # 移动平均特征
    df['ma2'] = series.rolling(window=2).mean()
    df['ma4'] = series.rolling(window=4).mean()
    
    # 增长率特征
    df['growth_qoq'] = series.pct_change(1)  # 环比增长率
    df['growth_yoy'] = series.pct_change(4)  # 同比增长率
    
    # 季节性特征（提取季度）
    df['quarter'] = df.index.quarter
    df['year'] = df.index.year
    
    # 添加事件特征（如果有）
    if events_df is not None and len(events_df) > 0:
        # 选择重要的事件特征
        event_features = ['financing', 'guarantee', 'equity_incentive', 
                         'product_tech', 'major_event', 'event_count']
        for col in event_features:
            if col in events_df.columns:
                df[col] = events_df[col].reindex(df.index, fill_value=0)
    
    return df.dropna()

# ========== 4. 模型训练与预测函数 ==========

def train_ets(series, n_pred):
    """
    ETS模型（指数平滑）
    适合捕捉趋势和季节性模式
    """
    try:
        # 使用加法模型，seasonal_periods=4表示季度数据
        model = ExponentialSmoothing(series, 
                                    trend='add',  # 加法趋势
                                    seasonal='add',  # 加法季节性
                                    seasonal_periods=4)  # 4个季度为一个周期
        fit = model.fit(optimized=True)
        forecast = fit.forecast(steps=n_pred)
        return forecast
    except:
        # 如果加法模型失败，尝试乘法模型
        try:
            model = ExponentialSmoothing(series, 
                                        trend='mul', 
                                        seasonal='mul', 
                                        seasonal_periods=4)
            fit = model.fit(optimized=True)
            forecast = fit.forecast(steps=n_pred)
            return forecast
        except:
            # 如果都失败，返回简单的均值预测
            return pd.Series([series.mean()] * n_pred, index=future_dates)

def train_arimax(series, exog_hist, exog_future, n_pred):
    """
    ARIMAX模型（带外生变量的ARIMA）
    order=(1,1,1)表示AR(1), 差分1次, MA(1)
    """
    try:
        # 确保外生变量对齐
        exog_train = exog_hist.reindex(series.index, fill_value=0)
        
        model = ARIMA(series, 
                     exog=exog_train,
                     order=(1,1,1))  # 可以通过网格搜索优化
        fit = model.fit()
        
        # 预测需要提供未来的外生变量
        exog_pred = exog_future.reindex(future_dates, fill_value=0)
        forecast = fit.forecast(steps=n_pred, exog=exog_pred)
        return forecast
    except:
        # 如果失败，使用简单ARIMA（无外生变量）
        try:
            model = ARIMA(series, order=(1,1,1))
            fit = model.fit()
            forecast = fit.forecast(steps=n_pred)
            return forecast
        except:
            # 返回简单预测
            return pd.Series([series.iloc[-1]] * n_pred, index=future_dates)

def train_prophet(series, events_df=None):
    """
    Prophet模型（Facebook开发的时序预测模型）
    擅长处理节假日效应和变点
    """
    try:
        # 准备Prophet需要的数据格式
        df_prophet = pd.DataFrame({
            'ds': series.index,
            'y': series.values
        })
        
        # 初始化模型
        model = Prophet(
            seasonality_mode='additive',  # 加法季节性
            yearly_seasonality=True,  # 年度季节性
            weekly_seasonality=False,  # 关闭周季节性（季度数据不需要）
            changepoint_prior_scale=0.05  # 变点灵敏度
        )
        
        # 添加事件回归项
        if events_df is not None:
            # 只添加最重要的几个事件
            for col in ['financing', 'major_event']:
                if col in events_df.columns:
                    df_prophet[col] = events_df[col].reindex(series.index, fill_value=0).values
                    model.add_regressor(col)
        
        # 训练模型
        model.fit(df_prophet)
        
        # 创建未来数据框
        future = model.make_future_dataframe(periods=n_future, freq='QS')
        
        # 添加未来事件（简单假设为0）
        if events_df is not None:
            for col in ['financing', 'major_event']:
                if col in events_df.columns:
                    future[col] = 0
        
        # 预测
        forecast = model.predict(future)
        pred_values = forecast.iloc[-n_future:]['yhat'].values
        
        return pd.Series(pred_values, index=future_dates)
    except:
        # 返回趋势延续预测
        trend = (series.iloc[-1] - series.iloc[-5]) / 4
        pred = [series.iloc[-1] + trend * i for i in range(1, n_future+1)]
        return pd.Series(pred, index=future_dates)

def train_lightgbm(series, events_df=None):
    """
    LightGBM模型（梯度提升树）
    适合捕捉非线性关系
    """
    try:
        # 创建特征
        df_features = create_features(series, events_df)
        
        # 准备训练数据
        X = df_features.drop('y', axis=1)
        y = df_features['y']
        
        # 时间序列分割验证（保留最后20%作为验证集）
        split_point = int(len(X) * 0.8)
        X_train = X.iloc[:split_point]
        y_train = y.iloc[:split_point]
        X_val = X.iloc[split_point:]
        y_val = y.iloc[split_point:]
        
        # 训练模型
        model = lgb.LGBMRegressor(
            n_estimators=100,  # 树的数量
            learning_rate=0.05,  # 学习率
            max_depth=5,  # 树的最大深度
            num_leaves=31,  # 叶子节点数
            random_state=42,
            verbose=-1
        )
        
        model.fit(X_train, y_train,
                 eval_set=[(X_val, y_val)],
                 callbacks=[lgb.early_stopping(10), lgb.log_evaluation(0)])
        
        # 递归预测未来（因为需要用预测值作为下一期的滞后特征）
        predictions = []
        last_known = series.copy()
        
        for i in range(n_future):
            # 获取最新的特征
            temp_series = pd.concat([last_known, pd.Series(predictions, 
                                   index=future_dates[:len(predictions)])])
            
            # 创建预测特征
            pred_features = create_features(temp_series, events_df)
            
            # 取最后一行作为预测输入
            X_pred = pred_features.iloc[-1:].drop('y', axis=1)
            
            # 预测
            pred = model.predict(X_pred)[0]
            predictions.append(pred)
        
        return pd.Series(predictions, index=future_dates)
    except:
        # 简单线性外推
        x = np.arange(len(series))
        y = series.values
        z = np.polyfit(x, y, 1)
        trend = z[0]
        last_val = series.iloc[-1]
        pred = [last_val + trend * i for i in range(1, n_future+1)]
        return pd.Series(pred, index=future_dates)

# ========== 5. 交叉验证评估函数 ==========
def evaluate_models(series, events_df=None, n_splits=3):
    """
    使用滚动交叉验证评估各模型的MAPE
    """
    mape_scores = {
        'ETS': [],
        'ARIMAX': [],
        'Prophet': [],
        'LightGBM': []
    }
    
    # 时间序列分割
    tscv = TimeSeriesSplit(n_splits=n_splits)
    
    for train_idx, test_idx in tscv.split(series):
        train_data = series.iloc[train_idx]
        test_data = series.iloc[test_idx]
        n_test = len(test_data)
        
        if n_test < 2:  # 测试集太小则跳过
            continue
            
        # ETS预测
        try:
            pred_ets = train_ets(train_data, n_test)
            if len(pred_ets) == n_test:
                mape_ets = mean_absolute_percentage_error(test_data, pred_ets)
                mape_scores['ETS'].append(mape_ets)
        except:
            pass
        
        # ARIMAX预测
        try:
            if events_df is not None:
                events_train = events_df.iloc[train_idx]
                events_test = events_df.iloc[test_idx]
                pred_arimax = train_arimax(train_data, events_train, events_test, n_test)
                if len(pred_arimax) == n_test:
                    mape_arimax = mean_absolute_percentage_error(test_data, pred_arimax)
                    mape_scores['ARIMAX'].append(mape_arimax)
        except:
            pass
        
        # Prophet预测（训练成本高，可选择性评估）
        # LightGBM预测（训练成本高，可选择性评估）
    
    # 计算平均MAPE
    avg_mape = {}
    for model, scores in mape_scores.items():
        if scores:
            avg_mape[model] = np.mean(scores)
        else:
            avg_mape[model] = 1.0  # 如果没有有效分数，设置为1（权重最低）
    
    return avg_mape

# ========== 6. 主要预测流程 ==========
print("\n开始训练模型并生成预测...")

# 存储所有预测结果
all_predictions = {}

# 对每个科目进行预测
all_subjects = [
    ('revenue', revenue_cols, revenue_hist),
    ('cost', cost_cols, cost_hist)
]

for category, columns, hist_data in all_subjects:
    print(f"\n正在处理 {category} 类别...")
    
    for col in columns:
        print(f"  预测科目: {col}")
        series = hist_data[col]
        
        # 训练各个模型并预测
        predictions = {}
        
        # ETS模型
        pred_ets = train_ets(series, n_future)
        predictions['ETS'] = pred_ets
        
        # ARIMAX模型
        pred_arimax = train_arimax(series, events_hist[['financing', 'major_event']], 
                                   df_events[['financing', 'major_event']], n_future)
        predictions['ARIMAX'] = pred_arimax
        
        # Prophet模型
        pred_prophet = train_prophet(series, events_hist)
        predictions['Prophet'] = pred_prophet
        
        # LightGBM模型
        pred_lgb = train_lightgbm(series, events_hist)
        predictions['LightGBM'] = pred_lgb
        
        # 评估模型获取权重（简化版：使用最近数据的简单误差）
        # 这里使用简单的方法：对最后4个季度进行回测
        weights = {'ETS': 0.25, 'ARIMAX': 0.25, 'Prophet': 0.25, 'LightGBM': 0.25}
        
        # 尝试基于历史表现调整权重
        try:
            mape_dict = evaluate_models(series, events_hist, n_splits=2)
            # 根据MAPE反比计算权重
            total_inv_mape = sum(1/v for v in mape_dict.values() if v > 0)
            if total_inv_mape > 0:
                for model in weights.keys():
                    if model in mape_dict and mape_dict[model] > 0:
                        weights[model] = (1/mape_dict[model]) / total_inv_mape
        except:
            pass  # 如果评估失败，使用默认权重
        
        # 组合预测（加权平均）
        combined_pred = pd.Series(0, index=future_dates)
        for model, pred in predictions.items():
            combined_pred += pred * weights[model]
        
        # 存储结果
        all_predictions[f"{category}_{col}"] = {
            'predictions': predictions,
            'weights': weights,
            'combined': combined_pred
        }

# ========== 7. 计算调整量 ==========
print("\n计算调整量...")

# 获取原始预测值（Layer A）
original_predictions = {}

for category, columns, full_data in [
    ('revenue', revenue_cols, df_revenue),
    ('cost', cost_cols, df_cost)
]:
    for col in columns:
        original_predictions[f"{category}_{col}"] = full_data[col][future_dates]

# 计算调整因子
adjustments = {}
adjusted_values = {}

for key in all_predictions.keys():
    # Layer B预测值（模型组合预测）
    layer_b = all_predictions[key]['combined']
    
    # Layer A原始预测值
    layer_a = original_predictions[key]
    
    # 计算调整率（百分比）
    adj_rate = ((layer_b - layer_a) / layer_a * 100).fillna(0)
    
    # 计算调整后的值
    adjusted = layer_a * (1 + adj_rate / 100)
    
    adjustments[key] = {
        'layer_a_original': layer_a,
        'layer_b_prediction': layer_b,
        'adjustment_rate_%': adj_rate,
        'adjusted_value': adjusted
    }

# ========== 8. 保存结果 ==========
print("\n保存结果到Excel...")

# 创建输出文件夹
output_dir = Path(r"E:\vscode_python\kuaijianli\LayerB_预测结果")
output_dir.mkdir(exist_ok=True)

# 保存时间戳
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

# 1. 保存各模型的独立预测结果
with pd.ExcelWriter(output_dir / f"各模型预测详情_{timestamp}.xlsx") as writer:
    for key, value in all_predictions.items():
        # 创建详细结果表
        df_detail = pd.DataFrame()
        df_detail['时间'] = future_dates
        
        for model in ['ETS', 'ARIMAX', 'Prophet', 'LightGBM']:
            df_detail[f'{model}_预测'] = value['predictions'][model].values
        
        df_detail['组合预测'] = value['combined'].values
        
        # 添加权重信息
        weights_df = pd.DataFrame([value['weights']], index=['权重'])
        
        # 写入Excel
        df_detail.to_excel(writer, sheet_name=key[:30], index=False)  # sheet名称限制长度
        weights_df.to_excel(writer, sheet_name=key[:30], startrow=len(df_detail)+2)

# 2. 保存调整量汇总表
adjustment_summary = pd.DataFrame()
adjustment_summary['时间'] = future_dates

for key, adj_data in adjustments.items():
    # 原始值
    adjustment_summary[f'{key}_原始'] = adj_data['layer_a_original'].values
    # LayerB预测值
    adjustment_summary[f'{key}_LayerB'] = adj_data['layer_b_prediction'].values
    # 调整率
    adjustment_summary[f'{key}_调整率%'] = adj_data['adjustment_rate_%'].values

adjustment_summary.to_excel(output_dir / f"调整量汇总_{timestamp}.xlsx", index=False)

# 3. 保存调整后的最终预测表
with pd.ExcelWriter(output_dir / f"调整后财务预测_{timestamp}.xlsx") as writer:
    # 收入表
    revenue_adjusted = pd.DataFrame()
    revenue_adjusted['时间'] = future_dates
    for col in revenue_cols:
        key = f'revenue_{col}'
        revenue_adjusted[col] = adjustments[key]['adjusted_value'].values
    revenue_adjusted['总收入'] = revenue_adjusted[revenue_cols].sum(axis=1)
    revenue_adjusted.to_excel(writer, sheet_name='调整后收入预测', index=False)
    
    # 成本表
    cost_adjusted = pd.DataFrame()
    cost_adjusted['时间'] = future_dates
    for col in cost_cols:
        key = f'cost_{col}'
        cost_adjusted[col] = adjustments[key]['adjusted_value'].values
    cost_adjusted['总成本'] = cost_adjusted[cost_cols].sum(axis=1)
    cost_adjusted.to_excel(writer, sheet_name='调整后成本预测', index=False)

# 4. 保存对比分析表
with pd.ExcelWriter(output_dir / f"对比分析_{timestamp}.xlsx") as writer:
    for category in ['revenue', 'cost']:
        df_compare = pd.DataFrame()
        df_compare['时间'] = future_dates
        
        # 获取该类别的所有科目
        if category == 'revenue':
            cols = revenue_cols
        if category == 'cost':
            cols = cost_cols
        
        for col in cols:
            key = f'{category}_{col}'
            df_compare[f'{col}_原始'] = adjustments[key]['layer_a_original'].values
            df_compare[f'{col}_调整后'] = adjustments[key]['adjusted_value'].values
            df_compare[f'{col}_变化率%'] = adjustments[key]['adjustment_rate_%'].values
        
        df_compare.to_excel(writer, sheet_name=category, index=False)

print(f"\n所有结果已保存到: {output_dir}")
print("主要输出文件:")
print(f"  1. 各模型预测详情_{timestamp}.xlsx - 包含每个模型的独立预测和权重")
print(f"  2. 调整量汇总_{timestamp}.xlsx - 所有科目的调整量汇总")
print(f"  3. 调整后财务预测_{timestamp}.xlsx - 最终调整后的财务预测")
print(f"  4. 对比分析_{timestamp}.xlsx - 原始vs调整后的对比分析")

print("\n预测完成!")