import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime
import plotly.io as pio

# 1. 模拟加载数据 (在实际环境中，您需要从文件路径读取)
# 这里我们直接使用从文件中提取的数据创建DataFrame
# data = {
#     "id": [7396439403322007552, 7396093852386713600, 7393932498284421120, 7389617190774042624, 7387051719910559744, 7387050608315129856, 7384986637869232128, 7384939315433025536, 7384842183761969152, 1972190862375075840, 1972190859388731392, 1972190861179699200, 1972190857824256000, 1972190857987833856, 1972190859913019392, 1972190858306600960, 1972190858147217408, 1972190857174138880, 1972190856855371776, 1972190857497100288, 1972190857660678144, 1972190859048992768, 1972190861662044160, 1972190856498855936, 1972190857018949632, 1972190856687599616, 1972190857337716736],
#     "created_at": [
#         "2025/11/18", "2025/11/17", "2025/11/11", "2025/10/30", "2025/10/23", "2025/10/23",
#         "2025/10/18", "2025/10/17", "2025/10/17", "2025/9/28", "2025/9/18", "2025/9/17",
#         "2025/9/16", "2025/9/16", "2025/9/16", "2025/8/22", "2025/8/14", "2025/8/12",
#         "2025/8/8", "2025/6/12", "2025/6/11", "2025/5/30", "2025/5/29", "2025/5/29",
#         "2025/5/29", "2025/5/28", "2025/5/27"
#     ]
# }

# df = pd.DataFrame(data)
df = pd.read_excel('nep_user_202511181540.xlsx', sheet_name=0)
# # 2. 数据预处理：将日期字符串转换为datetime类型
# df['created_at'] = pd.to_datetime(df['created_at'], format='%Y/%m/%d')
# 1. 用户注册时间分析
df['created_date'] = df['created_at'].dt.date
df['created_month'] = df['created_at'].dt.to_period('M')
df['created_week'] = df['created_at'].dt.isocalendar().week

# 3. 按日期分组，统计每日新增用户数
daily_counts = df.groupby('created_date').size().reset_index(name='new_users')

# 4. 创建交互式折线图
fig = go.Figure()

fig.add_trace(go.Scatter(
    x=daily_counts['created_date'],
    y=daily_counts['new_users'],
    mode='lines+markers', # 显示线条和数据点
    name='日新增用户数',
    line=dict(
        color='#1f77b4', 
        width=3,
        shape='spline',  # 关键参数：设置为曲线平滑模式
        smoothing=1.0
        ),    # 平滑程度（0-1.3，值越大越平滑，建议1.0左右) # 设置线条颜色和宽度
    marker=dict(size=8, symbol='circle', color='#ff7f0e'), # 设置数据点样式
    hovertemplate='<b>日期</b>: %{x}<br><b>新增用户</b>: %{y}<extra></extra>' # 自定义悬停信息
))

# 5. 设置图表布局
fig.update_layout(
    title={
        'text': "用户日新增曲线图",
        'y':0.95,
        'x':0.5,
        'xanchor': 'center',
        'yanchor': 'top',
        'font': dict(size=24, color='#333')
    },
    xaxis_title="日期",
    yaxis_title="新增用户数",
    xaxis=dict(
        tickformat="%Y-%m-%d", # 日期格式
        tickangle=45, # X轴标签旋转角度
        showgrid=True,
        gridcolor='lightgray'
    ),
    yaxis=dict(
        showgrid=True,
        gridcolor='lightgray',
        rangemode='tozero' # Y轴从0开始
    ),
    plot_bgcolor='white', # 图表背景色
    hovermode='x unified', # 悬停模式
    legend=dict(
        orientation="h",
        yanchor="bottom",
        y=1.02,
        xanchor="right",
        x=1
    ),
    margin=dict(l=50, r=50, t=80, b=100) # 设置边距，为X轴标签留出空间
)

# 6. 保存为HTML文件
output_file = "user_daily_growth_curve.html"
pio.write_html(fig, file=output_file, auto_open=False)

print(f"图表已成功生成！")
print(f"文件名: {output_file}")
print(f"请在您的文件系统中找到该文件并用浏览器打开，即可查看交互式图表。")
print(f"您可以将此HTML文件分享给他人，对方无需安装任何软件即可在浏览器中查看和交互。")
