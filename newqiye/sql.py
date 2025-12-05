import psycopg2
import pandas as pd
from psycopg2 import OperationalError, ProgrammingError
from tabulate import tabulate

# 数据库连接参数 (连接到其中一个库，比如 nep_titan)
titan_conn_params = {
    'host': '10.220.69.83',
    'port': '5432',
    'dbname': 'nep_titan',  # 可以连接到任一库，这里以 nep_titan 为例
    'user': 'read_only',
    'password': 'read_only@123456'
}

# 连接 nep_app 库的参数
app_conn_params = titan_conn_params.copy()
app_conn_params["dbname"] = "nep_app"

# --------------------------
# 2. 封装连接查询函数（可选，简化代码）
# --------------------------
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
    
# category,name,creator_id,created_at and creator_id ='af6df50b-d61d-4f74-9cd3-4cb5620f746d'
# and id in ('0690033d-9185-764f-8000-84359c7fe77e','0680d994-f649-73b5-8000-857d59554b74','068c243d-6f2d-7cc8-8000-047037386493','06809fa8-5498-71cc-8000-2b2d9e69ea51') 
# and public = True and active = True and is_temp= True and agent_force_tool_use = True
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

# --------------------------
# 3. 分别连接两个库并执行操作
# --------------------------
def main():
    # 3.1 建立两个独立连接
    df_lambdas  = query_to_df(titan_conn_params,titan_query)
    df_users  = query_to_df(app_conn_params,app_query)

    if df_lambdas is None or df_users is None:
        print("❌ 数据库连接失败，退出程序")
        return
    
    # 打印表格（格式：grid，支持中文）
    print(f"📊 nep_titan 库 - lambdas 表数据：")
    print(tabulate(df_lambdas, headers='keys', tablefmt="grid", stralign="center"))
    print(f"📊 nep_app 库 - nep_user 表数据：")
    print(tabulate(df_users, headers='keys', tablefmt="grid", stralign="center"))

     # 3.3 使用 Pandas 进行 LEFT JOIN 关联
    print("🔄 正在执行数据关联 (LEFT JOIN)...")
    merged_df = pd.merge(
        df_lambdas,
        df_users,
        left_on='creator_id',
        right_on='titan_user_id',
        how='left'
    )

    # 3.4 按用户进行分组，并计算 count(distinct l.id)
    # 注意：对于 LEFT JOIN，如果 creator_id 没有匹配到用户，user_id 会是 NaN
    # groupby 时需要将这些 NaN 视为一个独立的组
    result_df = merged_df.groupby(
        ['user_id', 'user_name'], 
        dropna=False  # 不丢弃包含 NaN 的组
    ).agg(
        counts=('id', pd.Series.nunique)  # 使用 nunique() 计算唯一值的数量，对应 SQL 的 count(distinct)
    ).reset_index()

     # 3.5 格式化打印最终结果
    print("\n" + "="*80)
    print("📊 最终统计结果")
    print(tabulate(result_df, headers='keys', tablefmt='grid', showindex=False))

# --------------------------
# 执行主函数
# --------------------------
if __name__ == "__main__":
    main()