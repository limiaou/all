import random
from datetime import datetime, timedelta

def generate_monthly_data():
    """生成月度汇总数据"""
    monthly_data = []
    base_date = datetime(2024, 1, 1)
    
    for i in range(12):
        month = (base_date.month + i - 1) % 12 + 1
        year = base_date.year + (base_date.month + i - 1) // 12
        
        # 生成有趋势的数据
        new_users_base = 1000 + i * 50
        conversations_base = 5000 + i * 100
        
        # 添加随机波动
        new_users = int(new_users_base + random.randint(-100, 100))
        conversations = int(conversations_base + random.randint(-300, 300))
        
        monthly_data.append({
            "month": f"{year}-{month:02d}",
            "new_users": new_users,
            "conversations": conversations
        })
    
    return monthly_data

def generate_daily_data(monthly_data):
    """根据月度数据生成日度详情数据"""
    daily_data = {}
    
    for month_item in monthly_data:
        year, month = map(int, month_item["month"].split("-"))
        days_in_month = 31 if month in [1, 3, 5, 7, 8, 10, 12] else 30
        if month == 2:
            days_in_month = 28  # 简化处理，不考虑闰年
        
        month_daily_data = []
        month_new_users_total = 0
        month_conversations_total = 0
        
        # 每日数据，确保总和与月度数据大致匹配
        daily_new_users_base = month_item["new_users"] / days_in_month
        daily_conversations_base = month_item["conversations"] / days_in_month
        
        for day in range(1, days_in_month + 1):
            # 模拟工作日和周末的差异
            date_obj = datetime(year, month, day)
            is_weekend = date_obj.weekday() >= 5
            
            # 基础值加上随机波动
            daily_new_users = int(daily_new_users_base * (0.7 if is_weekend else 1.1) + random.randint(-5, 5))
            daily_conversations = int(daily_conversations_base * (0.8 if is_weekend else 1.2) + random.randint(-10, 10))
            
            # 确保不为负数
            daily_new_users = max(10, daily_new_users)
            daily_conversations = max(50, daily_conversations)
            
            month_daily_data.append({
                "date": f"{year}-{month:02d}-{day:02d}",
                "new_users": daily_new_users,
                "conversations": daily_conversations
            })
            
            month_new_users_total += daily_new_users
            month_conversations_total += daily_conversations
        
        # 调整日度数据，使其总和与月度数据匹配
        new_users_ratio = month_item["new_users"] / month_new_users_total
        conversations_ratio = month_item["conversations"] / month_conversations_total
        
        for day_data in month_daily_data:
            day_data["new_users"] = int(day_data["new_users"] * new_users_ratio)
            day_data["conversations"] = int(day_data["conversations"] * conversations_ratio)
        
        daily_data[month_item["month"]] = month_daily_data
    
    return daily_data