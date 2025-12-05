from flask import Flask, render_template
import psycopg2
import pandas as pd
from psycopg2 import OperationalError

app = Flask(__name__)

# 数据库连接参数
DB_CONFIG = {
    "host": "10.220.69.83",
    "port": "5432",
    "dbname": "nep_titan",
    "user": "read_only",
    "password": "read_only@123456",
}

APP_DB_CONFIG = DB_CONFIG.copy()
APP_DB_CONFIG["dbname"] = "nep_app"


def get_creator_ranking():
    """查询数据库，获取创作者作品数量排行"""
    try:
        # 1. 连接titan库，获取lambda_agent的creator_id和作品数
        conn_titan = psycopg2.connect(**DB_CONFIG)
        lambda_df = pd.read_sql(
            """
            SELECT creator_id, COUNT(*) as counts 
            FROM lambdas 
            WHERE category = 'lambda_agent' 
            GROUP BY creator_id
        """,
            conn_titan,
        )
        conn_titan.close()

        # 2. 连接app库，获取用户信息
        conn_app = psycopg2.connect(**APP_DB_CONFIG)
        user_df = pd.read_sql(
            """
            SELECT titan_user_id, user_name 
            FROM nep_user 
            WHERE is_deleted = 0
        """,
            conn_app,
        )
        conn_app.close()

        # 3. 关联数据，补充用户名（无匹配则为"未知用户"）
        merged_df = pd.merge(
            lambda_df,
            user_df,
            left_on="creator_id",
            right_on="titan_user_id",
            how="left",
        )
        merged_df["user_name"] = merged_df["user_name"].fillna("未知用户")
        merged_df["user_name"] = merged_df["user_name"].replace(
            "未设置", "未设置用户"
        )  # 统一命名

        # 4. 按作品数降序排序
        result_df = merged_df.sort_values(by="counts", ascending=False)  # 取TOP10

        # 5. 提取前端需要的标签和数据
        labels = result_df["user_name"].tolist()
        data = result_df["counts"].tolist()

        return {"labels": labels, "data": data}

    except OperationalError as e:
        print(f"数据库连接失败：{e}")
        return {"labels": ["数据库连接失败"], "data": [0]}
    except Exception as e:
        print(f"查询失败：{e}")
        return {"labels": ["查询异常"], "data": [0]}


# HTML模板
html_template = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>创作者排行 - 横向条形图</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.8/dist/chart.umd.min.js"></script>
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.7.2/css/all.min.css" rel="stylesheet">
    <style>
        .chart-container {
            position: relative;
            height: 400px;
            width: 100%;
        }
    </style>
</head>
<body class="bg-gray-50 min-h-screen p-4 md:p-8">
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 md:gap-6">
            <!-- 总用户数卡片 -->
            <div class="bg-white rounded-xl p-6 card-shadow card-hover">
                <div class="flex justify-between items-start">
                    <div>
                        <p class="text-gray-500 mb-2">总用户数</p>
                        <p class="text-[clamp(1.8rem,4vw,2.5rem)] font-bold text-primary">{{ data.total_users }}</p>
                    </div>
                    <div class="w-12 h-12 rounded-full bg-primary/10 flex items-center justify-center">
                        <i class="fa fa-users text-primary text-xl"></i>
                    </div>
                </div>
            </div>
            <!-- 微信用户卡片 -->
            <div class="bg-white rounded-xl p-6 card-shadow card-hover">
                <div class="flex justify-between items-start">
                    <div>
                        <p class="text-gray-500 mb-2">微信用户</p>
                        <p class="text-[clamp(1.8rem,4vw,2.5rem)] font-bold text-wechat">
                            {{ data.wechat_users }} <span class="text-base font-normal opacity-80">({{ data.wechat_percentage }}%)</span>
                        </p>
                    </div>
                    <div class="w-12 h-12 rounded-full bg-wechat/10 flex items-center justify-center">
                        <i class="fa fa-weixin text-wechat text-xl"></i>
                    </div>
                </div>
            </div>
            <!-- 已设置用户名卡片 -->
            <div class="bg-white rounded-xl p-6 card-shadow card-hover">
                <div class="flex justify-between items-start">
                    <div>
                        <p class="text-gray-500 mb-2">已设置用户名</p>
                        <p class="text-[clamp(1.8rem,4vw,2.5rem)] font-bold text-username">
                            {{ data.username_set }} <span class="text-base font-normal opacity-80">({{ data.username_percentage }}%)</span>
                        </p>
                    </div>
                    <div class="w-12 h-12 rounded-full bg-username/10 flex items-center justify-center">
                        <i class="fa fa-user-circle text-username text-xl"></i>
                    </div>
                </div>
            </div>
            <!-- 平均更新间隔卡片 -->
            <div class="bg-white rounded-xl p-6 card-shadow card-hover">
                <div class="flex justify-between items-start">
                    <div>
                        <p class="text-gray-500 mb-2">平均更新间隔</p>
                        <p class="text-[clamp(1.8rem,4vw,2.5rem)] font-bold text-interval">
                            {{ data.avg_update_interval }}天
                        </p>
                    </div>
                    <div class="w-12 h-12 rounded-full bg-interval/10 flex items-center justify-center">
                        <i class="fa fa-clock-o text-interval text-xl"></i>
                    </div>
                </div>
            </div>
        </div>

    <div class="max-w-6xl mx-auto bg-white rounded-xl shadow-md p-6 md:p-8">
        <div class="mb-6 flex items-center">
            <i class="fas fa-ranking-star text-amber-500 text-2xl mr-3"></i>
            <h1 class="text-2xl md:text-3xl font-bold text-gray-800">创作者排行</h1>
        </div>

        <div class="chart-container">
            <canvas id="creatorRankingChart"></canvas>
        </div>

        <div class="mt-6 text-sm text-gray-500">
            <p><i class="fas fa-info-circle mr-1"></i> 数据说明：基于lambda_agent作品数量统计，TOP10创作者</p>
        </div>
    </div>

    <script>
        // 接收后端传递的数据（Jinja2模板语法注入）
        const creatorData = {
            labels: {{ creator_data.labels|tojson }},  // 转为JSON数组
            data: {{ creator_data.data|tojson }}       // 转为JSON数组
        };

        // 初始化横向条形图
        const ctx = document.getElementById('creatorRankingChart').getContext('2d');
        new Chart(ctx, {
            type: 'bar',
            data: {
                labels: creatorData.labels,
                datasets: [{
                    label: '作品数量',
                    data: creatorData.data,
                    backgroundColor: 'rgba(59, 130, 246, 0.7)',
                    borderColor: 'rgba(59, 130, 246, 1)',
                    borderWidth: 1,
                    borderRadius: 4
                }]
            },
            options: {
                indexAxis: 'y',  // 横向条形图
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            label: (context) => `作品数量: ${context.raw}`
                        }
                    }
                },
                scales: {
                    x: {
                        beginAtZero: true,
                        title: { display: true, text: '作品数量', font: { size: 14 } }
                    },
                    y: {
                        title: { display: true, text: '创作者', font: { size: 14 } }
                    }
                },
                animation: {
                    onComplete: function() {
                        // 手动绘制数据标签
                        const ctx = this.ctx;
                        ctx.font = 'bold 12px Arial';
                        ctx.textAlign = 'left';
                        ctx.fillStyle = '#1f2937';
                        
                        this.data.datasets.forEach((dataset) => {
                            this.getDatasetMeta(0).data.forEach((bar, index) => {
                                const value = dataset.data[index];
                                ctx.fillText(value, bar.x + 5, bar.y + 4);
                            });
                        });
                    }
                }
            }
        });
    </script>
</body>
</html>
"""


@app.route("/")
def index():
    # 获取创作者排行数据
    creator_data = get_creator_ranking()
    # 渲染前端模板，传递数据
    return render_template("creator_ranking.html", creator_data=creator_data)


if __name__ == "__main__":
    app.run(debug=True)
