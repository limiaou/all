import psycopg2
import pandas as pd
import matplotlib.pyplot as plt
from psycopg2 import OperationalError, ProgrammingError
from tabulate import tabulate

# 设置中文显示
plt.rcParams["font.family"] = ["SimHei", "WenQuanYi Micro Hei", "Heiti TC"]
plt.rcParams["axes.unicode_minus"] = False  # 解决负号显示问题

# 数据库连接参数
titan_conn_params = {
    'host': '10.220.69.83',
    'port': '5432',
    'dbname': 'nep_titan',
    'user': 'read_only',
    'password': 'read_only@123456'
}

app_conn_params = titan_conn_params.copy()
app_conn_params["dbname"] = "nep_app"

def query_to_df(conn_params, sql_query):
    """连接数据库执行查询，并将结果返回为 Pandas DataFrame"""
    try:
        conn = psycopg2.connect(**conn_params)
        df = pd.read_sql(sql_query, conn)
        conn.close()
        print(f"✅ 成功从 {conn_params['dbname']} 查询到 {len(df)} 条记录。")
        return df
    except OperationalError as e:
        print(f"❌ 连接 {conn_params['dbname']} 失败：{e}")
        return None
    except Exception as e:
        print(f"❌ 查询 {conn_params['dbname']} 时出错：{e}")
        return None

# SQL 查询语句
titan_query = """
SELECT 
category,id,name,creator_id,created_at,public,active,is_temp,agent_force_tool_use
FROM 
lambdas 
where category ='lambda_agent'
ORDER BY 
    created_at DESC;
"""
app_query = """
select 
user_id,user_name,titan_user_id 
from nep_app.public.nep_user 
where is_deleted = 0
"""

def plot_creator_ranking(result_df):
    """绘制创作者排行条形图"""
    # 处理空值（将NaN用户名替换为"未知用户"）
    result_df['user_name'] = result_df['user_name'].fillna("未知用户")
    
    # 按数量降序排序
    result_df = result_df.sort_values(by='counts', ascending=False)
    
    # 创建图形
    plt.figure(figsize=(12, 6))
    bars = plt.bar(result_df['user_name'], result_df['counts'], color='skyblue')
    
    # 添加标题和标签
    plt.title('创作者排行', fontsize=16)
    plt.xlabel('创作者', fontsize=12)
    plt.ylabel('作品数量', fontsize=12)
    
    # 旋转x轴标签以防重叠
    plt.xticks(rotation=45, ha='right')
    
    # 在柱子上添加数量标签
    for bar in bars:
        height = bar.get_height()
        plt.text(bar.get_x() + bar.get_width()/2., height + 0.1,
                 f'{height}', ha='center', va='bottom')
    
    # 调整布局
    plt.tight_layout()
    
    # 显示图形
    plt.show()

def main():
    df_lambdas = query_to_df(titan_conn_params, titan_query)
    df_users = query_to_df(app_conn_params, app_query)

    if df_lambdas is None or df_users is None:
        print("❌ 数据库连接失败，退出程序")
        return
    
    print(f"📊 nep_titan 库 - lambdas 表数据：")
    print(tabulate(df_lambdas, headers='keys', tablefmt="grid", stralign="center"))
    print(f"📊 nep_app 库 - nep_user 表数据：")
    print(tabulate(df_users, headers='keys', tablefmt="grid", stralign="center"))

    print("🔄 正在执行数据关联 (LEFT JOIN)...")
    merged_df = pd.merge(
        df_lambdas,
        df_users,
        left_on='creator_id',
        right_on='titan_user_id',
        how='left'
    )

    result_df = merged_df.groupby(
        ['user_id', 'user_name'], 
        dropna=False
    ).agg(
        counts=('id', pd.Series.nunique)
    ).reset_index()

    print("\n" + "="*80)
    print("📊 最终统计结果")
    print(tabulate(result_df, headers='keys', tablefmt='grid', showindex=False))
    
    # 绘制创作者排行条形图
    plot_creator_ranking(result_df)

if __name__ == "__main__":
    main()