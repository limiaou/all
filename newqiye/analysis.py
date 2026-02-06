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

# 重新读取数据
# user_df = pd.read_excel('nep_user_202511181540.xlsx', sheet_name=0)

# 数据库连接参数
# 每日同步一次
# app_conn_params = {
#     "host": "139.224.192.213",
#     "port": "5432",
#     "dbname": "nep_app",  # 库名
#     "user": "read_only",
#     "password": "read_only2026"
# }

# app_conn_params = {
#     "host": "47.116.113.69",
#     "port": "5432",
#     "dbname": "nep_app",  # 库名
#     "user": "read_only",
#     "password": "read_only2026"
# }

app_conn_params = {
    "host": "10.220.69.89",
    "port": "5432",
    "dbname": "nep_app",  # 库名
    "user": "nep",
    "password": "Nep6yhn7ujmnepdev"
}

# 连接 nep_app 库的参数
# titan_conn_params = app_conn_params.copy()
# titan_conn_params["dbname"] = "nep_titan_old"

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

vaild_users_query = """
SELECT user_id,
       count(DISTINCT thread_id) AS dialogues_numbers
FROM usage_log
WHERE action = 'run_agent'
  AND status = 'start'
  AND thread_type IN ('chat','titan')
  GROUP BY user_id;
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

order_query = """
SELECT product_id,
       good_code,
       DATE(pay_time) as pay_date,
       COUNT(DISTINCT user_id) AS people_counts,
       COUNT(user_id) AS order_counts
FROM nep_order
WHERE pay_status ='paid'
GROUP BY product_id,
         good_code,
         DATE(pay_time)
"""

agent_count = """
SELECT 
    user_id,
    COUNT(*) AS agent_count
FROM titan_agent
WHERE status = 1 
    AND enable_flag = 1 
    AND user_id is NOT NULL
GROUP BY user_id
"""

agent_sort = """
SELECT 
    a.*,
    CASE 
        WHEN COALESCE(u.user_name, '') = '' THEN 'Unknown User'
        WHEN length(u.user_name) = 1 THEN '*'
        WHEN length(u.user_name) = 2 THEN left(u.user_name, 1) || '*' 
        ELSE
            left(u.user_name, 1) || 
            repeat('*', length(u.user_name) - 2) || 
            right(u.user_name, 1)
    END as user_name
FROM (
    SELECT 
        user_id,
        COUNT(*) AS agent_count
    FROM titan_agent
    WHERE status = 1
        AND enable_flag = 1
        AND user_id IS NOT NULL
    GROUP BY user_id
) a
LEFT JOIN nep_user u ON a.user_id = u.id
"""

mcp_count = """
SELECT 
    user_id,
    COUNT(*) AS mcp_count
FROM titan_mcp
WHERE status = 1 
    AND enable_flag = 1 
    AND user_id IS NOT NULL
GROUP BY user_id
"""

tool_count = """
SELECT 
    user_id,
    COUNT(*) AS tool_count
FROM titan_tool
WHERE status = 1 
    AND enable_flag = 1 
    AND user_id IS NOT NULL
GROUP BY user_id
"""

# 初始化数据变量
user_df = None
order_df = None
agent_df = None
agent_sort_df = None
mcp_df = None
tool_df = None
usage_log_df = None
valid_users_df = None
daily_dialogues_df = None
data = {}
creator_data = {}  
log_data = {}  
funnel_data = {}

# 缓存装饰器
# def cache_data(ttl=300):  # 5分钟缓存
#     def decorator(func):
#         cache = {'data': None, 'timestamp': 0}
        
#         @wraps(func)
#         def wrapper(*args, **kwargs):
#             current_time = time.time()
#             if cache['data'] is None or (current_time - cache['timestamp']) > ttl:
#                 cache['data'] = func(*args, **kwargs)
#                 cache['timestamp'] = current_time
#                 logger.info("数据已刷新")
#             return cache['data']
#         return wrapper
#     return decorator

app = Flask(__name__)

# @cache_data(ttl=300) 

logger = logging.getLogger(__name__)
def fetch_data():
    """从数据库获取数据"""
    global user_df, order_df, agent_df, agent_sort_df, mcp_df, tool_df, usage_log_df, valid_users_df, daily_dialogues_df
    
    try:
        print(f"正在从nep_app数据库查询数据...")
        
        with engine.connect() as connection:
            user_df = pd.read_sql(users_query, connection)
            agent_df = pd.read_sql(agent_count, connection)
            agent_sort_df = pd.read_sql(agent_sort, connection)
            mcp_df = pd.read_sql(mcp_count, connection)
            tool_df = pd.read_sql(tool_count, connection)
            order_df = pd.read_sql(order_query, connection)
            usage_log_df = pd.read_sql(user_log_query, connection)
            valid_users_df = pd.read_sql(vaild_users_query, connection)
            daily_dialogues_df = pd.read_sql(daily_dialogues_query, connection)
        print(f"成功查询到 {len(user_df)} 条用户记录。")
        print(f"成功查询到 {len(agent_df)} 条Agent记录。")
        print(f"成功查询到 {len(mcp_df)} 条MCP记录。")
        print(f"成功查询到 {len(tool_df)} 条工具记录。")
        print(f"成功查询到 {len(order_df)} 条订单记录。")
        print(f"成功查询到 {len(usage_log_df)} 条对话记录。")
        print(f"成功查询到 {len(valid_users_df)} 有效用户记录。")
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

    # 1. 用户注册时间分析
    user_df["created_date"] = user_df["created_at"].dt.date
    user_df["created_month"] = user_df["created_at"].dt.to_period("M")
    user_df["created_week"] = user_df["created_at"].dt.isocalendar().week
    user_df["created_year"] = user_df["created_at"].dt.isocalendar().year

    print("用户注册时间月分布:")
    monthly_signups = user_df["created_month"].value_counts().sort_index()
    print("按月统计:")
    print(monthly_signups)

    # 将用户注册数据对齐到自然月份序列
    aligned_signups_data = []
    for month_str in all_months:
        month_period = pd.Period(month_str, freq="M")
        if month_period in monthly_signups.index:
            aligned_signups_data.append(monthly_signups[month_period])
        else:
            aligned_signups_data.append(0)

    # 处理用户增长趋势数据
    # monthly_signups_sorted = monthly_signups.sort_index()
    # growth_labels = [
    #     period.strftime("%Y-%m") for period in monthly_signups_sorted.index
    # ]
    # growth_data = monthly_signups_sorted.values.tolist()

    # 计算本月注册人数
    current_month_signups = monthly_signups.get(current_month, 0)
    print(f"\n本月注册人数: {current_month_signups}")

    print("用户注册时间周分布:")
    weekly_signups = user_df["created_week"].value_counts().sort_index()
    print("按周统计:")
    print(weekly_signups)

    # 计算本周注册人数
    current_week = pd.Timestamp.now().isocalendar().week
    current_year = pd.Timestamp.now().year
    
    # 计算本周注册人数
    current_week_mask = (user_df["created_week"] == current_week) & \
                        (user_df["created_year"] == current_year)
    current_week_signups = user_df[current_week_mask].shape[0]
    print(f"\n本周注册人数: {current_week_signups}")

    # 计算上周注册人数
    last_week = current_week - 1 if current_week > 1 else 52  # 处理跨年情况
    last_year = current_year if current_week > 1 else current_year - 1
    
    last_week_mask = (user_df["created_week"] == last_week) & \
                     (user_df["created_year"] == last_year)
    last_week_signups = user_df[last_week_mask].shape[0]
    print(f"\n上周注册人数: {last_week_signups}")

    total_users = len(user_df)
    print(f"总用户：{total_users}")
    # 有效用户
    valid_users_count = len(valid_users_df)
    print(f"有效用户：{valid_users_count}")
    
    # 计算有效用户占比
    valid_user_ratio = round(valid_users_count / total_users * 100, 1) if total_users > 0 else 0
    print(f"有效用户占比: {valid_user_ratio}%")

    # 转换日期格式
    daily_dialogues_df['created_date'] = pd.to_datetime(daily_dialogues_df['created_date'])
    # 按月份汇总对话数
    daily_dialogues_df['month'] = daily_dialogues_df['created_date'].dt.to_period('M')
    monthly_dialogues = daily_dialogues_df.groupby('month')['dialogues_numbers'].sum().sort_index()

    # 确保月份索引与用户增长数据的月份对齐
    # monthly_dialogues_index = [period.strftime("%Y-%m") for period in monthly_dialogues.index]
    # monthly_dialogues_data = monthly_dialogues.values.tolist()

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
    
    # 计算订单数据
    total_orders = order_df["order_counts"].sum() if not order_df.empty else 0
    print(f"总订单：{total_orders}")
    
    order_df["pay_date"] = pd.to_datetime(order_df["pay_date"])
    order_df["pay_month"] = order_df["pay_date"].dt.to_period("M")
    print("订单时间分布:")
    monthly_orders = order_df["pay_month"].value_counts().sort_index()
    print("按月统计:")
    print(monthly_orders)

    # 本月订单数据
    current_month_mask = pd.to_datetime(order_df['pay_date']).dt.to_period('M') == current_month
    current_month_orders_count = order_df.loc[current_month_mask, "order_counts"].sum()
    current_month_people_count = order_df.loc[current_month_mask, "people_counts"].sum()
    print(f"\n本月订单数: {current_month_orders_count}")
    print(f"\n本月下单人数: {current_month_people_count}")

    # 用户名设置情况
    username_set = user_df["user_name"].notna().sum()
    username_not_set = user_df["user_name"].isna().sum()
    username_percentage = round(username_set / total_users * 100, 1)
    print(f"\n用户名设置情况:")
    print(f"已设置用户名: {username_set} ({username_set/total_users*100:.1f}%)")
    print(f"未设置用户名: {username_not_set} ({username_not_set/total_users*100:.1f}%)")
    
    # 用户漏斗数据（总-有效-Agent-工具）
    tool_user_count = len(tool_df) if tool_df is not None else 0
    agent_user_count = len(agent_df) if agent_df is not None else 0
    mcp_user_count = len(mcp_df) if mcp_df is not None else 0

    # 初始化对话数据变量，防止未定义错误
    user_names = []
    created_dates = []
    dialogues_nums = []
    dialogues_freqs = []
    today_dialogues_count = 0  # 默认值

    # usage_log对话数
    if usage_log_df is not None and not usage_log_df.empty:
        # 将数据转换为DataFrame以便排序
        temp_df = usage_log_df.copy()
        
        # 按对话数量降序排序
        temp_df = temp_df.sort_values(by='created_date', ascending=False)
        user_names = temp_df['user_name'].tolist()
        created_dates = temp_df['created_date'].astype(str).tolist()
        dialogues_nums = temp_df['dialogues_numbers'].tolist()
        dialogues_freqs = temp_df['dialogues_frequency'].tolist()

        today = pd.Timestamp.now().date()
        today_data = usage_log_df[usage_log_df['created_date'] == today]
        if not today_data.empty:
            today_dialogues_count = today_data['dialogues_numbers'].sum()
        else:
            print(f"今天({today})没有对话数据")

    # 4. 数据完整性分析
    completeness = {}
    for col in user_df.columns:
        non_null_count = user_df[col].notna().sum()
        completeness[col] = {
            "count": non_null_count,
            "percentage": (non_null_count / total_users) * 100,
        }

    print(f"\n关键字段完整性分析:")
    key_fields = [
        "id",
        "mobile_number",
        "user_name",
        "user_email",
    ]
    for field in key_fields:
        print(
            f"{field}: {completeness[field]['count']}/{total_users} ({completeness[field]['percentage']:.1f}%)"
        )

    # 处理创作者数据
    if not agent_sort_df.empty:
        result_df = agent_sort_df.sort_values(by="agent_count", ascending=False)
        creator_data.update({
            "labels": result_df["user_name"].fillna("Unknown").tolist(),
            "data": result_df["agent_count"].tolist(),
        })

    # 数据封装
    data = {
        "total_users": total_users,
        "valid_users": valid_users_count,
        "valid_user_ratio": valid_user_ratio,
        "username_set": int(username_set),
        "username_percentage": username_percentage,
        "generated_time": datetime.now().strftime("%Y/%m/%d"),
        "growth_labels": all_months,  # 自然月份
        "growth_data": [int(x) for x in aligned_signups_data],  # 注册数据
        "monthly_dialogues_data" : [int(x) for x in aligned_dialogues_data],         # 对话数据
        "current_week_signups": int(current_week_signups),  # 本周注册人数
        "last_week_signups": int(last_week_signups),  # 上周注册人数
        "current_month_signups": int(current_month_signups),  # 本月注册人数
        "current_month_orders_count": int(current_month_orders_count),
        "current_month_people_count": int(current_month_people_count),
        "total_orders": int(total_orders),
        "today_dialogues_frequency": int(today_dialogues_count),
        "tool_user_count": tool_user_count,      # 创建工具的人数
        "agent_user_count": agent_user_count,    # 创建代理的人数
        "mcp_user_count": mcp_user_count         # 创建MCP的人数
    }
    # 创建漏斗图数据
    funnel_data = {
        "labels": ["总用户", "进行对话用户", "创建Agent用户", "使用工具用户"],
        "data": [
            total_users,
            valid_users_count,
            agent_user_count,
            tool_user_count
        ],
        "colors": ['rgba(66, 133, 244, 0.7)', 'rgba(219, 68, 55, 0.7)', 'rgba(244, 180, 0, 0.7)', 'rgba(15, 157, 88, 0.7)'],
        "conversion_rates": [
            '100%',
            f'{(valid_users_count/total_users*100):.1f}%' if total_users > 0 else '0%',
            f'{(agent_user_count/valid_users_count*100):.1f}%' if valid_users_count > 0 else '0%',
            f'{(tool_user_count/agent_user_count*100):.1f}%' if agent_user_count > 0 else '0%'
        ] if total_users > 0 else ['0%', '0%', '0%', '0%']
    }

    log_data = {
        "user_name": user_names,
        "created_date": created_dates,
        "dialogues_numbers": dialogues_nums,
        "dialogues_frequency": dialogues_freqs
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
    <title>新启业用户数据分析报告</title>
    <!-- 引入Tailwind CSS -->
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.8/dist/chart.umd.min.js"></script>
    <!-- 引入html-to-image 插件 -->
    <script src="https://cdn.bootcdn.net/ajax/libs/html-to-image/1.11.13/html-to-image.js"></script>
    <!-- 引入漏斗图插件 -->
    <script src="https://d3js.org/d3.v7.min.js"></script>
    <!-- 引入html2canvas和jspdf -->
    <script src="https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js"></script>
    <!-- 引入Font Awesome -->
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.7.2/css/all.min.css" rel="stylesheet">
    <!-- 配置Tailwind自定义颜色 -->
    <script>
        tailwind.config = {
            theme: {
                extend: {
                    colors: {
                        primary: '#165DFF',
                        wechat: '#07C160',
                        username: '#9333EA',
                        interval: '#FF7D00',
                    },
                    fontFamily: {
                        sans: ['Inter', 'system-ui', 'sans-serif'],
                    },
                }
            }
        }
    </script>
    
    <!-- 自定义工具类 -->
    <style type="text/tailwindcss">
        @layer utilities {
            .card-shadow {
                box-shadow: 0 4px 20px rgba(0, 0, 0, 0.08);
            }
            .card-hover {
                transition: transform 0.3s ease, box-shadow 0.3s ease;
            }
            .card-hover:hover {
                transform: translateY(-5px);
                box-shadow: 0 8px 30px rgba(0, 0, 0, 0.12);
            }
            .chart-container {
                position: relative;
                height: 256px;
            }
            .chart-card {
                width: 100%;
                background: white;
                border-radius: 12px;
                box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
                overflow: hidden;
                border: 1px solid #e5e7eb;
            }
            
            .chart-header {
                padding: 12px 16px;
                display: flex;
                align-items: center;
            }
            
            .chart-title {
                font-size: 1.25rem; /* 与“用户增长趋势”标题一致 */
                font-weight: 700;
                color: #1f2937;
                display: flex;
                align-items: center;
                gap: 8px;
            }           
            
            .chart-container {
                padding: 0 16px 12px;
            }
            
            .chart-viewport {
                border: 1px solid #e5e7eb;
                border-radius: 10px;
                background: #fff;
                overflow: hidden;
            }
            .chart-axis {
                display: grid;
                grid-template-columns: 110px 1fr;
                padding: 6px 12px;
                background: #f8fafc;
                font-size: 11px;
                font-weight: 600;
                color: #475569;
                border-bottom: 1px solid #e5e7eb;
            }
            .chart-scroll-container {
                max-height: 256px; /* 约等于10条数据的高度 */
                overflow-y: auto;
                padding: 4px 0;
                scrollbar-width: thin;
            }
            .chart-scroll-container::-webkit-scrollbar {
                width: 6px;
            }
            
            .chart-scroll-container::-webkit-scrollbar-thumb {
                background-color: rgba(15, 23, 42, 0.2);
                border-radius: 999px;
            }
            
            .creator-row {
                display: grid;
                grid-template-columns: 100px 1fr;
                align-items: center;
                padding: 3px 12px;
            }
            
            .creator-row:nth-child(odd) {
                background: #fdfdfd;
            }
            
            .creator-name {
                color: #1f2937;
                display: flex;
                align-items: center;
                gap: 4px;
                font-size: 11px;
            }
            
            .ranking-badge {
                width: 18px;
                height: 18px;
                border-radius: 6px;
                font-size: 10px;
                display: flex;
                align-items: center;
                justify-content: center;
                font-weight: 700;
                color: #fff;
                background: #cbd5f5;
            }
            
            .ranking-badge.top-1 { background: #f97316; }
            .ranking-badge.top-2 { background: #fb923c; }
            .ranking-badge.top-3 { background: #fdba74; }
            
            .bar-wrapper {
                position: relative;
                background: #f8fafc;
                border-radius: 999px;
                height: 14px;
                overflow: hidden;
                display: flex;             /* 🔑 核心 */
                align-items: center;       /* 🔑 垂直居中 */
            }
            
            .bar {
                position: absolute;
                left: 0;
                top: 0;
                bottom: 0;
                border-radius: 999px;
                background-image: linear-gradient(90deg, #3b82f6, #2563eb);
                transition: width 0.6s ease;
            }
            
            .bar-value {
                position: relative;        /* 🔑 不再 absolute */
                margin-left: auto;         /* 靠右 */
                margin-right: 8px;

                font-size: 11px;
                font-weight: 600;
                color: #0f172a;
                white-space: nowrap;
                z-index: 1;      
            }
            .chart-footer {
                padding: 10px 16px;
                background: #f8fafc;
                border-top: 1px solid #f0f2f5;
                font-size: 8px;
                color: #64748b;
            }

            .glass-card {
                background: rgba(255, 255, 255, 0.9);
                backdrop-filter: blur(10px);
                border: 1px solid rgba(255, 255, 255, 0.2);
            }
            .funnel-stage {
                transition: all 0.3s ease;
            }
            .funnel-stage:hover {
                transform: translateY(-2px);
                box-shadow: 0 4px 20px rgba(0, 0, 0, 0.1);
            }
            .stat-card {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
            }
            .funnel-container {
                position: relative;
                height: 256px;
                width: 100%;
            }
            .tooltip {
                position: absolute;
                padding: 10px 15px;
                background: rgba(0, 0, 0, 0.8);
                color: white;
                border-radius: 6px;
                font-size: 12px;
                pointer-events: none;
                opacity: 0;
                transition: opacity 0.3s;
                z-index: 100;
                max-width: 250px;
            }
            .loading-overlay {
                position: absolute;
                top: 0;
                left: 0;
                right: 0;
                bottom: 0;
                background: rgba(255, 255, 255, 0.9);
                display: flex;
                flex-direction: column;
                align-items: center;
                justify-content: center;
                z-index: 10;
            }
            .loading-spinner {
                width: 40px;
                height: 40px;
                border: 3px solid #f3f3f3;
                border-top: 3px solid #3b82f6;
                border-radius: 50%;
                animation: spin 1s linear infinite;
            }
            @keyframes spin {
                0% { transform: rotate(0deg); }
                100% { transform: rotate(360deg); }
            }

            /* 表格样式优化 */
            .table-container {
                width: 100%;
                max-height: 650px;
                overflow-y: auto;
                border-radius: 0.5rem;
                border: 1px solid #e5e7eb;
            }
            
            .table-container table {
                width: 100%;
                min-width: 100%;
                table-layout: fixed;
            }
            
            .table-container th,
            .table-container td {
                padding: 0.75rem 1rem;
                text-align: left;
                vertical-align: middle;
                border-bottom: 1px solid #e5e7eb;
            }
            
            .table-container th {
                background-color: #f9fafb;
                font-weight: 600;
                font-size: 0.875rem;
                color: #374151;
                position: sticky;
                top: 0;
                z-index: 10;
            }
            
            .table-container td {
                font-size: 0.875rem;
                color: #4b5563;
            }
            
            .table-container tr:nth-child(even) {
                background-color: #f9fafb;
            }
            
            .table-container tr:hover {
                background-color: #f3f4f6;
            }
            
            /* 自定义滚动条 */
            .table-container::-webkit-scrollbar {
                width: 8px;
            }
            
            .table-container::-webkit-scrollbar-track {
                background: #f1f5f9;
                border-radius: 4px;
            }
            
            .table-container::-webkit-scrollbar-thumb {
                background: #cbd5e1;
                border-radius: 4px;
            }
            
            .table-container::-webkit-scrollbar-thumb:hover {
                background: #94a3b8;
            }

        }
    </style>
</head>
<body class="bg-gray-50 min-h-screen">
    <div id="funnelTooltip" class="tooltip"></div>
    <div class="container mx-auto px-4 py-8 max-w-5xl">
        <!-- 标题区域 -->
        <div class="flex flex-col md:flex-row justify-between items-start md:items-center mb-5">
            <div>
                <div class="flex items-center">
                    <div class="w-10 h-10 rounded-lg bg-primary flex items-center justify-center text-white mr-3">
                        <i class="fa fa-line-chart text-xl"></i>
                    </div>
                    <h1 class="text-[clamp(1.5rem,3vw,2.5rem)] font-bold text-gray-800">新启业用户数据分析报告</h1>
                </div>
                <p class="text-gray-500 mt-1 ml-13">深度洞察用户行为与数据质量(刷新获取最新数据)</p>
            </div>
            <div class="mt-4 md:mt-0 text-right">
                <p class="text-gray-600 font-medium">生成时间<br>{{ data.generated_time }}</p>
                <!-- 导出按钮 -->
                <div class="flex space-x-2 mt-2">
                    <button onclick="exportToImage()" class="bg-blue-500 hover:bg-blue-600 text-white px-3 py-1.5 rounded-md flex items-center text-sm">
                        <i class="fas fa-image mr-2"></i> 导出为图片
                    </button>
                    <button onclick="exportToPDF()" class="bg-red-500 hover:bg-red-600 text-white px-3 py-1.5 rounded-md flex items-center text-sm">
                        <i class="fas fa-file-pdf mr-2"></i> 导出为PDF
                    </button>
                </div>
            </div>
        </div>
        
        <!-- 数据卡片区域 -->
        <section class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3 mt-5">
            <!-- 有效用户占比卡片 -->
            <div class="bg-white rounded-xl shadow-lg p-5 border border-gray-100 hover:shadow-xl transition-shadow duration-300">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-sm font-medium text-gray-600 mb-1">有效用户占比
                            <span class="relative group inline-block ml-1">
                                <i class="fas fa-info-circle text-gray-400 text-xs cursor-pointer"></i>
                                <span class="absolute left-full top-1/2 transform -translate-y-1/2 ml-2 w-48 px-3 py-2 text-xs text-white bg-black bg-opacity-80 rounded-md opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-opacity duration-200 z-10">
                                    有效用户指有过实际操作行为的用户，包括进行对话、创建Agent或使用工具
                                </span>
                            </span>
                        </p>
                        <div class="flex items-baseline">
                            <p class="text-2xl font-bold text-primary mr-3" id="validUsers">{{ data.valid_users }}/{{ data.total_users }}</p>
                            <div class="flex items-center">
                                <span class="text-l font-bold text-gray-700 mr-2" id="validUserPercentageValue">{{ "{:.1f}".format(data.valid_user_ratio) }}%</span>
                            </div>
                        </div>
                    </div>
                    <div class="w-12 h-12 bg-blue-100 rounded-lg flex items-center justify-center">
                        <i class="fas fa-users text-blue-600 text-xl"></i>
                    </div>
                </div>
            </div>

            <!-- 上周注册卡片 -->
            <div class="bg-white rounded-xl shadow-lg p-5 border border-gray-100 hover:shadow-xl transition-shadow duration-300">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-sm font-medium text-gray-600 mb-1">上周新注册</p>
                        <p class="text-3xl font-bold text-purple-600" id="avgMonthly">{{ data.last_week_signups }}</p>
                    </div>
                    <div class="w-12 h-12 bg-purple-100 rounded-lg flex items-center justify-center">
                        <i class="fa fa-user-circle text-username text-xl"></i>
                    </div>
                </div>
            </div>

            <!-- 订单数卡片 -->
            <div class="bg-white rounded-xl shadow-lg p-5 border border-gray-100 hover:shadow-xl transition-shadow duration-300">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-sm font-medium text-gray-600 mb-1">社区引流</p>
                        <p class="text-xs text-gray-700">暂无数据，社区和新启业进行打通后上线</p>
                        <!-- <p class="text-3xl font-bold text-wechat"><span id="orderCount">{{ data.total_orders }}</span></p> -->
                    </div>
                    <div class="w-12 h-12 bg-green-100 rounded-lg flex items-center justify-center">
                        <i class="fas fa-shopping-cart text-green-600 text-xl"></i>
                    </div>
                </div>
            </div>
            <!-- 今天对话数卡片 -->
            <div class="bg-white rounded-xl shadow-lg p-5 border border-gray-100 hover:shadow-xl transition-shadow duration-300">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-sm font-medium text-gray-600 mb-1">今天对话数</p>
                        <p class="text-xs text-gray-700">暂无数据，待3.1版本上线恢复</p>
                        <!-- <p class="text-3xl font-bold text-interval" id="deleteRate">{{ data.today_dialogues_frequency }}</p> -->
                    </div>
                    <div class="w-12 h-12 bg-red-100 rounded-lg flex items-center justify-center">
                        <i class="fas fa-user-times text-interval text-xl"></i>
                    </div>
                </div>
            </div>
        </section>
        <section class="grid grid-cols-1 lg:grid-cols-2 gap-8  mt-6">
            <!-- 创作者排行图 -->
            <div class="chart-card">
                <div class="chart-header">
                    <h1 class="chart-title">
                        <i class="fas fa-ranking-star text-yellow-600"></i>
                        创作者排行
                    </h1>
                </div>
                
                <div class="chart-container">
                    <div class="chart-viewport">
                        <div class="chart-axis">
                        <span>创作者</span>
                        <span>作品数量</span>
                        </div>
                        <div class="chart-scroll-container" id="creatorList">
                        <!-- 行数据由 JavaScript 渲染 -->
                        </div>
                    </div>
                </div>
                
                <div class="chart-footer">
                    <p><i class="fas fa-info-circle"></i> 数据说明：基于titan_agent作品数量统计，显示全部创作者</p>
                </div>
            </div>

            <!-- 漏斗图 -->
            <div class="funnel-card">
                <div class="glass-card rounded-xl shadow-lg p-6">
                    <div class="flex items-center justify-between mb-1">
                        <h2 class="text-xl font-semibold text-gray-800">转化漏斗图</h2>
                    </div>
                    <div class="funnel-container">
                        <div id="chartLoading" class="loading-overlay">
                            <div class="loading-spinner"></div>
                            <p class="mt-3 text-gray-600">图表加载中...</p>
                        </div>
                        <div id="funnelChart"></div>
                    </div>
                    <div class="chart-footer">
                        <p><i class="fas fa-info-circle"></i>
                        数据说明：用户从注册 → 进行对话 → 创建 Agent → 使用工具的转化路径</p>
                    </div>
                </div>
            
        </section>
        <section class="mt-8">
        <!-- 用户增长趋势图 -->
            <div class="bg-white rounded-xl shadow-lg p-6 border border-gray-100">
                <div class="flex items-center mb-4">
                    <i class="fas fa-chart-line text-blue-600 text-xl mr-3"></i>
                    <h2 class="text-xl font-bold text-gray-900">用户增长趋势</h2>
                </div>
                <div class="relative h-64">
                    <canvas id="growthChart"></canvas>
                </div>
            </div>
        </section>
        <!-- 产品使用情况图 -->
        <section class="mt-8">
            <div class="bg-white rounded-xl shadow-lg p-6 border border-gray-100">
                <div class="flex items-center mb-4">
                    <i class="fas fa-table text-indigo-600 text-xl mr-3"></i>
                    <h2 class="text-xl font-bold text-gray-900">产品使用情况</h2>
                    <span class="ml-4 text-sm text-gray-600">(数据截至2026.1.9，待3.1上线恢复)</span>
                </div>
                
                <div class="table-container">
                    <table>
                        <thead>
                            <tr>
                                <th class="w-1/6">用户名</th>
                                <th class="w-1/5">日期</th>
                                <th class="w-1/5">对话数量</th>
                                <th class="w-1/5">对话频率</th>
                            </tr>
                        </thead>
                        <tbody id="usageLogTable">
                            <!-- 表格数据将通过JavaScript动态生成 -->
                        </tbody>
                    </table>
                </div>
                
                <div class="mt-4 text-sm text-gray-500">
                    <i class="fas fa-info-circle mr-1"></i>
                    数据说明：基于每日用户对话记录统计，按对话数量降序排列
                </div>
            </div>
        </section>
    </div>
    
    <!-- 简单的动画效果脚本 -->
    <script>
        // 数据变量
        const funnelData = {
            labels: {{ funnel_data.labels|tojson }},
            data: {{ funnel_data.data|tojson }},
            colors: {{ funnel_data.colors|tojson }},
            conversionRates: {{ funnel_data.conversion_rates|tojson }}
        };

        // 创作者排行
        const creatorData = {
            labels: {{ creator_data.labels|tojson }}, 
            data: {{ creator_data.data|tojson }}       
        };

        // 产品使用情况表格数据
        const user_name = {{ user_name|tojson }};
        const created_date = {{ created_date|tojson }};
        const dialogues_numbers = {{ dialogues_numbers|tojson }};
        const dialogues_frequency = {{ dialogues_frequency|tojson }};

        // 导出为图片功能
        async function exportToImage() {
            const exportBtn = document.querySelector('button[onclick="exportToImage()"]');
            const originalText = exportBtn.innerHTML;
            const element = document.querySelector('.container');
            exportBtn.innerHTML = '<i class="fas fa-spinner fa-spin mr-2"></i> 导出中...';
            exportBtn.disabled = true;

            try {
                // 隐藏导出按钮
                document.querySelector('.flex.space-x-2.mt-2').style.visibility = 'hidden';

                // 处理 margin
                const originalMargin = element.style.margin;
                element.style.margin = '0';

                // 等待所有图表渲染完成
                await new Promise(resolve => setTimeout(resolve, 1000));
        
                // 使用html-to-image生成图片
                
                const dataUrl = await htmlToImage.toPng(element, {
                    backgroundColor: '#ffffff',
                    quality: 0.95,
                    pixelRatio: 2
                });

                // 创建下载链接
                const link = document.createElement('a');
                link.download = `新启业用户数据分析报告_${new Date().toISOString().slice(0, 10)}.png`;
                link.href = dataUrl;
                link.click();

                // 恢复导出按钮
                document.querySelector('.flex.space-x-2.mt-2').style.visibility = 'visible';
                exportBtn.innerHTML = originalText;
                exportBtn.disabled = false;
                
                alert('图片导出成功！');
                element.style.margin = originalMargin;
            } catch (error) {
                console.error('导出图片失败:', error);
                alert('导出图片失败，请重试');
            } 
        }


        <!-- 修改导出为PDF功能 -->
        async function exportToPDF() {
            const { jsPDF } = window.jspdf;

            const exportBtn = document.querySelector('button[onclick="exportToPDF()"]');
            const originalText = exportBtn.innerHTML;
            const actionBar = document.querySelector('.flex.space-x-2.mt-2');
            const element = document.querySelector('.container');

            exportBtn.innerHTML = '<i class="fas fa-spinner fa-spin mr-2"></i> 导出中...';
            exportBtn.disabled = true;

            try {
                actionBar.style.visibility = 'hidden';
                document.body.classList.add('exporting');

                /* ===== 2. 去掉 container margin ===== */
                const originalMargin = element.style.margin;
                element.style.margin = '0';

                await new Promise(r => requestAnimationFrame(r));

                const dataUrl = await htmlToImage.toPng(element, {
                    backgroundColor: '#ffffff',
                    pixelRatio: 2
                });

                /* ===== 5. 读取图片真实尺寸 ===== */
                const img = new Image();
                img.src = dataUrl;

                await new Promise(resolve => {
                    img.onload = resolve;
                });

                const pdfWidth = img.width;
                const pdfHeight = img.height;

                /* ===== 6. 创建「内容尺寸 PDF」 ===== */
                const pdf = new jsPDF({
                    orientation: pdfWidth > pdfHeight ? 'l' : 'p',
                    unit: 'px',
                    format: [pdfWidth, pdfHeight]
                });

                pdf.addImage(dataUrl, 'PNG', 0, 0, pdfWidth, pdfHeight);

                /* ===== 6. 保存 ===== */
                pdf.save(`新启业用户数据分析报告_${new Date().toISOString().slice(0, 10)}.pdf`);

                alert('PDF 导出成功！');
                
                /* ===== 7. 恢复样式 ===== */
                element.style.margin = originalMargin;

            } catch (error) {
                console.error('导出 PDF 失败:', error);
                alert('导出 PDF 失败，请重试');
            } 
        }

        
        // 创作者排行的动画
        function renderCreatorRanking() {
            const list = document.getElementById('creatorList');
            if (!list) return;

            const labels = creatorData.labels || [];
            const values = creatorData.data || [];
            if (labels.length !== values.length) {
                list.innerHTML = '<div style="padding: 16px; color: #dc2626; font-weight: 600;">数据长度不一致，请检查！</div>';
                return;
            }

            const maxValue = Math.max(...values, 1);
            list.innerHTML = '';

            labels.forEach((label, index) => {
                const value = values[index] ?? 0;

                const row = document.createElement('div');
                row.className = 'creator-row';

                const nameCell = document.createElement('div');
                nameCell.className = 'creator-name';

                const badge = document.createElement('span');
                badge.className = 'ranking-badge';
                badge.textContent = index + 1;
                if (index === 0) badge.classList.add('top-1');
                if (index === 1) badge.classList.add('top-2');
                if (index === 2) badge.classList.add('top-3');

                const nameText = document.createElement('span');
                nameText.textContent = label;

                nameCell.appendChild(badge);
                nameCell.appendChild(nameText);

                const barWrapper = document.createElement('div');
                barWrapper.className = 'bar-wrapper';

                const bar = document.createElement('div');
                bar.className = 'bar';
                const percent = Math.max((value / maxValue) * 100, 3);
                bar.style.width = '0%';

                const valueTag = document.createElement('span');
                valueTag.className = 'bar-value';
                valueTag.textContent = value;

                barWrapper.appendChild(bar);
                barWrapper.appendChild(valueTag);

                row.appendChild(nameCell);
                row.appendChild(barWrapper);

                list.appendChild(row);

                requestAnimationFrame(() => {
                    requestAnimationFrame(() => {
                        bar.style.width = `${percent}%`;
                    });
                });
            });

            if (labels.length <= 10) {
                list.style.maxHeight = 'unset';
            } else {
                list.style.maxHeight = '200px';
            }
        }
        
        // 渲染产品使用情况表格
        function renderUsageLogTable() {
            const tableBody = document.getElementById('usageLogTable');
            if (!tableBody) return;

            // 检查数据完整性
            if (!user_name || !created_date || !dialogues_numbers || !dialogues_frequency) {
                tableBody.innerHTML = `
                    <tr>
                        <td colspan="4" class="px-6 py-4 text-center text-gray-500">
                            暂无数据可用
                        </td>
                    </tr>
                `;
                return;
            }

            // 清空表格
            tableBody.innerHTML = '';

            // 渲染表格数据
            user_name.forEach((name, index) => {
                const row = document.createElement('tr');
                row.className = index % 2 === 0 ? 'bg-white' : 'bg-gray-50';
                row.style.opacity = '0';
                row.style.transform = 'translateY(10px)';
                row.style.transition = 'opacity 0.3s ease, transform 0.3s ease';

                // 格式化日期（去除时间部分），如果没有则显示'未知日期'
                let dateStr = created_date && created_date[index] ? created_date[index] : '';
                if (dateStr) {
                    try {
                        // 只取日期部分，不要时间
                        dateStr = dateStr.split(' ')[0];
                        // 格式化为 YYYY-MM-DD（只要有 - 符号）
                        if (dateStr.includes('-')) {
                            dateStr = dateStr.substring(0, 10);
                        }
                    } catch (e) {
                        console.warn('日期格式化错误:', e);
                        dateStr = '';
                    }
                }
                if (!dateStr) {
                    dateStr = '未知日期';
                }

                row.innerHTML = `
                    <td class="truncate" title="${name || '未知用户'}">
                        ${name || '未知用户'}
                    </td>
                    <td>${dateStr}</td>
                    <td class="font-semibold text-blue-600">${dialogues_numbers[index] || 0}</td>
                    <td class="font-semibold text-green-600">${dialogues_frequency[index] || 0}</td>
                `;

                tableBody.appendChild(row);

                // 添加渐入动画
                setTimeout(() => {
                    row.style.opacity = '1';
                    row.style.transform = 'translateY(0)';
                }, 50 * index);
            });
        }

        function initGrowthChart(){
            // 初始化用户增长趋势图
            const growthCtx = document.getElementById('growthChart').getContext('2d');
            // 修改用户增长趋势图配置
            new Chart(growthCtx, {
                type: 'line',
                data: {
                    labels: {{ data.growth_labels|tojson }},
                    datasets: [
                        {
                            label: '新增用户数',
                            data: {{ data.growth_data|tojson }},
                            backgroundColor: 'rgba(59, 130, 246, 0.1)',
                            borderColor: 'rgba(59, 130, 246, 1)',
                            borderWidth: 2,
                            tension: 0.3,
                            fill: true,
                            pointBackgroundColor: 'rgba(59, 130, 246, 1)',
                            pointRadius: 4,
                            pointHoverRadius: 6,
                            yAxisID: 'y'  // 使用左侧Y轴
                        },
                        {
                            label: '月度对话数',
                            data: {{ data.monthly_dialogues_data|tojson }},
                            backgroundColor: 'rgba(16, 185, 129, 0.1)',
                            borderColor: 'rgba(16, 185, 129, 1)',
                            borderWidth: 2,
                            tension: 0.3,
                            fill: false,
                            pointBackgroundColor: 'rgba(16, 185, 129, 1)',
                            pointRadius: 4,
                            pointHoverRadius: 6,
                            borderDash: [5, 5],  // 虚线样式
                            yAxisID: 'y1'  // 使用右侧Y轴
                        }
                    ]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            position: 'top',
                            labels: {
                                font: { size: 11 },
                                usePointStyle: true
                            }
                        },
                        tooltip: {
                            mode: 'index',
                            intersect: false,
                            callbacks: {
                                label: function(context) {
                                    let label = context.dataset.label || '';
                                    if (label) {
                                        label += ': ';
                                    }
                                    if (context.parsed.y !== null) {
                                        label += context.parsed.y.toLocaleString();
                                        if (context.dataset.label === '新增用户数') {
                                            label += '人';
                                        } else if (context.dataset.label === '月度对话数') {
                                            label += '次';
                                        }
                                    }
                                    return label;
                                }
                            }
                        }
                    },
                    scales: {
                        x: {
                            title: {
                                display: true,
                                text: '月份',
                                font: { size: 12 }
                            },
                            ticks: {
                                font: { size: 10 }
                            }
                        },
                        y: {
                            beginAtZero: true,
                            title: {
                                display: true,
                                text: '新增用户数',
                                font: { size: 12 }
                            },
                            ticks: {
                                precision: 0,
                                font: { size: 10 }
                            },
                            position: 'left'
                        },
                        y1: {
                            beginAtZero: true,
                            title: {
                                display: true,
                                text: '对话数',
                                font: { size: 12 }
                            },
                            ticks: {
                                precision: 0,
                                font: { size: 10 }
                            },
                            position: 'right',
                            grid: {
                                drawOnChartArea: false  // 避免右侧网格线与左侧重叠
                            }
                        }
                    },
                    animation: {
                        duration: 2000,
                        easing: 'easeOutQuart'
                    }
                }
            });
        }

        // 初始化专业漏斗图
        function initProfessionalFunnel() {
            const container = d3.select('#funnelChart');
            const loadingElement = document.getElementById('chartLoading');
            
            // 初始化工具提示
            const tooltip = d3.select("#funnelTooltip");

            if (container.empty()) {
                console.error('未找到漏斗图容器');
                return;
            }
            
            // 检查D3.js是否可用
            if (typeof d3 === 'undefined') {
                console.error('D3.js 未正确加载');
                if (loadingElement) {
                    loadingElement.innerHTML = `
                        <div class="text-center text-red-600">
                            <i class="fas fa-exclamation-triangle text-3xl mb-4"></i>
                            <p>D3.js 加载失败</p>
                            <p class="text-sm mt-2">请检查网络连接后刷新页面</p>
                        </div>
                    `;
                }
                return;
            }
            
            // 清空容器
            container.html('');
            
            // 设置图表尺寸
            const containerWidth = container.node().clientWidth;
            const containerHeight = 250;
            const margin = { top: 10, right: 100, bottom: 40, left: 100 };
            const width = containerWidth - margin.left - margin.right;
            const height = containerHeight - margin.top - margin.bottom;
            
            // 创建SVG
            const svg = container.append('svg')
                .attr('width', containerWidth)
                .attr('height', containerHeight)
                .append('g')
                .attr('transform', `translate(${margin.left},${margin.top})`);
            
            // 计算最大值
            const maxValue = d3.max(funnelData.data);
            
            // 计算漏斗形状
            const funnelWidth = width * 0.7;
            const segmentHeight = (height-margin.bottom) / (funnelData.data.length - 1);
            
            // 创建漏斗路径
            funnelData.data.forEach((value, i) => {
                const segmentWidth = (value / maxValue) * funnelWidth;
                const x = (width - segmentWidth) / 2;
                const y = i * segmentHeight;
                
                // 如果这不是最后一个段，我们需要连接点
                if (i < funnelData.data.length - 1) {
                    const nextValue = funnelData.data[i + 1];
                    const nextSegmentWidth = (nextValue / maxValue) * funnelWidth;
                    const nextX = (width - nextSegmentWidth) / 2;
                    
                    // 创建梯形路径
                    const path = d3.path();
                    path.moveTo(x, y);
                    path.lineTo(x + segmentWidth, y);
                    path.lineTo(nextX + nextSegmentWidth, y + segmentHeight);
                    path.lineTo(nextX, y + segmentHeight);
                    path.closePath();
                    
                    // 添加漏斗段
                    const segment = svg.append('path')
                        .attr('d', path.toString())
                        .attr('fill', funnelData.colors[i])
                        .attr('stroke', '#fff')
                        .attr('stroke-width', 2)
                        .attr('opacity', 0.8)
                        .on('mouseover', function(event) {
                            // 高亮效果
                            d3.select(this)
                                .transition()
                                .duration(200)
                                .attr('opacity', 1)
                                .attr('stroke-width', 3);
                            
                            // 显示工具提示
                            const mouseX = event.pageX;
                            const mouseY = event.pageY;
                            
                            tooltip.style('opacity', 1)
                                .style('left', (mouseX + 10) + 'px')
                                .style('top', (mouseY - 10) + 'px')
                                .html(`
                                    <div class="font-semibold mb-1">${funnelData.labels[i]}</div>
                                    <div>用户数量: <span class="font-semibold">${value.toLocaleString()}</span></div>
                                    <div>转化率: <span class="font-semibold">${funnelData.conversionRates[i]}</span></div>
                                    ${i < funnelData.data.length - 1 ? 
                                        `<div>流失数量: <span class="font-semibold text-red-600">${(value - funnelData.data[i+1]).toLocaleString()}</span></div>` : 
                                        ''}
                                `);
                        })
                        .on('mouseout', function() {
                            // 恢复正常效果
                            d3.select(this)
                                .transition()
                                .duration(200)
                                .attr('opacity', 0.8)
                                .attr('stroke-width', 2);
                            
                            // 隐藏工具提示
                            tooltip.style('opacity', 0);
                        });
                    
                    // 添加标签
                    const labelX = width / 2;
                    const labelY = y + (segmentHeight / 2);
                    
                    // 左侧标签
                    svg.append('text')
                        .attr('x', labelX - segmentWidth/2 - 10)
                        .attr('y', labelY)
                        .attr('text-anchor', 'end')
                        .attr('alignment-baseline', 'middle')
                        .attr('fill', '#374151')
                        .attr('font-weight', '600')
                        .attr('font-size', '12px')
                        .text(funnelData.labels[i]);
                    
                    // 数值标签
                    svg.append('text')
                        .attr('x', labelX)
                        .attr('y', labelY)
                        .attr('text-anchor', 'middle')
                        .attr('alignment-baseline', 'middle')
                        .attr('fill', '#111827')
                        .attr('font-weight', 'bold')
                        .attr('font-size', '14px')
                        .text(value.toLocaleString());
                    
                    // 右侧转化率标签
                    svg.append('text')
                        .attr('x', labelX + segmentWidth/2 + 10)
                        .attr('y', labelY)
                        .attr('text-anchor', 'start')
                        .attr('alignment-baseline', 'middle')
                        .attr('fill', '#059669')
                        .attr('font-weight', '600')
                        .attr('font-size', '12px')
                        .text(funnelData.conversionRates[i]);
                }
                
                // 如果是最后一个段，添加矩形
                if (i === funnelData.data.length - 1) {
                    svg.append('rect')
                        .attr('x', (width - segmentWidth) / 2)
                        .attr('y', y)
                        .attr('width', segmentWidth)
                        .attr('height', segmentHeight)
                        .attr('fill', funnelData.colors[i])
                        .attr('stroke', '#fff')
                        .attr('stroke-width', 2)
                        .attr('opacity', 0.8)
                        .on('mouseover', function(event) {
                            d3.select(this)
                                .transition()
                                .duration(200)
                                .attr('opacity', 1)
                                .attr('stroke-width', 3);
                            
                            const mouseX = event.pageX;
                            const mouseY = event.pageY;
                            
                            tooltip.style('opacity', 1)
                                .style('left', (mouseX + 10) + 'px')
                                .style('top', (mouseY - 10) + 'px')
                                .html(`
                                    <div class="font-semibold mb-1">${funnelData.labels[i]}</div>
                                    <div>用户数量: <span class="font-semibold">${value.toLocaleString()}</span></div>
                                    <div>转化率: <span class="font-semibold">${funnelData.conversionRates[i]}</span></div>
                                `);
                        })
                        .on('mouseout', function() {
                            d3.select(this)
                                .transition()
                                .duration(200)
                                .attr('opacity', 0.8)
                                .attr('stroke-width', 2);
                            
                            tooltip.style('opacity', 0);
                        });
                    
                    // 添加标签
                    const labelY = y + (segmentHeight / 2);
                    
                    // 左侧标签
                    svg.append('text')
                        .attr('x', width/2 - segmentWidth/2 - 10)
                        .attr('y', labelY)
                        .attr('text-anchor', 'end')
                        .attr('alignment-baseline', 'middle')
                        .attr('fill', '#374151')
                        .attr('font-weight', '600')
                        .attr('font-size', '12px')
                        .text(funnelData.labels[i]);
                    
                    // 数值标签
                    svg.append('text')
                        .attr('x', width/2)
                        .attr('y', labelY)
                        .attr('text-anchor', 'middle')
                        .attr('alignment-baseline', 'middle')
                        .attr('fill', '#111827')
                        .attr('font-weight', 'bold')
                        .attr('font-size', '14px')
                        .text(value.toLocaleString());
                    
                    // 右侧转化率标签
                    svg.append('text')
                        .attr('x', width/2 + segmentWidth/2 + 10)
                        .attr('y', labelY)
                        .attr('text-anchor', 'start')
                        .attr('alignment-baseline', 'middle')
                        .attr('fill', '#059669')
                        .attr('font-weight', '600')
                        .attr('font-size', '12px')
                        .text(funnelData.conversionRates[i]);
                }
            }); 
            
            // 添加X轴标签
            svg.append('text')
                .attr('x', width / 2)
                .attr('y', height + 35)
                .attr('text-anchor', 'middle')
                .attr('fill', '#6B7280')
                .attr('font-size', '12px')
                .text('转化阶段');
            
            // 添加Y轴标签
            svg.append('text')
                .attr('transform', 'rotate(-90)')
                .attr('x', -height / 2)
                .attr('y', -70)
                .attr('text-anchor', 'middle')
                .attr('fill', '#6B7280')
                .attr('font-size', '12px')
                .text('用户数量');
            
            // 隐藏加载状态
            if (loadingElement) {
                loadingElement.style.display = 'none';
            }
            console.log('漏斗图初始化成功');
        }

        // 数字动画效果
        function animateNumber(elementId, targetNumber, suffix = '') {
            const element = document.getElementById(elementId);
            if (!element) return;
            
            // 先将元素内容设为0，确保动画从0开始
            element.textContent = '0' + suffix;
            
            const duration = 2000;
            const startTime = performance.now();
            
            function updateNumber(currentTime) {
                const elapsed = currentTime - startTime;
                const progress = Math.min(elapsed / duration, 1);
                const currentNumber = Math.floor(progress * targetNumber);
                element.textContent = currentNumber + suffix;
                
                if (progress < 1) {
                    requestAnimationFrame(updateNumber);
                } else {
                    // 确保最终值准确
                    element.textContent = targetNumber + suffix;
                }
            }
            
            requestAnimationFrame(updateNumber);
        }

        // 渐显动画效果（用于百分比等，不跳动数字）
        function animateFadeIn(elementId, targetNumber, decimals = 1, suffix = '') {
            const element = document.getElementById(elementId);
            if (!element) return;
            
            // 检查元素中是否已经有百分号或其他后缀
            const originalText = element.textContent;
            const hasPercent = originalText.includes('%');
            
            // 直接设置最终值（不跳动），保留原有的后缀
            if (hasPercent && !suffix) {
                // 如果元素中已有百分号且没有传递suffix，保留百分号
                element.textContent = targetNumber.toFixed(decimals) + '%';
            } else {
                element.textContent = targetNumber.toFixed(decimals) + suffix;
            }
            
            // 初始状态：完全透明
            element.style.opacity = '0';
            element.style.transition = 'none'; // 先禁用过渡，确保初始状态立即应用
            
            // 使用双重 requestAnimationFrame 确保样式已应用后再开始动画
            requestAnimationFrame(() => {
                requestAnimationFrame(() => {
                    // 启用过渡并渐显到完全不透明
                    element.style.transition = 'opacity 0.5s ease-in-out';
                    element.style.opacity = '1';
                });
            });
        }
        
        // 页面加载时的淡入效果
        document.addEventListener('DOMContentLoaded', () => {
            const cards = document.querySelectorAll('.card-hover');
            cards.forEach((card, index) => {
                setTimeout(() => {
                    card.style.opacity = '1';
                    card.style.transform = 'translateY(0)';
                }, 100 * index);
            });
        });
        // 页面加载完成后初始化
        document.addEventListener('DOMContentLoaded', function() {
            // 渲染创作者排行
            renderCreatorRanking();
            
            // 渲染产品使用情况表格
            renderUsageLogTable();
            
            // 初始化用户增长趋势图
            initGrowthChart();
            
            // 初始化漏斗图
            initProfessionalFunnel();
            
            // 延迟启动数字动画
            setTimeout(() => {
            //  animateNumber('validUsers', {{ data.total_users }});
            //  animateNumber('avgMonthly', {{ data.last_week_signups }});
            //  animateNumber('totalUsers', {{ data.total_users }});
            //  animateNumber('orderCount', {{ data.total_orders }});
            //  animateFadeIn('wechatPercentage', {{ data.wechat_percentage }}, 1);
            //  animateNumber('dialogueCount', {{ data.today_dialogues_frequency }}, '');
            }, 800);
        });
    </script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(
        html_template, data=data, creator_data=creator_data, funnel_data=funnel_data,
        user_name=log_data.get("user_name", []), 
        created_date=log_data.get("created_date", []), 
        dialogues_numbers=log_data.get("dialogues_numbers", []), 
        dialogues_frequency=log_data.get("dialogues_frequency", [])
    )


if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5050, debug=True)
