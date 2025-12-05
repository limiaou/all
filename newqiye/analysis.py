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

# 重新读取数据
# user_df = pd.read_excel('nep_user_202511181540.xlsx', sheet_name=0)

# 数据库连接参数
app_conn_params = {
    "host": "10.220.69.83",
    "port": "5432",
    "dbname": "nep_app",  # 库名
    "user": "read_only",
    "password": "read_only@123456",
}

# 连接 nep_app 库的参数
titan_conn_params = app_conn_params.copy()
titan_conn_params["dbname"] = "nep_titan"
# 2. 对密码进行URL编码（密码包含特殊字符@）
encoded_password = urllib.parse.quote_plus(app_conn_params["password"])

# 创建 SQLAlchemy 引擎
# 格式: postgresql://username:password@host:port/dbname
engine = create_engine(
    f"postgresql://{app_conn_params['user']}:{encoded_password}@{app_conn_params['host']}:{app_conn_params['port']}/{app_conn_params['dbname']}",
    pool_size=5,  # 连接池大小
    max_overflow=10,  # 超过连接池大小时的最大连接数
    pool_recycle=3600,  # 连接超时时间(秒)
    pool_pre_ping=True,  # 检查连接是否有效
)

users_query = """
select 
*
FROM nep_user 
WHERE is_deleted = 0
"""
lambdas_query = """
SELECT 
    creator_id,
    COUNT(*) as counts 
FROM lambdas 
WHERE category = 'lambda_agent' 
GROUP BY creator_id
"""
usage_log_query = """
SELECT 
    date(created_at) as created_date,
    user_id,
    count(DISTINCT thread_id) AS "dialogues_numbers",
    count(DISTINCT created_at) AS "dialogues_frequency" 
FROM public.usage_log 
WHERE action = 'run_agent' 
AND status = 'start' 
AND thread_type IN ('chat', 'titan') 
GROUP BY DATE(created_at), user_id 
ORDER BY user_id, DATE(created_at) DESC 
"""

# 初始化数据变量
user_df = None
data = {}
creator_data = {}  # 新增
log_data = {}  # 新增
app = Flask(__name__)

try:
    print("正在从nep_app数据库查询数据...")
    # 使用 read_sql 从数据库读取数据到 DataFrame
    with engine.connect() as connection:
        user_df = pd.read_sql(users_query, connection)
    print(f"成功查询到 {len(user_df)} 条用户记录。")

    # --- 数据处理和分析 (与之前的逻辑相同) ---

    # 确保 created_at 列是 datetime 类型
    user_df["created_at"] = pd.to_datetime(user_df["created_at"])

    # 1. 用户注册时间分析
    user_df["created_date"] = user_df["created_at"].dt.date
    user_df["created_month"] = user_df["created_at"].dt.to_period("M")
    user_df["created_week"] = user_df["created_at"].dt.isocalendar().week

    print("用户注册时间分布:")
    monthly_signups = user_df["created_month"].value_counts().sort_index()
    print("按月统计:")
    print(monthly_signups)

    # 处理用户增长趋势数据
    monthly_signups_sorted = monthly_signups.sort_index()
    growth_labels = [
        period.strftime("%Y-%m") for period in monthly_signups_sorted.index
    ]
    growth_data = monthly_signups_sorted.values.tolist()

    # 计算本月注册人数
    current_month = pd.Timestamp.now().to_period("M")
    current_month_signups = monthly_signups.get(current_month, 0)
    print(f"\n本月注册人数: {current_month_signups}")

    total_users = len(user_df[user_df["is_deleted"] == 0])
    print(f"总用户：{total_users}")
    # 有效用户
    valid_users = user_df[user_df["is_deleted"] == 0].copy()
    # 2. 微信用户分析
    wechat_users = valid_users["wechat_user_id"].notna().sum()
    non_wechat_users = valid_users["wechat_user_id"].isna().sum()
    wechat_percentage = round(wechat_users / total_users * 100, 1)
    non_wechat_percentage = round(non_wechat_users / total_users * 100, 1)
    print(f"\n微信用户分析:")
    print(f"微信用户数量: {wechat_users} ({wechat_percentage}%)")
    print(
        f"非微信用户数量: {non_wechat_users} ({non_wechat_users/total_users*100:.1f}%)"
    )

    # 3. 用户名设置情况
    username_set = valid_users["user_name"].notna().sum()
    username_not_set = valid_users["user_name"].isna().sum()
    username_percentage = round(username_set / total_users * 100, 1)
    print(f"\n用户名设置情况:")
    print(f"已设置用户名: {username_set} ({username_set/total_users*100:.1f}%)")
    print(f"未设置用户名: {username_not_set} ({username_not_set/total_users*100:.1f}%)")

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
        "user_id",
        "mobile_number",
        "wechat_user_id",
        "user_name",
        "display_user_id",
    ]
    for field in key_fields:
        print(
            f"{field}: {completeness[field]['count']}/{total_users} ({completeness[field]['percentage']:.1f}%)"
        )

    # 5. 最近活跃用户分析
    user_df["days_since_update"] = (pd.Timestamp.now() - user_df["updated_at"]).dt.days
    print(f"\n用户更新时间分析:")
    print(f"平均更新间隔: {user_df['days_since_update'].mean():.1f}天")
    print(
        f"最近更新的用户: {user_df.loc[user_df['days_since_update'].idxmin(), 'days_since_update']}天前"
    )
    print(
        f"最早更新的用户: {user_df.loc[user_df['days_since_update'].idxmax(), 'days_since_update']}天前"
    )

    # 分析渠道分布（基于wechat_user_id是否为空来判断是否为微信渠道）
    valid_users["channel"] = valid_users["wechat_user_id"].apply(
        lambda x: "微信" if pd.notna(x) else "其他"
    )
    channel_distribution = valid_users["channel"].value_counts()
    print("\n用户渠道分布（排除已删除用户）：")
    for channel, count in channel_distribution.items():
        percentage = count / len(valid_users) * 100
        print(f"{channel}: {count}人 ({percentage:.1f}%)")

    # 分析用户活跃度（基于updated_at与created_at的时间差）
    valid_users["active_days"] = (
        valid_users["updated_at"] - valid_users["created_at"]
    ).dt.days
    print(f"\n用户活跃情况（排除已删除用户）：")
    print(f"平均活跃天数：{valid_users['active_days'].mean():.1f}天")
    print(f"活跃超过1天的用户数：{len(valid_users[valid_users['active_days'] > 0])}人")
    print(f"活跃超过7天的用户数：{len(valid_users[valid_users['active_days'] > 7])}人")

    # 连接titan库，获取lambda_agent的creator_id和作品数
    # conn_titan = psycopg2.connect(**titan_conn_params)
    with psycopg2.connect(**titan_conn_params) as conn_titan:
        lambda_df = pd.read_sql(lambdas_query, conn_titan)
        usage_log_df = pd.read_sql(usage_log_query, conn_titan)
    # conn_titan.close()
    merged_log_df = pd.merge(
        usage_log_df, user_df, left_on="user_id", right_on="titan_user_id", how="left"
    )
    merged_log_df["created_date"] = merged_log_df["created_date_x"].astype(str) if "created_date_x" in merged_log_df else ""
    print("merged_log_df info:")
    print(merged_log_df.info())
    print("\nFirst 5 rows:")
    print(merged_log_df.head())
    # 关联数据，补充用户名（无匹配则为"未知用户"）
    merged_df = pd.merge(
        lambda_df, user_df, left_on="creator_id", right_on="titan_user_id", how="left"
    )
    merged_df["user_name"] = merged_df["user_name"].fillna("未设置用户名")
    merged_log_df["user_name"] = merged_log_df["user_name"].fillna(
        "未设置用户名"
    )  # 统一命名

    # 4. 按作品数降序排序
    result_df = merged_df.sort_values(by="counts", ascending=False)
    # result_log_df = merged_log_df.sort_values(by="dialogues_numbers", ascending=False)
    result_log_df = merged_log_df.sort_values(['user_id_x', 'created_date_x'], ascending=[True, True])

    # 计算今日对话频率总和
    today = datetime.now().date()
    today_str = today.strftime('%Y-%m-%d')
    
    # 从 usage_log_df 中筛选今日数据并计算总和
    today_usage = usage_log_df[usage_log_df['created_date'] == today]
    today_dialogues_frequency_sum = today_usage['dialogues_frequency'].sum() if not today_usage.empty else 0
    
    print(f"今日对话频率总和: {today_dialogues_frequency_sum}")

    # 5. 提取前端需要的标签和数据
    creator_data = {
        "labels": result_df["user_name"].tolist(),
        "data": result_df["counts"].tolist(),
    }

    # 提取表格需要的四列 (user_name、created_date、dialogues_numbers、dialogues_frequency)
    # log_data = {
    #     "user_name": result_log_df["user_name"].tolist(),
    #     "created_at": result_log_df["created_date"].astype(str).tolist(),
    #     "dialogues_numbers": result_log_df["dialogues_numbers"].tolist(),
    #     "dialogues_frequency": result_log_df["dialogues_frequency"].tolist(),
    # }
    log_data = {
        "user_name": (
            result_log_df["user_name"].tolist() if "user_name" in result_log_df else []
        ),
        "created_date": (
            result_log_df["created_date"].tolist()  # 已经在上面转换为字符串
            if "created_date" in result_log_df
            else []
        ),
        "dialogues_numbers": (
            result_log_df["dialogues_numbers"].tolist()
            if "dialogues_numbers" in result_log_df
            else []
        ),
        "dialogues_frequency": (
            result_log_df["dialogues_frequency"].tolist()
            if "dialogues_frequency" in result_log_df
            else []
        ),
    }

    # 数据封装
    data = {
        "total_users": total_users,
        "wechat_users": wechat_users,
        "wechat_percentage": wechat_percentage,
        "username_set": username_set,
        "username_percentage": username_percentage,
        "avg_update_interval": int(user_df["days_since_update"].mean()),
        "generated_time": datetime.now().strftime("%Y/%m/%d"),
        "growth_labels": growth_labels,  # 新增
        "growth_data": growth_data,  # 新增
        "current_month_signups": int(current_month_signups),  # 本月注册人数
        "today_dialogues_frequency": today_dialogues_frequency_sum  # 今日对话频率总和
    }

except SQLAlchemyError as e:
    print(f"数据库操作错误: {str(e)}")
except Exception as e:
    print(f"发生错误: {str(e)}")

# HTML模板
html_template = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>NEP用户数据分析报告</title>
    <!-- 引入Tailwind CSS -->
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.8/dist/chart.umd.min.js"></script>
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
            
            .chart-title i {
                color: #f59e0b;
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
                position: absolute;
                right: 8px;
                top: 50%;
                transform: translateY(-50%);
                font-size: 11px;
                font-weight: 600;
                color: #0f172a;
            }
            .chart-footer {
                padding: 10px 16px;
                background: #f8fafc;
                border-top: 1px solid #f0f2f5;
                font-size: 8px;
                color: #64748b;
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
    <div class="container mx-auto px-4 py-8 max-w-5xl">
        <!-- 标题区域 -->
        <div class="flex flex-col md:flex-row justify-between items-start md:items-center mb-10">
            <div>
                <div class="flex items-center">
                    <div class="w-10 h-10 rounded-lg bg-primary flex items-center justify-center text-white mr-3">
                        <i class="fa fa-line-chart text-xl"></i>
                    </div>
                    <h1 class="text-[clamp(1.5rem,3vw,2.5rem)] font-bold text-gray-800">NEP用户数据分析报告</h1>
                </div>
                <p class="text-gray-500 mt-1 ml-13">深度洞察用户行为与数据质量(刷新获取最新数据)</p>
            </div>
            <div class="mt-4 md:mt-0 text-right">
                <p class="text-gray-400 text-sm">AI 生成</p>
                <p class="text-gray-600 font-medium">生成时间<br>{{ data.generated_time }}</p>
            </div>
        </div>
        
        <!-- 数据卡片区域 -->
        <section class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mt-6">
            <!-- 总用户数卡片 -->
            <div class="bg-white rounded-xl shadow-lg p-6 border border-gray-100 hover:shadow-xl transition-shadow duration-300">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-sm font-medium text-gray-600 mb-1">总用户数</p>
                        <p class="text-3xl font-bold text-primary" id="totalUsers">{{ data.total_users }}</p>
                    </div>
                    <div class="w-12 h-12 bg-blue-100 rounded-lg flex items-center justify-center">
                        <i class="fas fa-users text-blue-600 text-xl"></i>
                    </div>
                </div>
            </div>
            <!-- 微信用户卡片 -->
            <div class="bg-white rounded-xl shadow-lg p-6 border border-gray-100 hover:shadow-xl transition-shadow duration-300">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-sm font-medium text-gray-600 mb-1">微信用户</p>
                        <p class="text-3xl font-bold text-wechat"><span id="wechatUsers">{{ data.wechat_users }}</span> <span class="text-base font-normal opacity-80">(<span id="wechatPercentage">{{ data.wechat_percentage }}%</span>)</span></p>
                    </div>
                    <div class="w-12 h-12 bg-green-100 rounded-lg flex items-center justify-center">
                        <i class="fas fa-user-check text-green-600 text-xl"></i>
                    </div>
                </div>
            </div>

            <!-- 本月注册卡片 -->
            <div class="bg-white rounded-xl shadow-lg p-6 border border-gray-100 hover:shadow-xl transition-shadow duration-300">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-sm font-medium text-gray-600 mb-1">本月注册</p>
                        <p class="text-3xl font-bold text-purple-600" id="avgMonthly">{{ data.current_month_signups }}</p>
                    </div>
                    <div class="w-12 h-12 bg-purple-100 rounded-lg flex items-center justify-center">
                        <i class="fa fa-user-circle text-username text-xl"></i>
                    </div>
                </div>
            </div>

            <!-- 今天对话数卡片 -->
            <div class="bg-white rounded-xl shadow-lg p-6 border border-gray-100 hover:shadow-xl transition-shadow duration-300">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-sm font-medium text-gray-600 mb-1">今天对话数</p>
                        <p class="text-3xl font-bold text-interval" id="deleteRate">{{ data.today_dialogues_frequency }}</p>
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
                    <i class="fas fa-ranking-star"></i>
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
                <p><i class="fas fa-info-circle"></i> 数据说明：基于lambda_agent作品数量统计，显示全部创作者</p>
                </div>
            </div>
            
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
                    <i class="fas fa-table text-green-600 text-xl mr-3"></i>
                    <h2 class="text-xl font-bold text-gray-900">产品使用情况</h2>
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
        // 接收后端传递的数据（Jinja2模板语法注入）
        const creatorData = {
            labels: {{ creator_data.labels|tojson }},  // 转为JSON数组
            data: {{ creator_data.data|tojson }}       // 转为JSON数组
        };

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

            document.addEventListener('DOMContentLoaded', renderCreatorRanking);
        // 渲染产品使用情况表格
        function renderUsageLogTable() {
            const tableBody = document.getElementById('usageLogTable');
            if (!tableBody) return;

            // 获取后端传递的日志数据
            const logData = {{ log_data|tojson }};
            const { user_name, created_date, dialogues_numbers, dialogues_frequency } = logData;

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

        // 在页面加载完成后渲染表格
        document.addEventListener('DOMContentLoaded', renderUsageLogTable); 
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
        // 在现有图表初始化代码后添加
        // 初始化用户增长趋势图
        const growthCtx = document.getElementById('growthChart').getContext('2d');
        new Chart(growthCtx, {
            type: 'line',  // 直线图
            data: {
                labels: {{ data.growth_labels|tojson }},  // 月份标签
                datasets: [{
                    label: '新增用户数',
                    data: {{ data.growth_data|tojson }},   // 每月用户数
                    backgroundColor: 'rgba(59, 130, 246, 0.1)',  // 填充色
                    borderColor: 'rgba(59, 130, 246, 1)',       // 线颜色
                    borderWidth: 2,
                    tension: 0.3,  // 线条平滑度
                    fill: true,    // 填充线下区域
                    pointBackgroundColor: 'rgba(59, 130, 246, 1)',  // 数据点颜色
                    pointRadius: 4,
                    pointHoverRadius: 6
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'top',
                        labels: {
                            font: { size: 11 }
                        }
                    },
                    tooltip: {
                        mode: 'index',
                        intersect: false,
                        callbacks: {
                            label: (context) => `新增用户: ${context.raw}人`,
                            title: (context) => `月份: ${context[0].label}`
                        }
                    }
                },
                scales: {
                    x: {
                        title: {
                            display: true,
                            text: '注册月份',
                            font: { size: 12 }
                        },
                        ticks: {
                            maxRotation: 45,  // 标签旋转避免重叠
                            minRotation: 45,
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
                            precision: 0,  // 确保y轴显示整数
                            font: { size: 10 }
                        }
                    }
                },
                animation: {
                    duration: 2000,
                    easing: 'easeOutQuart'
                }
            }
        });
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

        // 启动数字动画
        setTimeout(() => {
            animateNumber('totalUsers', {{ data.total_users }});
            animateNumber('wechatUsers', {{ data.wechat_users }});
            animateFadeIn('wechatPercentage', {{ data.wechat_percentage }}, 1);
            animateNumber('avgMonthly', {{ data.current_month_signups }});
            animateNumber('deleteRate', {{ data.today_dialogues_frequency }}, '');
        }, 800);
    </script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(
        html_template, data=data, creator_data=creator_data, log_data=log_data
    )


if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5000, debug=True)
