import pandas as pd
import numpy as np
from datetime import datetime

# 重新读取数据
df = pd.read_excel('nep_user_202511181540.xlsx', sheet_name=0)

# 1. 用户注册时间分析
df['created_date'] = df['created_at'].dt.date
df['created_month'] = df['created_at'].dt.to_period('M')
df['created_week'] = df['created_at'].dt.isocalendar().week

print("用户注册时间分布:")
monthly_signups = df['created_month'].value_counts().sort_index()
print("按月统计:")
print(monthly_signups)

# 2. 微信用户分析
wechat_users = df['wechat_user_id'].notna().sum()
non_wechat_users = df['wechat_user_id'].isna().sum()
print(f"\n微信用户分析:")
print(f"微信用户数量: {wechat_users} ({wechat_users/len(df)*100:.1f}%)")
print(f"非微信用户数量: {non_wechat_users} ({non_wechat_users/len(df)*100:.1f}%)")

# 3. 用户名设置情况
username_set = df['user_name'].notna().sum()
username_not_set = df['user_name'].isna().sum()
print(f"\n用户名设置情况:")
print(f"已设置用户名: {username_set} ({username_set/len(df)*100:.1f}%)")
print(f"未设置用户名: {username_not_set} ({username_not_set/len(df)*100:.1f}%)")

# 4. 数据完整性分析
completeness = {}
for col in df.columns:
    non_null_count = df[col].notna().sum()
    completeness[col] = {
        'count': non_null_count,
        'percentage': (non_null_count / len(df)) * 100
    }

print(f"\n关键字段完整性分析:")
key_fields = ['user_id', 'mobile_number', 'wechat_user_id', 'user_name', 'display_user_id']
for field in key_fields:
    print(f"{field}: {completeness[field]['count']}/{len(df)} ({completeness[field]['percentage']:.1f}%)")

# 5. 最近活跃用户分析
df['days_since_update'] = (pd.Timestamp.now() - df['updated_at']).dt.days
print(f"\n用户更新时间分析:")
print(f"平均更新间隔: {df['days_since_update'].mean():.1f}天")
print(f"最近更新的用户: {df.loc[df['days_since_update'].idxmin(), 'days_since_update']}天前")
print(f"最早更新的用户: {df.loc[df['days_since_update'].idxmax(), 'days_since_update']}天前")

# 6. 准备可视化数据
print(f"\n准备可视化数据...")

# 月度注册数据
monthly_data = []
for month, count in monthly_signups.items():
    monthly_data.append({
        'month': str(month),
        'count': int(count)
    })

# 用户类型分布
user_type_data = [
    {'type': '微信用户', 'count': wechat_users, 'percentage': round(wechat_users/len(df)*100, 1)},
    {'type': '非微信用户', 'count': non_wechat_users, 'percentage': round(non_wechat_users/len(df)*100, 1)}
]

# 用户名设置分布
username_data = [
    {'status': '已设置', 'count': username_set, 'percentage': round(username_set/len(df)*100, 1)},
    {'status': '未设置', 'count': username_not_set, 'percentage': round(username_not_set/len(df)*100, 1)}
]

# 数据完整性数据
completeness_data = []
for field in key_fields:
    completeness_data.append({
        'field': field,
        'completeness': round(completeness[field]['percentage'], 1)
    })

# 样例数据（取前10条）
sample_data = df.head(10)[['id', 'user_id', 'mobile_number', 'user_name', 'created_at', 'updated_at']].copy()
sample_data['created_at'] = sample_data['created_at'].dt.strftime('%Y-%m-%d %H:%M:%S')
sample_data['updated_at'] = sample_data['updated_at'].dt.strftime('%Y-%m-%d %H:%M:%S')
sample_data = sample_data.fillna('N/A').to_dict('records')

print("可视化数据准备完成")
print(f"月度数据: {len(monthly_data)} 个月")
print(f"样例数据: {len(sample_data)} 条记录")
