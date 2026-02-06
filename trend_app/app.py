from flask import Flask, render_template, jsonify
import json
from datetime import datetime, timedelta
import random
from data_generator import generate_monthly_data, generate_daily_data

app = Flask(__name__)

# 生成模拟数据
def generate_mock_data():
    monthly_data = generate_monthly_data()
    daily_data = generate_daily_data(monthly_data)
    
    return {
        "monthly": monthly_data,
        "daily": daily_data
    }

# 存储生成的数据
data_store = generate_mock_data()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/data')
def get_data():
    """获取所有数据（月度+日度）"""
    return jsonify(data_store)

if __name__ == '__main__':
    app.run(debug=True, port=5000)