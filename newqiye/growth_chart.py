from flask import Flask, render_template_string
import pandas as pd
import numpy as np
from datetime import datetime
import psycopg2
from psycopg2 import OperationalError, ProgrammingError
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError
import matplotlib.pyplot as plt
import urllib.parse
from tabulate import tabulate
import logging

app_conn_params = {
    "host": "10.220.69.89",
    "port": "5432",
    "dbname": "nep_app",  # 库名
    "user": "nep",
    "password": "Nep6yhn7ujmnepdev"
}

# 2. 对密码进行URL编码（密码包含特殊字符@）
encoded_password = urllib.parse.quote_plus(app_conn_params["password"])

# 创建 SQLAlchemy 引擎
# 格式: postgresql://username:password@host:port/dbname
engine = create_engine(
    f"postgresql://{app_conn_params['user']}:{encoded_password}@{app_conn_params['host']}:{app_conn_params['port']}/{app_conn_params['dbname']}",
    pool_size=15,  # 连接池大小
    max_overflow=30,  # 超过连接池大小时的最大连接数
    pool_recycle=3600,  # 连接超时时间(秒)
    pool_pre_ping=True,  # 检查连接是否有效
)

users_query = """
select 
*
FROM nep_user 
WHERE is_deleted = 0
"""

user_log_query = """
SELECT l.*,
        CASE length(u.user_name)
           WHEN 1 THEN '*'
           WHEN 2 THEN left(u.user_name, 1) || '*' 
           ELSE left(u.user_name, 1) || repeat('*', length(u.user_name) - 2) || right(u.user_name, 1)
        END AS user_name 
FROM
  (SELECT DATE(created_at) AS created_date,
          user_id,
          count(DISTINCT thread_id) AS dialogues_numbers,
          count(thread_id) AS dialogues_frequency
   FROM usage_log
   WHERE action = 'run_agent'
     AND status = 'start'
     AND thread_type IN ('chat','titan')
   GROUP BY created_date,user_id
   ) l
LEFT JOIN nep_user u ON l.user_id = u.user_code
"""

daily_dialogues_query = """
SELECT DATE(created_at) AS created_date,
          count(DISTINCT thread_id) AS dialogues_numbers
   FROM usage_log
   WHERE action = 'run_agent'
     AND status = 'start'
     AND thread_type IN ('chat','titan')
   GROUP BY created_date
"""

# 初始化数据变量
user_df = None
daily_dialogues_df = None
data = {}

app = Flask(__name__)

# @cache_data(ttl=300) 

logger = logging.getLogger(__name__)
def fetch_data():
    """从数据库获取数据"""
    global user_df, daily_dialogues_df
    
    try:
        print(f"正在从nep_app数据库查询数据...")
        
        with engine.connect() as connection:
            user_df = pd.read_sql(users_query, connection)   
            daily_dialogues_df = pd.read_sql(daily_dialogues_query, connection)
        print(f"成功查询到 {len(user_df)} 条用户记录。")
        print(f"成功查询到 {len(daily_dialogues_df)} 每日对话记录。")
 
        return True
        
    except SQLAlchemyError as e:
        print(f"数据库操作错误: {str(e)}")
        return False
    except Exception as e:
        print(f"发生错误: {str(e)}")
        return False

def process_user_data():
    """处理用户数据"""
    global data, creator_data, log_data, funnel_data
    
    if user_df is None:
        logger.error("用户数据未加载")
        return
    
    # --- 数据处理和分析 (与之前的逻辑相同) ---

    # 确保 created_at 列是 datetime 类型
    user_df["created_at"] = pd.to_datetime(user_df["created_at"])
    # 获取最早的注册月份
    earliest_month = user_df["created_at"].min().to_period("M")
    # 当前月份
    current_month = pd.Timestamp.now().to_period("M")
    # 生成自然月份序列（从最早月份到当前月份）
    all_months = []
    month = earliest_month
    while month <= current_month:
        all_months.append(month.strftime("%Y-%m"))
        month += 1  # 增加一个月
    
    print(f"自然月份序列: {all_months}")

    # 最早日期（取 date，去掉时分秒）
    start_date = user_df["created_at"].min().normalize()
    # 今日
    end_date = pd.Timestamp.now().normalize()
    # 生成完整的自然日序列
    all_days = pd.date_range(start=start_date, end=end_date, freq="D")
    # 转成字符串
    all_days_str = all_days.strftime("%Y-%m-%d").tolist()

    # print(f"自然日期序列: {all_days_str}")


    # 1. 用户注册时间分析
    user_df["created_date"] = user_df["created_at"].dt.date
    user_df["created_month"] = user_df["created_at"].dt.to_period("M")
    user_df["created_week"] = user_df["created_at"].dt.isocalendar().week
    user_df["created_year"] = user_df["created_at"].dt.isocalendar().year

    print("用户注册时间月分布:")
    monthly_signups = user_df["created_month"].value_counts().sort_index()
    print("按月统计:")
    print(monthly_signups)

    print("用户注册时间日分布:")
    daily_signups = user_df["created_date"].value_counts().sort_index()
    print("按日统计:")
    print(daily_signups)
    # 将用户注册数据对齐到自然月份序列
    aligned_signups_data = []
    for month_str in all_months:
        month_period = pd.Period(month_str, freq="M")
        if month_period in monthly_signups.index:
            aligned_signups_data.append(monthly_signups[month_period])
        else:
            aligned_signups_data.append(0)

    # 转换日期格式
    daily_dialogues_df['created_date'] = pd.to_datetime(daily_dialogues_df['created_date'])
    # 按月份汇总对话数
    daily_dialogues_df['month'] = daily_dialogues_df['created_date'].dt.to_period('M')
    monthly_dialogues = daily_dialogues_df.groupby('month')['dialogues_numbers'].sum().sort_index()

    # 创建与用户增长数据相同月份的对话数据（填充缺失月份为0）
    aligned_dialogues_data = []
    for month_str in all_months:
        month_period = pd.Period(month_str, freq="M")
        if month_period in monthly_dialogues.index:
            aligned_dialogues_data.append(monthly_dialogues[month_period])
        else:
            aligned_dialogues_data.append(0)
    
    print("月度对话数据已处理完成")
    print(f"对话月份: {all_months}")
    print(f"对话数据: {aligned_dialogues_data}")
    
    # 按日统计用户注册数
    daily_signups = (
        user_df
        .assign(date=user_df["created_at"].dt.normalize())
        .groupby("date")
        .size()
    )

    # 对齐到自然日序列，缺失补 0
    d_aligned_signups_data = (
        daily_signups
        .reindex(all_days, fill_value=0)
        .tolist()
    )
    # 按月份和日期聚合用户注册数
    daily_user_counts = (
        user_df
        .assign(date=user_df["created_at"].dt.normalize())
        .groupby([user_df["created_at"].dt.to_period("M"), "date"])
        .size()
        .unstack(fill_value=0)
    )

    # 按月份和日期聚合对话数
    daily_conversation_counts = (
        daily_dialogues_df
        .assign(date=pd.to_datetime(daily_dialogues_df["created_date"]).dt.normalize())
        .groupby([pd.to_datetime(daily_dialogues_df["created_date"]).dt.to_period("M"), "date"])
        .sum()["dialogues_numbers"]
        .unstack(fill_value=0)
    )

    # 将结果封装为字典
    daily_data = {}
    for month in daily_user_counts.index:
        month_str = str(month)
        daily_data[month_str] = {
            "labels": [date.strftime("%m/%d") for date in daily_user_counts.columns],
            "users": daily_user_counts.loc[month].tolist(),
            "conversations": daily_conversation_counts.loc[month].tolist()
        }

    # 添加到全局 data 字典中
    data["daily_data"] = daily_data
    # 数据封装
    data = {
        "growth_labels": all_months,  # 自然月份
        "growth_data": [int(x) for x in aligned_signups_data],  # 注册数据
        "monthly_dialogues_data" : [int(x) for x in aligned_dialogues_data],
        "daily_dialogues_data" : [int(x) for x in d_aligned_signups_data],
        "daily_data": daily_data
    }
    
def main():
    """主函数"""
    if fetch_data():
        process_user_data()
        print("数据处理完成")
    else:
        print("数据获取失败")

# 在应用启动时执行数据加载
main()

# HTML模板
html_template = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>用户增长与活跃度分析</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.8/dist/chart.umd.min.js"></script>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            display: flex;
            justify-content: center;
            align-items: center;
            padding: 20px;
        }
        
        .container {
            background: white;
            border-radius: 20px;
            box-shadow: 0 20px 40px rgba(0, 0, 0, 0.1);
            padding: 30px;
            width: 100%;
            max-width: 1200px;
        }
        
        .chart-header {
            margin-bottom: 30px;
        }
        
        .chart-header h1 {
            color: #333;
            font-size: 24px;
            font-weight: 600;
            margin-bottom: 10px;
        }
        
        .chart-header p {
            color: #666;
            font-size: 16px;
        }
        
        .chart-controls {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 20px;
            padding: 15px;
            background: #f8f9fa;
            border-radius: 10px;
        }
        
        .view-controls {
            display: flex;
            gap: 10px;
        }
        
        .view-controls button {
            padding: 8px 16px;
            border: 2px solid #4a6cf7;
            background: white;
            color: #4a6cf7;
            border-radius: 6px;
            cursor: pointer;
            font-weight: 500;
            transition: all 0.3s ease;
        }
        
        .view-controls button:hover {
            background: #4a6cf7;
            color: white;
        }
        
        .view-controls button.active {
            background: #4a6cf7;
            color: white;
        }
        
        .back-button {
            padding: 8px 16px;
            border: none;
            background: #6c757d;
            color: white;
            border-radius: 6px;
            cursor: pointer;
            font-weight: 500;
            transition: all 0.3s ease;
            display: none;
        }
        
        .back-button:hover {
            background: #5a6268;
        }
        
        .current-month-indicator {
            font-size: 14px;
            color: #4a6cf7;
            font-weight: 500;
            padding: 8px 16px;
            background: rgba(74, 108, 247, 0.1);
            border-radius: 6px;
            display: none;
        }
        
        .chart-container {
            position: relative;
            width: 100%;
            height: 500px;
            margin-bottom: 20px;
        }
        
        .legend {
            display: flex;
            justify-content: center;
            gap: 30px;
            margin-top: 20px;
        }
        
        .legend-item {
            display: flex;
            align-items: center;
            gap: 8px;
        }
        
        .legend-color {
            width: 20px;
            height: 20px;
            border-radius: 3px;
        }
        
        .legend-text {
            font-size: 14px;
            color: #333;
        }
        
        .tooltip {
            position: fixed;
            background: rgba(0, 0, 0, 0.9);
            color: white;
            padding: 12px 16px;
            border-radius: 8px;
            font-size: 12px;
            pointer-events: none;
            opacity: 0;
            transition: opacity 0.3s ease;
            z-index: 1000;
            max-width: 200px;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.2);
        }
        
        .tooltip-header {
            font-weight: 600;
            margin-bottom: 8px;
            color: #4a6cf7;
            font-size: 13px;
        }
        
        .tooltip-item {
            display: flex;
            justify-content: space-between;
            gap: 10px;
            margin-bottom: 4px;
        }
        
        .tooltip-value {
            font-weight: 500;
        }
        
        .statistics {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 15px;
            margin-top: 20px;
        }
        
        .stat-card {
            background: #f8f9fa;
            padding: 15px;
            border-radius: 10px;
            border-left: 4px solid #4a6cf7;
        }
        
        .stat-card h3 {
            font-size: 12px;
            color: #666;
            margin-bottom: 5px;
        }
        
        .stat-card p {
            font-size: 20px;
            font-weight: 600;
            color: #333;
        }
        
        .loading {
            display: none;
            position: absolute;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background: rgba(255, 255, 255, 0.9);
            justify-content: center;
            align-items: center;
            z-index: 100;
        }
        
        .spinner {
            width: 40px;
            height: 40px;
            border: 3px solid #f3f3f3;
            border-top: 3px solid #4a6cf7;
            border-radius: 50%;
            animation: spin 1s linear infinite;
        }
        
        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }
        
        .chart-wrapper {
            position: relative;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="chart-header">
            <h1>用户增长与活跃度分析</h1>
            <p>新增用户数与对话数趋势分析（点击月份可查看每日详情）</p>
        </div>
        
        <div class="chart-controls">
            <div class="view-controls">
                <button id="monthlyView" class="active">月度视图</button>
                <button id="dailyView">日度视图</button>
            </div>
            <div id="monthIndicator" class="current-month-indicator"></div>
            <button id="backToMonth" class="back-button">返回月度视图</button>
        </div>
        
        <div class="chart-wrapper">
            <div id="loading" class="loading">
                <div class="spinner"></div>
            </div>
            <div class="chart-container">
                <canvas id="growthChart"></canvas>
            </div>
        </div>
        
        <div class="legend">
            <div class="legend-item">
                <div class="legend-color" style="background: #4a6cf7;"></div>
                <span class="legend-text">新增用户数（左侧坐标轴）</span>
            </div>
            <div class="legend-item">
                <div class="legend-color" style="background: #ff6384;"></div>
                <span class="legend-text">对话数（右侧坐标轴）</span>
            </div>
        </div>
    </div>
    
    <div id="tooltip" class="tooltip"></div>
    
    <script>
        // 完整的月度数据
        const monthlyData = {
            labels: {{ data.growth_labels|tojson }},
            datasets: [
                {
                    label: '新增用户数',
                    data:  {{ data.growth_data|tojson }},
                    borderColor: '#4a6cf7',
                    backgroundColor: 'rgba(74, 108, 247, 0.1)',
                    borderWidth: 3,
                    tension: 0.3,
                    pointRadius: 5,
                    pointHoverRadius: 7,
                    yAxisID: 'y-left'  // 指定使用左侧坐标轴
                },
                {
                    label: '对话数',
                    data: {{ data.monthly_dialogues_data|tojson }},
                    borderColor: '#ff6384',
                    backgroundColor: 'rgba(255, 99, 132, 0.1)',
                    borderWidth: 3,
                    tension: 0.3,
                    fill: false,
                    pointRadius: 5,
                    pointHoverRadius: 7,
                    yAxisID: 'y-right'  // 指定使用右侧坐标轴
                }
            ]
        };

        // 日度数据
        const dailyData = {{ data.daily_data|tojson }};

        let chart = null;
        let currentView = 'monthly';
        let currentMonth = null;
        const tooltip = document.getElementById('tooltip');

        // 初始化图表
        function initChart() {
            const ctx = document.getElementById('growthChart').getContext('2d');
            
            chart = new Chart(ctx, {
                type: 'line',
                data: JSON.parse(JSON.stringify(monthlyData)),
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    interaction: {
                        mode: 'index',
                        intersect: false
                    },
                    onHover: handleChartHover,
                    onClick: handleChartClick,
                    plugins: {
                        legend: {
                            display: false
                        },
                        tooltip: {
                            enabled: false
                        }
                    },
                    scales: {
                        x: {
                            grid: {
                                color: 'rgba(0, 0, 0, 0.05)'
                            },
                            ticks: {
                                font: {
                                    size: 12
                                },
                                maxTicksLimit: 12
                            }
                        },
                        'y-left': {
                            type: 'linear',
                            display: true,
                            position: 'left',
                            beginAtZero: true,
                            grid: {
                                drawOnChartArea: false, // 只在左侧显示网格线
                                color: 'rgba(0, 0, 0, 0.05)'
                            },
                            ticks: {
                                font: {
                                    size: 12
                                },
                                color: '#4a6cf7', // 左侧坐标轴颜色与折线一致
                                callback: function(value) {
                                    return value.toLocaleString();
                                }
                            },
                            title: {
                                display: true,
                                text: '新增用户数 (人)',
                                color: '#4a6cf7',
                                font: {
                                    size: 12,
                                    weight: 'bold'
                                }
                            }
                        },
                        'y-right': {
                            type: 'linear',
                            display: true,
                            position: 'right',
                            beginAtZero: true,
                            grid: {
                                drawOnChartArea: false, // 只在右侧显示网格线
                                color: 'rgba(0, 0, 0, 0.05)'
                            },
                            ticks: {
                                font: {
                                    size: 12
                                },
                                color: '#ff6384', // 右侧坐标轴颜色与折线一致
                                callback: function(value) {
                                    return value.toLocaleString();
                                }
                            },
                            title: {
                                display: true,
                                text: '对话数 (次)',
                                color: '#ff6384',
                                font: {
                                    size: 12,
                                    weight: 'bold'
                                }
                            }
                        }
                    }
                }
            });
            
            updateStatistics(monthlyData);
        }

        // 处理图表悬停
        function handleChartHover(evt, items) {
            if (!items || items.length === 0) {
                tooltip.style.opacity = '0';
                return;
            }
            
            // 获取当前x轴索引下的所有数据点
            const chartElement = evt.native.target;
            const chartRect = chartElement.getBoundingClientRect();
            
            // 计算平均位置
            let totalX = 0;
            let totalY = 0;
            let pointCount = 0;
            
            // 收集所有数据点的信息
            let tooltipContent = '';
            let timeLabel = '';
            
            // 按x轴索引分组数据点
            const pointsByIndex = {};
            
            items.forEach(item => {
                const index = item.index;
                if (!pointsByIndex[index]) {
                    pointsByIndex[index] = [];
                }
                pointsByIndex[index].push(item);
            });
            
            // 找出最接近鼠标的数据点组
            let closestGroup = null;
            let minDistance = Infinity;
            
            for (const index in pointsByIndex) {
                const group = pointsByIndex[index];
                const firstPoint = chart.getDatasetMeta(group[0].datasetIndex).data[group[0].index];
                const pointX = firstPoint.x;
                const pointY = firstPoint.y;
                
                // 计算鼠标到该数据点组的距离
                const distance = Math.abs(evt.x - pointX);
                
                if (distance < minDistance) {
                    minDistance = distance;
                    closestGroup = group;
                }
            }
            
            if (!closestGroup) {
                tooltip.style.opacity = '0';
                return;
            }
            
            // 使用最接近的数据点组
            const firstItem = closestGroup[0];
            const pointIndex = firstItem.index;
            
            if (currentView === 'monthly') {
                timeLabel = chart.data.labels[pointIndex];
            } else {
                timeLabel = `${currentMonth}（${chart.data.labels[pointIndex]}）`;
            }
            
            tooltipContent = `<div class="tooltip-header">${timeLabel}</div>`;
            
            // 计算数据点组的平均位置
            closestGroup.forEach(item => {
                const meta = chart.getDatasetMeta(item.datasetIndex);
                const dataPoint = meta.data[item.index];
                
                if (dataPoint) {
                    totalX += dataPoint.x;
                    totalY += dataPoint.y;
                    pointCount++;
                    
                    const datasetLabel = chart.data.datasets[item.datasetIndex].label;
                    const value = chart.data.datasets[item.datasetIndex].data[item.index];
                    const unit = datasetLabel === '新增用户数' ? '人' : '次';
                    
                    tooltipContent += `
                        <div class="tooltip-item">
                            <span>${datasetLabel}：</span>
                            <span class="tooltip-value">${value} ${unit}</span>
                        </div>
                    `;
                }
            });
            
            if (pointCount === 0) {
                tooltip.style.opacity = '0';
                return;
            }
            
            // 计算平均位置
            const avgX = totalX / pointCount;
            const avgY = totalY / pointCount;
            
            // 将canvas坐标转换为页面坐标
            const tooltipX = chartRect.left + avgX;
            const tooltipY = chartRect.top + avgY;
            
            // 设置tooltip内容和位置
            tooltip.innerHTML = tooltipContent;
            tooltip.style.opacity = '1';
            tooltip.style.left = tooltipX + 'px';
            tooltip.style.top = (tooltipY - 60) + 'px'; // 在平均位置上方显示
            
            // 边界检查，确保tooltip在屏幕内
            const tooltipWidth = tooltip.offsetWidth;
            const tooltipHeight = tooltip.offsetHeight;
            
            // 检查右侧边界
            if (tooltipX + tooltipWidth > window.innerWidth) {
                tooltip.style.left = (tooltipX - tooltipWidth) + 'px';
            }
            
            // 检查左侧边界
            if (tooltipX - tooltipWidth < 0) {
                tooltip.style.left = '10px';
            }
            
            // 检查上边界
            if (tooltipY - tooltipHeight - 10 < 0) {
                tooltip.style.top = (tooltipY + 20) + 'px';
            }
        }

        // 处理图表点击
        function handleChartClick(evt, elements) {
            if (!elements.length || currentView !== 'monthly') return;
            
            const pointIndex = elements[0].index;
            const month = monthlyData.labels[pointIndex];
            
            if (dailyData[month]) {
                showLoading(true);
                currentMonth = month;
                
                setTimeout(() => {
                    switchToDailyView(month);
                    showLoading(false);
                }, 500);
            }
        }

        // 切换到日度视图
        function switchToDailyView(month) {
            currentView = 'daily';
            
            const daily = dailyData[month];
            const datasetsConfig = JSON.parse(JSON.stringify(monthlyData.datasets));
            
            chart.data = {
                labels: daily.labels,
                datasets: [
                    {
                        ...datasetsConfig[0],
                        data: daily.users,
                        pointRadius: 3,
                        pointHoverRadius: 5,
                        yAxisID: 'y-left'  // 保持左侧坐标轴
                    },
                    {
                        ...datasetsConfig[1],
                        data: daily.conversations,
                        pointRadius: 3,
                        pointHoverRadius: 5,
                        yAxisID: 'y-right'  // 保持右侧坐标轴
                    }
                ]
            };
            
            // 更新图表选项以适应日度数据
            chart.options.scales.x.ticks.maxTicksLimit = 15;
            chart.options.scales.x.ticks.font.size = 11;
            
            // 调整坐标轴标题
            chart.options.scales['y-left'].title.text = '新增用户数 (人)';
            chart.options.scales['y-right'].title.text = '对话数 (次)';
            
            chart.update();
            updateViewState();
            updateStatistics(chart.data);
        }

        // 返回到月度视图
        function switchToMonthlyView() {
            currentView = 'monthly';
            currentMonth = null;
            
            // 恢复完整的月度数据
            chart.data = JSON.parse(JSON.stringify(monthlyData));
            
            // 恢复图表选项
            chart.options.scales.x.ticks.maxTicksLimit = 12;
            chart.options.scales.x.ticks.font.size = 12;
            
            // 恢复坐标轴标题
            chart.options.scales['y-left'].title.text = '新增用户数 (人)';
            chart.options.scales['y-right'].title.text = '对话数 (次)';
            
            chart.update();
            updateViewState();
            updateStatistics(monthlyData);
        }

        // 更新视图状态
        function updateViewState() {
            const monthlyViewBtn = document.getElementById('monthlyView');
            const dailyViewBtn = document.getElementById('dailyView');
            const backBtn = document.getElementById('backToMonth');
            const monthIndicator = document.getElementById('monthIndicator');
            
            if (currentView === 'monthly') {
                monthlyViewBtn.classList.add('active');
                dailyViewBtn.classList.remove('active');
                backBtn.style.display = 'none';
                monthIndicator.style.display = 'none';
                monthIndicator.textContent = '';
            } else {
                monthlyViewBtn.classList.remove('active');
                dailyViewBtn.classList.add('active');
                backBtn.style.display = 'block';
                monthIndicator.style.display = 'block';
                monthIndicator.textContent = `当前查看：${currentMonth}`;
            }
        }

        // 更新统计信息
        function updateStatistics(data) {
            const usersData = data.datasets[0].data;
            const convData = data.datasets[1].data;
            
            const totalUsers = usersData.reduce((a, b) => a + b, 0);
            const totalConversations = convData.reduce((a, b) => a + b, 0);
            const avgDailyUsers = Math.round(totalUsers / usersData.length);
            const avgDailyConversations = Math.round(totalConversations / convData.length);
            
            document.getElementById('totalUsers').textContent = totalUsers.toLocaleString();
            document.getElementById('totalConversations').textContent = totalConversations.toLocaleString();
            document.getElementById('avgDailyUsers').textContent = avgDailyUsers.toLocaleString();
            document.getElementById('avgDailyConversations').textContent = avgDailyConversations.toLocaleString();
        }

        // 显示/隐藏加载动画
        function showLoading(show) {
            document.getElementById('loading').style.display = show ? 'flex' : 'none';
        }

        // 事件监听
        document.addEventListener('DOMContentLoaded', function() {
            initChart();
            
            // 视图切换按钮
            document.getElementById('monthlyView').addEventListener('click', function() {
                if (currentView === 'daily') {
                    switchToMonthlyView();
                }
            });
            
            document.getElementById('dailyView').addEventListener('click', function() {
                if (currentView === 'monthly' && currentMonth) {
                    switchToDailyView(currentMonth);
                }
            });
            
            // 返回按钮
            document.getElementById('backToMonth').addEventListener('click', switchToMonthlyView);
            
            // 鼠标离开图表时隐藏tooltip
            document.getElementById('growthChart').addEventListener('mouseleave', function() {
                tooltip.style.opacity = '0';
            });
            
            // 窗口大小变化时重新计算tooltip位置
            window.addEventListener('resize', function() {
                tooltip.style.opacity = '0';
            });
        });
    </script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(
        html_template, data=data
    )


if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5050, debug=True)
