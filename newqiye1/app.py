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
    "password": "Nep6yhn7ujmnepdev",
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


class DataProcessor:
    # 初始化数据变量
    def __init__(self):
        self.user_df = None
        self.order_df = None
        self.agent_df = None
        self.agent_sort_df = None
        self.mcp_df = None
        self.tool_df = None
        self.usage_log_df = None
        self.valid_users_df = None
        self.daily_dialogues_df = None
        self.data = {}
        self.creator_data = {}
        self.log_data = {}
        self.funnel_data = {}
        self.last_update = None


def fetch_data(self):
    """从数据库获取数据"""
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


def process_user_data(self):
    """处理用户数据"""

    if self is None:
        logger.error("用户数据未加载")
        return

    # 确保 created_at 列是 datetime 类型
    self.user_df["created_at"] = pd.to_datetime(self.user_df["created_at"])
    # 获取最早的注册月份
    earliest_month = self.user_df["created_at"].min().to_period("M")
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
    self.user_df["created_date"] = self.user_df["created_at"].dt.date
    self.user_df["created_month"] = self.user_df["created_at"].dt.to_period("M")
    self.user_df["created_week"] = self.user_df["created_at"].dt.isocalendar().week
    self.user_df["created_year"] = self.user_df["created_at"].dt.isocalendar().year

    print("用户注册时间月分布:")
    monthly_signups = self.user_df["created_month"].value_counts().sort_index()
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

    # 计算本月注册人数
    current_month_signups = monthly_signups.get(current_month, 0)
    print(f"\n本月注册人数: {current_month_signups}")

    print("用户注册时间周分布:")
    weekly_signups = self.user_df["created_week"].value_counts().sort_index()
    print("按周统计:")
    print(weekly_signups)

    # 计算本周注册人数
    current_week = pd.Timestamp.now().isocalendar().week
    current_year = pd.Timestamp.now().year

    # 计算本周注册人数
    current_week_mask = (self.user_df["created_week"] == current_week) & (
        self.user_df["created_year"] == current_year
    )
    current_week_signups = self.user_df[current_week_mask].shape[0]
    print(f"\n本周注册人数: {current_week_signups}")

    # 计算上周注册人数
    last_week = current_week - 1 if current_week > 1 else 52  # 处理跨年情况
    last_year = current_year if current_week > 1 else current_year - 1

    last_week_mask = (self.user_df["created_week"] == last_week) & (
        self.user_df["created_year"] == last_year
    )
    last_week_signups = self.user_df[last_week_mask].shape[0]
    print(f"\n上周注册人数: {last_week_signups}")

    total_users = len(self.user_df)
    print(f"总用户：{total_users}")
    # 有效用户
    valid_users_count = len(self.valid_users_df)
    print(f"有效用户：{valid_users_count}")

    # 计算有效用户占比
    valid_user_ratio = (
        round(valid_users_count / total_users * 100, 1) if total_users > 0 else 0
    )
    print(f"有效用户占比: {valid_user_ratio}%")

    # 转换日期格式
    self.daily_dialogues_df["created_date"] = pd.to_datetime(
        self.daily_dialogues_df["created_date"]
    )
    # 按月份汇总对话数
    self.daily_dialogues_df["month"] = self.daily_dialogues_df[
        "created_date"
    ].dt.to_period("M")
    monthly_dialogues = (
        self.daily_dialogues_df.groupby("month")["dialogues_numbers"].sum().sort_index()
    )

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
    total_orders = self.order_df["order_counts"].sum() if not self.order_df.empty else 0
    print(f"总订单：{total_orders}")

    self.order_df["pay_date"] = pd.to_datetime(self.order_df["pay_date"])
    self.order_df["pay_month"] = self.order_df["pay_date"].dt.to_period("M")
    print("订单时间分布:")
    monthly_orders = self.order_df["pay_month"].value_counts().sort_index()
    print("按月统计:")
    print(monthly_orders)

    # 本月订单数据
    current_month_mask = (
        pd.to_datetime(self.order_df["pay_date"]).dt.to_period("M") == current_month
    )
    current_month_orders_count = self.order_df.loc[
        current_month_mask, "order_counts"
    ].sum()
    current_month_people_count = self.order_df.loc[
        current_month_mask, "people_counts"
    ].sum()
    print(f"\n本月订单数: {current_month_orders_count}")
    print(f"\n本月下单人数: {current_month_people_count}")

    # 用户名设置情况
    username_set = self.user_df["user_name"].notna().sum()
    username_not_set = self.user_df["user_name"].isna().sum()
    username_percentage = round(username_set / total_users * 100, 1)
    print(f"\n用户名设置情况:")
    print(f"已设置用户名: {username_set} ({username_set/total_users*100:.1f}%)")
    print(f"未设置用户名: {username_not_set} ({username_not_set/total_users*100:.1f}%)")

    # 用户漏斗数据（总-有效-Agent-工具）
    tool_user_count = len(self.tool_df) if self.tool_df is not None else 0
    agent_user_count = len(self.agent_df) if self.agent_df is not None else 0
    mcp_user_count = len(self.mcp_df) if self.mcp_df is not None else 0

    # 初始化对话数据变量，防止未定义错误
    user_names = []
    created_dates = []
    dialogues_nums = []
    dialogues_freqs = []
    today_dialogues_count = 0  # 默认值

    # usage_log对话数
    if self.usage_log_df is not None and not self.usage_log_df.empty:
        # 将数据转换为DataFrame以便排序
        temp_df = self.usage_log_df.copy()

        # 按对话数量降序排序
        temp_df = temp_df.sort_values(by="created_date", ascending=False)
        user_names = temp_df["user_name"].tolist()
        created_dates = temp_df["created_date"].astype(str).tolist()
        dialogues_nums = temp_df["dialogues_numbers"].tolist()
        dialogues_freqs = temp_df["dialogues_frequency"].tolist()

        today = pd.Timestamp.now().date()
        today_data = self.usage_log_df[self.usage_log_df["created_date"] == today]
        if not today_data.empty:
            today_dialogues_count = today_data["dialogues_numbers"].sum()
        else:
            print(f"今天({today})没有对话数据")

    # 4. 数据完整性分析
    completeness = {}
    for col in self.user_df.columns:
        non_null_count = self.user_df[col].notna().sum()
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
    if not self.agent_sort_df.empty:
        result_df = self.agent_sort_df.sort_values(by="agent_count", ascending=False)
        self.creator_data.update(
            {
                "labels": result_df["user_name"].fillna("Unknown").tolist(),
                "data": result_df["agent_count"].tolist(),
            }
        )

    self.data = {
        "total_users": total_users,
        "valid_users": valid_users_count,
        "valid_user_ratio": valid_user_ratio,
        "username_set": int(username_set),
        "username_percentage": username_percentage,
        "generated_time": datetime.now().strftime("%Y/%m/%d"),
        "growth_labels": all_months,  # 自然月份
        "growth_data": [int(x) for x in aligned_signups_data],  # 注册数据
        "monthly_dialogues_data": [int(x) for x in aligned_dialogues_data],  # 对话数据
        "current_week_signups": int(current_week_signups),  # 本周注册人数
        "last_week_signups": int(last_week_signups),  # 上周注册人数
        "current_month_signups": int(current_month_signups),  # 本月注册人数
        "current_month_orders_count": int(current_month_orders_count),
        "current_month_people_count": int(current_month_people_count),
        "total_orders": int(total_orders),
        "today_dialogues_frequency": int(today_dialogues_count),
        "tool_user_count": tool_user_count,  # 创建工具的人数
        "agent_user_count": agent_user_count,  # 创建代理的人数
        "mcp_user_count": mcp_user_count,  # 创建MCP的人数
    }
    # 创建漏斗图数据
    self.funnel_data = {
        "labels": ["总用户", "进行对话用户", "创建Agent用户", "使用工具用户"],
        "data": [total_users, valid_users_count, agent_user_count, tool_user_count],
        "colors": [
            "rgba(66, 133, 244, 0.7)",
            "rgba(219, 68, 55, 0.7)",
            "rgba(244, 180, 0, 0.7)",
            "rgba(15, 157, 88, 0.7)",
        ],
        "conversion_rates": (
            [
                "100%",
                (
                    f"{(valid_users_count/total_users*100):.1f}%"
                    if total_users > 0
                    else "0%"
                ),
                (
                    f"{(agent_user_count/valid_users_count*100):.1f}%"
                    if valid_users_count > 0
                    else "0%"
                ),
                (
                    f"{(tool_user_count/agent_user_count*100):.1f}%"
                    if agent_user_count > 0
                    else "0%"
                ),
            ]
            if total_users > 0
            else ["0%", "0%", "0%", "0%"]
        ),
    }

    self.log_data = {
        "user_name": user_names,
        "created_date": created_dates,
        "dialogues_numbers": dialogues_nums,
        "dialogues_frequency": dialogues_freqs,
    }  # 数据封装


# 全局数据处理器实例
data_processor = DataProcessor()


def refresh_data():
    """刷新数据"""
    if fetch_data():
        return process_data()
    return False


# 在应用启动时初始化数据
refresh_data()


@app.route("/")
def index():
    """主页面"""
    return render_template_string(
        "index.html",
        data=data_processor.data,
        creator_data=data_processor.creator_data,
        funnel_data=data_processor.funnel_data,
        log_data=data_processor.log_data,
    )


@app.route("/api/refresh")
def api_refresh():
    """API接口：刷新数据"""
    if refresh_data():
        return render_template_string({"status": "success", "message": "数据刷新成功"})
    else:
        return (
            render_template_string({"status": "error", "message": "数据刷新失败"}),
            500,
        )


@app.route("/api/data")
def api_data():
    """API接口：获取数据"""
    return render_template_string(
        {
            "data": data_processor.data,
            "creator_data": data_processor.creator_data,
            "funnel_data": data_processor.funnel_data,
            "log_data": data_processor.log_data,
            "last_update": (
                data_processor.last_update.isoformat()
                if data_processor.last_update
                else None
            ),
        }
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5050, debug=True)
