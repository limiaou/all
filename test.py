import json
import os
import requests
from datetime import datetime
from typing import List, Dict, Any, Optional
import re
from flask import Flask, render_template_string, request, jsonify, session, send_from_directory
import pymysql
import pandas as pd
from io import StringIO, BytesIO
import numpy as np
import sqlite3
import psycopg2
from io import StringIO, BytesIO


class QwenDataAnalysisAgent:
    """
    基于Qwen模型的数据分析Agent
    专门为数据分析任务设计，无需使用额外框架
    """

    def __init__(self, api_key: str, model_name: str = "qwen-plus"):
        """
        初始化Qwen数据分析Agent

        Args:
            api_key: DashScope API密钥
            model_name: Qwen模型名称，默认使用qwen-plus
        """
        self.api_key = "sk-bd57e9a453fd4b1e9eb491d67fe8d513"
        self.model_name = "qwen-plus"
        self.base_url = "https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation"
        self.history = []

    def _call_qwen_api(
        self, messages: List[Dict[str, str]], temperature: float = 0.7
    ) -> str:
        """
        调用Qwen API

        Args:
            messages: 对话消息列表
            temperature: 采样温度，控制输出随机性

        Returns:
            模型回复内容
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "X-DashScope-SSE": "disable",
        }

        payload = {
            "model": self.model_name,
            "input": {"messages": messages},
            "parameters": {
                "temperature": temperature,
                "max_tokens": 2048,
                "incremental_output": True,
            },
        }

        try:
            response = requests.post(
                self.base_url, headers=headers, data=json.dumps(payload)
            )
            # 先打印调试信息
            print(f"请求URL: {self.base_url}")
            print(f"请求头: {headers}")
            print(f"请求体: {payload}")
            print(f"响应状态码: {response.status_code}")
            print(f"响应内容: {response.text}")

            # 检查响应内容是否为空
            if not response.text:
                return "API返回空响应，请检查API密钥和模型名称是否正确"
            # 检查响应状态码
            response.raise_for_status()
            try:
                result = response.json()
            except ValueError as ve:
                return f"API返回非JSON格式响应: {response.text}"

            # 检查是否有错误信息
            if "code" in result and "message" in result:
                return f"API错误 [{result['code']}]: {result['message']}"

            # 正常情况下提取文本内容
            if "output" in result and "text" in result["output"]:
                return result["output"]["text"]
            else:
                return f"API返回格式异常: {result}"
        except requests.exceptions.RequestException as e:
            return f"调用Qwen API时出错: {str(e)}"
        except Exception as e:
            return f"处理API响应时出错: {str(e)}"

    def analyze_data(self, data_description: str, question: str) -> str:
        """
        分析数据并回答问题

        Args:
            data_description: 数据描述
            question: 要询问的问题

        Returns:
            分析结果
        """
        system_prompt = """你是一个专业的数据分析专家，擅长从数据中发现洞察并给出专业建议。
        
你需要根据提供的数据描述进行分析，并准确回答提出的问题。你的回答应该：
1. 准确理解数据内容和问题要求
2. 提供清晰、有条理的分析过程
3. 给出具体的结论和建议
4. 使用专业但易懂的语言

如果数据不足以完全回答问题，请说明限制并基于现有信息给出最佳答案。"""

        user_prompt = f"""数据描述：
{data_description}

问题：
{question}

请基于以上数据描述分析并回答问题。"""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        response = self._call_qwen_api(messages)

        # 添加到历史记录
        self.history.append(
            {
                "timestamp": datetime.now().isoformat(),
                "data_description": data_description,
                "question": question,
                "analysis_result": response,
            }
        )

        return response

    def generate_insights(self, data_description: str) -> str:
        """
        从数据中生成洞察

        Args:
            data_description: 数据描述

        Returns:
            生成的洞察
        """
        system_prompt = """
        你是一个资深的数据分析师，擅长从数据中发现有价值的洞察。 
        你需要根据提供的数据描述，找出其中的关键趋势、模式和异常点，并总结出有价值的业务洞察。
        你的回答应该包括：
        1. 关键趋势分析
        2. 重要模式识别
        3. 异常点或值得关注的现象
        4. 可能的业务影响
        5. 建议采取的行动
        """

        user_prompt = f"""数据描述：
{data_description}

请基于以上数据描述生成深入的分析洞察。"""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        response = self._call_qwen_api(messages)
        return response

    def suggest_visualizations(self, data_description: str) -> str:
        """
        根据数据建议可视化方案

        Args:
            data_description: 数据描述

        Returns:
            可视化建议
        """
        system_prompt = """你是一个数据可视化专家，熟悉各种图表类型的适用场景。
        
        你需要根据提供的数据描述，推荐最适合展示这些数据的可视化方案。
        你的回答应该包括：
        1. 推荐的图表类型（如柱状图、折线图、饼图、散点图等）
        2. 每种图表应该展示哪些维度的数据
        3. 图表设计要点
        4. 如何通过可视化突出关键信息
        """

        user_prompt = f"""数据描述：
{data_description}

请基于以上数据描述推荐合适的可视化方案。"""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        response = self._call_qwen_api(messages)
        return response

    def get_analysis_summary(self) -> Dict[str, Any]:
        """
        获取分析历史摘要

        Returns:
            分析历史摘要
        """
        return {
            "total_analyses": len(self.history),
            "model_used": self.model_name,
            "analyses": [
                {
                    "timestamp": item["timestamp"],
                    "question": (
                        item["question"][:50] + "..."
                        if len(item["question"]) > 50
                        else item["question"]
                    ),
                }
                for item in self.history[-5:]
            ],  # 只显示最近5次分析
        }


# 数据库配置
DB_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "localhost"),
    "port": int(os.getenv("MYSQL_PORT", 3306)),
    "user": os.getenv("MYSQL_USER", "root"),
    "password": os.getenv("MYSQL_PASSWORD", "admin"),
    "database": os.getenv("MYSQL_DATABASE", "myapp"),
    "charset": "utf8mb4",
}


# 初始化数据库
def init_db():
    try:
        # 连接数据库
        connection = pymysql.connect(
            host=DB_CONFIG["host"],
            port=DB_CONFIG["port"],
            user=DB_CONFIG["user"],
            password=DB_CONFIG["password"],
            charset="utf8mb4",
        )

        try:
            with connection.cursor() as cursor:
                # 创建数据库（如果不存在）
                cursor.execute(
                    f"CREATE DATABASE IF NOT EXISTS {DB_CONFIG['database']} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
                connection.commit()
        finally:
            connection.close()

        # 连接到指定数据库并创建表
        connection = pymysql.connect(**DB_CONFIG)
        try:
            with connection.cursor() as cursor:
                # 创建用户表
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS users (
                        user_id int unsigned not null auto_increment, 
                        user_name varchar(64) not null ,
                        password varchar(128) not NULL ,
                        created_at datetime not null default current_timestamp comment'注册时间',
                        is_deleted  tinyint not null default 0 COMMENT '状态：0-正常 1-删除',
                        PRIMARY KEY (user_id)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
                    """
                )
                cursor.execute(
                    """
                    INSERT IGNORE INTO users (user_name ,password)values('root','root');
                    """
                )
                # 创建用户登录时间表
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS user_login_log (
                        log_id int unsigned not null auto_increment,
                        user_id int unsigned not null,
                        login_time datetime not null default current_timestamp,
                        ip_address varchar(45) COMMENT '登录IP地址',
                        user_agent text COMMENT '用户代理信息',
                        PRIMARY KEY (log_id),
                        KEY idx_user_id (user_id),
                        KEY idx_login_time (login_time),
                        CONSTRAINT fk_login_user_id FOREIGN KEY (user_id) REFERENCES users(user_id)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
                    """
                )
                connection.commit()
        finally:
            connection.close()

        print("数据库初始化成功")
        return True
    except Exception as e:
        print(f"数据库初始化失败: {str(e)}")
        print("将使用内存存储用户信息（重启后丢失）")
        return False
    
def connect_to_database(db_type, connection_params):
    """根据数据库类型连接到数据库"""
    try:
        if db_type == 'mysql':
            conn = pymysql.connect(
                host=connection_params['host'],
                port=connection_params.get('port', 3306),
                user=connection_params['user'],
                password=connection_params['password'],
                database=connection_params['database']
            )
            return conn, 'mysql'
        elif db_type == 'postgresql':
            conn = psycopg2.connect(
                host=connection_params['host'],
                port=connection_params.get('port', 5432),
                user=connection_params['user'],
                password=connection_params['password'],
                database=connection_params['database']
            )
            return conn, 'postgresql'
        else:
            raise ValueError(f"不支持的数据库类型: {db_type}")
    except Exception as e:
        print(f"数据库连接错误: {e}")
        return None, None

def get_database_tables(conn, db_type):
    """获取数据库中的所有表名"""
    cursor = conn.cursor()
    
    if db_type == 'mysql':
        cursor.execute("SHOW TABLES;")
        tables = [row[0] for row in cursor.fetchall()]
    elif db_type == 'postgresql':
        cursor.execute("SELECT tablename FROM pg_tables WHERE schemaname='public';")
        tables = [row[0] for row in cursor.fetchall()]
    
    return tables

def get_table_columns(conn, db_type, table_name):
    """获取指定表的列名"""
    cursor = conn.cursor()
    
    if db_type == 'mysql':
        cursor.execute(f"DESCRIBE {table_name};")
        columns = [row[0] for row in cursor.fetchall()]
    elif db_type == 'postgresql':
        cursor.execute(f"SELECT column_name FROM information_schema.columns WHERE table_name = '{table_name}';")
        columns = [row[0] for row in cursor.fetchall()]
    
    return columns

# Flask Web应用
app = Flask(__name__)
app.secret_key = "your-secret_key_change_in_production"
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 最大文件大小16MB
agent = None

# 内存存储用户信息（当数据库不可用时使用）
users_memory = {}

# 初始化数据库
db_available = init_db()

# HTML模板
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Qwen数据分析Agent</title>
    <link rel="icon" href="/static/icon1.ico" type="image/x-icon">
    <style>
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
            background-color: #f5f5f5;
        }
        .container {
            background-color: white;
            border-radius: 10px;
            padding: 30px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        }
        h1 {
            color: #2c3e50;
            text-align: center;
        }
        .form-group {
            margin-bottom: 20px;
        }
        label {
            display: block;
            margin-bottom: 5px;
            font-weight: bold;
            color: #34495e;
        }
        textarea, input, select {
            width: 100%;
            padding: 12px;
            border: 1px solid #ddd;
            border-radius: 5px;
            font-size: 16px;
            box-sizing: border-box;
        }
        textarea {
            min-height: 150px;
            resize: vertical;
        }
        button {
            background-color: #3498db;
            color: white;
            padding: 12px 20px;
            border: none;
            border-radius: 5px;
            cursor: pointer;
            font-size: 16px;
            transition: background-color 0.3s;
        }
        button:hover {
            background-color: #2980b9;
        }
        .result-container {
            margin-top: 30px;
            padding: 20px;
            background-color: #ecf0f1;
            border-radius: 5px;
            display: none;
        }
        .result-title {
            color: #2c3e50;
            margin-top: 0;
        }
        .loading {
            display: none;
            text-align: center;
            margin: 20px 0;
        }
        .spinner {
            border: 4px solid #f3f3f3;
            border-top: 4px solid #3498db;
            border-radius: 50%;
            width: 30px;
            height: 30px;
            animation: spin 1s linear infinite;
            margin: 0 auto;
        }
        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }
        .tabs {
            display: flex;
            margin-bottom: 20px;
        }
        .tab {
            padding: 10px 20px;
            background-color: #bdc3c7;
            cursor: pointer;
            border-radius: 5px 5px 0 0;
            margin-right: 5px;
        }
        .tab.active {
            background-color: #3498db;
            color: white;
        }
        .tab-content {
            display: none;
        }
        .tab-content.active {
            display: block;
        }
        .auth-section {
            max-width: 500px;
            margin: 0 auto;
        }
        .hidden {
            display: none;
        }
        .welcome {
            text-align: right;
            margin-bottom: 20px;
        }
        .nav-link {
            background-color: #e74c3c;
            padding: 8px 15px;
            text-decoration: none;
            border-radius: 5px;
        }
        .nav-link:hover {
            background-color: #c0392b;
        }
        .preview-table {
            max-height: 300px;
            overflow-y: auto;
            margin-top: 10px;
        }
        .preview-table table {
            width: 100%;
            border-collapse: collapse;
        }
        .preview-table th, .preview-table td {
            border: 1px solid #ddd;
            padding: 8px;
            text-align: left;
        }
        .preview-table th {
            background-color: #f2f2f2;
            position: sticky;
            top: 0;
        }

        /* 表按钮样式 */
        .table-btn {
            background-color: #3498db;
            color: white;
            padding: 8px 15px;
            border: none;
            border-radius: 5px;
            cursor: pointer;
            font-size: 14px;
            transition: background-color 0.3s;
        }

        .table-btn:hover {
            background-color: #2980b9;
        }

        /* 表预览容器样式 */
        .table-container {
            max-height: 400px;
            overflow-y: auto;
            border: 1px solid #ddd;
            border-radius: 5px;
            padding: 10px;
            background-color: white;
        }

        .table-container table {
            width: 100%;
            border-collapse: collapse;
            font-size: 12px;
        }

        .table-container th, .table-container td {
            border: 1px solid #ddd;
            padding: 6px 8px;
            text-align: left;
            max-width: 200px;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
        }

        .table-container th {
            background-color: #f2f2f2;
            position: sticky;
            top: 0;
        }

        .file-info {
            margin-top: 10px;
            font-size: 14px;
            color: #666;
        }
        .warning {
            background-color: #fff3cd;
            border: 1px solid #ffeaa7;
            color: #856404;
            padding: 10px;
            border-radius: 5px;
            margin-bottom: 20px;
        }
        .execute-btn {
            background-color: #3498db;
            color: white;
            padding: 12px 20px;
            border: none;
            border-radius: 5px;
            cursor: pointer;
            font-size: 16px;
            transition: background-color 0.3s;
            margin: 10px 0;
        }
        .execute-btn:hover {
            background-color: #2980b9;
        }
        .file-preview-container {
            margin-top: 15px;
            border: 1px solid #ddd;
            border-radius: 5px;
            padding: 10px;
            background-color: #fafafa;
        }

        .file-preview-container h4 {
            margin-top: 0;
            margin-bottom: 10px;
            color: #2c3e50;
            border-bottom: 1px solid #eee;
            padding-bottom: 5px;
        }

        .file-upload {
            border: 2px dashed #ccc;
            border-radius: 5px;
            padding: 20px;
            text-align: center;
            margin-bottom: 20px;
            background-color: #fafafa;
        }
        .file-upload:hover {
            border-color: #3498db;
        }

        .preview-table-data {
            width: 100%;
            border-collapse: collapse;
            margin-top: 10px;
            font-size: 14px;
        }

        .preview-table-data th, .preview-table-data td {
            border: 1px solid #ddd;
            padding: 6px 8px;
            text-align: left;
            overflow: hidden;
            text-overflow: ellipsis;
            max-width: 150px;
        }

        .preview-table-data th {
            background-color: #f2f2f2;
            position: sticky;
            top: 0;
        }

        .table-container {
            max-height: 300px;
            overflow-y: auto;
        }

        /* 隐藏预览区域的初始状态 */
        #file_previews:empty {
            display: none;
        }

        /* 数据源选择按钮样式 */
        .data-source-buttons {
            display: flex;
            gap: 10px;
            margin-bottom: 20px;
        }
        .data-source-btn {
            background-color: #95a5a6;
            color: white;
            padding: 10px 20px;
            border: none;
            border-radius: 5px;
            cursor: pointer;
            font-size: 16px;
        }
        .data-source-btn.active {
            background-color: #3498db;
        }
        .data-source-btn:hover {
            background-color: #7f8c8d;
        }

        /* 弹窗样式 */
        .modal {
            display: none;
            position: fixed;
            z-index: 1000;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            background-color: rgba(0,0,0,0.5);
        }
        .modal-content {
            background-color: white;
            margin: 5% auto;
            padding: 20px;
            border-radius: 10px;
            width: 80%;
            max-width: 600px;
            max-height: 80vh;
            overflow-y: auto;
        }
        .close-btn {
            float: right;
            font-size: 24px;
            font-weight: bold;
            cursor: pointer;
            color: #aaa;
        }
        .close-btn:hover {
            color: #000;
        }
        .db-params {
            margin-top: 15px;
        }
        .db-params label {
            display: block;
            margin-top: 10px;
        }
        .db-params input {
            margin-bottom: 10px;
        }
        /* 表格信息悬浮提示 */
        .table-info-tooltip {
            position: relative;
            display: inline-block;
            margin: 0 2px;
        }

        .table-info-tooltip .tooltip-text {
            visibility: hidden;
            width: 300px;
            background-color: #333;
            color: #fff;
            text-align: left;
            border-radius: 6px;
            padding: 10px;
            position: absolute;
            z-index: 1000;
            bottom: 125%;
            left: 50%;
            margin-left: -150px;
            opacity: 0;
            transition: opacity 0.3s;
            font-size: 12px;
            box-shadow: 0 4px 8px rgba(0,0,0,0.2);
            max-height: 200px;
            overflow-y: auto;
        }

        .table-info-tooltip:hover .tooltip-text {
            visibility: visible;
            opacity: 1;
        }

        .table-info-tooltip .tooltip-text::after {
            content: "";
            position: absolute;
            top: 100%;
            left: 50%;
            margin-left: -5px;
            border-width: 5px;
            border-style: solid;
            border-color: #333 transparent transparent transparent;
        }
    </style>
</head>
<body>
    <div class="container">
        <div id="auth_section" class="auth-section">
            <h1>🤖 Qwen数据分析Agent</h1>
            
            <div id="db_warning" class="warning hidden">
                ⚠⚠⚠️ 注意：无法连接到数据库，用户信息将存储在内存中，重启应用后会丢失。
            </div>
            
            <!-- 登录表单 -->
            <div id="login_form">
                <h2>用户登录</h2>
                <div class="form-group">
                    <label for="login_username">用户名:</label>
                    <input type="text" id="login_username" placeholder="请输入用户名">
                </div>
                <div class="form-group">
                    <label for="login_password">密码:</label>
                    <input type="password" id="login_password" placeholder="请输入密码">
                </div>
                <button id="login_btn">登录</button>
                <p>还没有账户？<a href="#" id="show_register">立即注册</a></p>
            </div>
            
            <!-- 注册表单 -->
            <div id="register_form" class="hidden">
                <h2>用户注册</h2>
                <div class="form-group">
                    <label for="register_username">用户名:</label>
                    <input type="text" id="register_username" placeholder="请输入用户名">
                </div>
                <div class="form-group">
                    <label for="register_password">密码:</label>
                    <input type="password" id="register_password" placeholder="请输入密码">
                </div>
                <button id="register_btn">注册</button>
                <p>已有账户？<a href="#" id="show_login">立即登录</a></p>
            </div>
        </div>
        
        <!-- 主要应用界面 -->
        <div id="main_app" class="hidden">
            <div class="welcome">
                欢迎, <span id="username_display"></span>!
                <a href="#" id="logout_link" class="nav-link">退出</a>
            </div>
            
            <h1>📊 Qwen数据分析Agent</h1>
            
            <!-- 数据源选择按钮 -->
            <div class="form-group">
                <label>数据源:</label>
                <div class="data-source-buttons">
                    <button class="data-source-btn active" id="file_upload_btn">📁 文件上传</button>
                    <button class="data-source-btn" id="database_connect_btn">🗄️ 数据库连接</button>
                </div>
            </div>
            
            <!-- 文件上传区域 -->
            <div id="file_upload_section">
                <div class="file-upload" id="drop_zone">
                    <p>拖拽文件到这里或点击选择文件</p>
                    <input type="file" id="data_file" accept=".csv,.xlsx,.xls" style="display: none;">
                    <button id="select_file_btn">选择文件</button>
                </div>
                <div id="file_info" class="file-info hidden"></div>
                <div id="file_previews"></div>
            </div>

            <!-- SQL查询区域 -->
            <div id="sql_query_section" class="hidden">
                <div id="db_connection_info" class="info-container" style="background-color: #e8f4fd; padding: 10px; border-radius: 5px; margin-bottom: 15px; border-left: 4px solid #3498db;">
                    <strong>已连接数据库:</strong> 
                    <span id="connected_db_name" style="color: #2980b9;">-</span>
                    | 
                    <strong>可用表:</strong> 
                    <span id="available_tables_list" style="margin-left: 10px;"></span>
                    <button id="refresh_tables_btn" style="margin-left: 10px; background-color: #3498db; color: white; border: none; border-radius: 3px; padding: 3px 8px; font-size: 12px;">刷新表</button>
                </div>

                <div class="form-group">
                    <label for="sql_query">SQL查询:</label>
                    <textarea id="sql_query" placeholder="输入您的SQL查询语句，例如：SELECT * FROM your_table LIMIT 10;"></textarea>
                </div>
                <button id="execute_sql_btn">执行SQL查询</button>
                <div id="sql_result_container" class="result-container" style="display: none;">
                    <h3 class="result-title">SQL查询结果</h3>
                    <div id="sql_result"></div>
                </div>
                <div id="sql_loading" class="loading">
                    <div class="spinner"></div>
                    <p>正在执行SQL查询，请稍候...</p>
                </div>
                <div id="db_connection_notice" class="warning">
                    ⚠️ 请先连接数据库
                </div>
            </div>
            
            <!-- 数据库连接弹窗 -->
            <div id="database_modal" class="modal">
                <div class="modal-content">
                    <span class="close-btn" id="close_db_modal">&times;</span>
                    <h2>数据库连接</h2>
                    
                    <div class="form-group">
                        <label>数据库类型:</label>
                        <select id="dbType">
                            <option value="mysql">MySQL</option>
                            <option value="postgresql">PostgreSQL</option>
                        </select>
                    </div>
                    
                    <div id="mysqlParams" class="db-params">
                        <label>主机:</label>
                        <input type="text" id="mysqlHost" placeholder="localhost" value="localhost">
                        <label>端口:</label>
                        <input type="number" id="mysqlPort" value="3306">
                        <label>用户名:</label>
                        <input type="text" id="mysqlUser" placeholder="root" value="root">
                        <label>密码:</label>
                        <input type="password" id="mysqlPassword" placeholder="password">
                        <label>数据库名:</label>
                        <input type="text" id="mysqlDatabase" placeholder="database">
                    </div>
                    
                    <div id="postgresqlParams" class="db-params" style="display:none;">
                        <label>主机:</label>
                        <input type="text" id="pgHost" placeholder="localhost" value="localhost">
                        <label>端口:</label>
                        <input type="number" id="pgPort" value="5432">
                        <label>用户名:</label>
                        <input type="text" id="pgUser" placeholder="postgres" value="postgres">
                        <label>密码:</label>
                        <input type="password" id="pgPassword" placeholder="password">
                        <label>数据库名:</label>
                        <input type="text" id="pgDatabase" placeholder="database">
                    </div>
                    
                    <button onclick="connectToDatabase()">连接数据库</button>
                    <div id="db_connection_result"></div>

                    <!-- 表列表区域 -->
                    <div id="tables_section" style="display: none; margin-top: 20px;">
                        <h3>数据库表列表</h3>
                        <div id="tables_list"></div>
                        <div id="table_preview" style="margin-top: 20px;"></div>
                    </div>
                </div>
            </div>
            
            <div class="form-group">
                <label for="data_description">数据描述:</label>
                <textarea id="data_description" placeholder="请描述您的数据集，包括字段信息、时间范围、数据量等..."></textarea>
            </div>
            
            <div class="tabs">
                <div class="tab active" data-tab="analysis">数据分析</div>
                <div class="tab" data-tab="insights">洞察生成</div>
                <div class="tab" data-tab="visualization">可视化建议</div>
            </div>
            
            <div id="analysis_tab" class="tab-content active">
                <div class="form-group">
                    <label for="question">分析问题:</label>
                    <textarea id="question" placeholder="您想了解什么？例如：哪个产品类别在第四季度表现最好？"></textarea>
                </div>
                <button class="execute-btn" data-tab="analysis">执行</button>
                <div class="loading" id="analysis_loading">
                    <div class="spinner"></div>
                    <p>正在处理中，请稍候...</p>
                </div>
                <div class="result-container" id="analysis_result_container">
                    <h3 class="result-title">分析结果</h3>
                    <div id="analysis_result"></div>
                </div>
            </div>
            
            <div id="insights_tab" class="tab-content">
                <p>点击"执行"按钮生成数据洞察</p>
                <button class="execute-btn" data-tab="insights">执行</button>
                <div class="loading" id="insights_loading">
                    <div class="spinner"></div>
                    <p>正在处理中，请稍候...</p>
                </div>
                <div class="result-container" id="insights_result_container">
                    <h3 class="result-title">洞察结果</h3>
                    <div id="insights_result"></div>
                </div>
            </div>
            
            <div id="visualization_tab" class="tab-content">
                <p>点击"执行"按钮获取可视化建议</p>
                <button class="execute-btn" data-tab="visualization">执行</button>
                <div class="loading" id="visualization_loading">
                    <div class="spinner"></div>
                    <p>正在处理中，请稍候...</p>
                </div>
                <div class="result-container" id="visualization_result_container">
                    <h3 class="result-title">可视化建议</h3>
                    <div id="visualization_result"></div>
                </div>
            </div>
        </div>
    </div>

    <script>
        let currentTab = 'analysis';
        let uploadedFile = null;
        let filePreviewData = "";
        let fileFullData = "";
        // 添加全局变量来跟踪数据库连接状态
        let isConnectedToDatabase = false;
        let currentDbInfo = null;
        let currentDataSource = 'file';
        
        // 页面加载完成后检查登录状态
        document.addEventListener('DOMContentLoaded', function() {
            checkLoginStatus();
            
            // 数据源按钮事件
            document.getElementById('file_upload_btn').addEventListener('click', function() {
                // 激活文件上传按钮
                document.querySelectorAll('.data-source-btn').forEach(btn => {
                    btn.classList.remove('active');
                });
                this.classList.add('active');
                
                // 显示文件上传区域，隐藏SQL查询区域
                document.getElementById('file_upload_section').style.display = 'block';
                // 隐藏SQL查询区域（如果数据库已连接，这可能会有问题）
                // 更好的做法是禁用这个按钮或者提示用户先断开数据库连接
                if (document.getElementById('tables_section').style.display !== 'none') {
                    alert('当前已连接数据库，如需切换回文件上传请先断开数据库连接');
                    return;
                }
                document.getElementById('sql_query_section').style.display = 'none';
                currentDataSource = 'file';
            });
            
            document.getElementById('database_connect_btn').addEventListener('click', function() {
                // 激活数据库连接按钮
                document.querySelectorAll('.data-source-btn').forEach(btn => {
                    btn.classList.remove('active');
                });
                this.classList.add('active');
                
                // 切换到SQL查询区域
                document.getElementById('file_upload_section').style.display = 'none';
                document.getElementById('sql_query_section').style.display = 'block';
                currentDataSource = 'database';
                
                // 显示连接提示
                document.getElementById('db_connection_notice').style.display = 'block';
                document.getElementById('sql_result_container').style.display = 'none';
                
                // 显示数据库连接弹窗
                document.getElementById('database_modal').style.display = 'block';
            });
            
            // 添加刷新表按钮事件监听
            document.getElementById('refresh_tables_btn').addEventListener('click', refreshTables);

            // 关闭弹窗事件
            document.getElementById('close_db_modal').addEventListener('click', function() {
                document.getElementById('database_modal').style.display = 'none';
            });
            
            // 点击弹窗外部关闭
            window.addEventListener('click', function(event) {
                const modal = document.getElementById('database_modal');
                if (event.target === modal) {
                    modal.style.display = 'none';
                }
            });

            // 在handleFileSelect函数之前添加SQL查询功能
            document.getElementById('execute_sql_btn').addEventListener('click', executeSqlQuery);

            // 添加执行SQL查询的函数
            async function executeSqlQuery() {
                const sqlQuery = document.getElementById('sql_query').value.trim();
                
                if (!sqlQuery) {
                    alert('请输入SQL查询语句');
                    return;
                }
                
                // 显示加载动画，隐藏结果
                document.getElementById('sql_loading').style.display = 'block';
                // 显示加载状态
                document.getElementById('sql_result').innerHTML = '<p>正在执行查询...</p>';
                document.getElementById('sql_result_container').style.display = 'none';
                
                try {
                    const response = await fetch('/execute_sql', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json'
                        },
                        body: JSON.stringify({
                            sql_query: sqlQuery
                        }),
                        credentials: 'same-origin'
                    });
                    
                    const result = await response.json();
                    
                    if (result.success) {
                        // 生成表格HTML
                        let tableHtml = '<table class="preview-table-data"><thead><tr>';
                        
                        // 添加表头
                        if (result.columns && result.columns.length > 0) {
                            result.columns.forEach(col => {
                                tableHtml += `<th>${col}</th>`;
                            });
                            tableHtml += '</tr></thead><tbody>';
                            
                            // 添加数据行
                            if (result.data && result.data.length > 0) {
                                result.data.forEach(row => {
                                    tableHtml += '<tr>';
                                    row.forEach(cell => {
                                        tableHtml += `<td>${cell}</td>`;
                                    });
                                    tableHtml += '</tr>';
                                });
                            } else {
                                tableHtml += '<tr><td colspan="' + result.columns.length + '">查询结果为空</td></tr>';
                            }
                            
                            tableHtml += '</tbody></table>';
                        } else {
                            tableHtml = '<p>没有返回数据列</p>';
                        }
                        
                        document.getElementById('sql_result').innerHTML = tableHtml;
                        document.getElementById('sql_result_container').style.display = 'block';
                    } else {
                        document.getElementById('sql_result').innerHTML = `<p style="color:red;">SQL查询错误: ${result.error}</p>`;
                        document.getElementById('sql_result_container').style.display = 'block';
                    }
                } catch (error) {
                    document.getElementById('sql_result').innerHTML = `<p style="color:red;">执行SQL查询时发生错误: ${error.message}</p>`;
                    document.getElementById('sql_result_container').style.display = 'block';
                } finally {
                    document.getElementById('sql_loading').style.display = 'none';
                }
            }
        });
        
        // 登录相关事件监听
        document.getElementById('login_btn').addEventListener('click', login);
        document.getElementById('register_btn').addEventListener('click', register);
        document.getElementById('show_register').addEventListener('click', function(e) {
            e.preventDefault();
            document.getElementById('login_form').classList.add('hidden');
            document.getElementById('register_form').classList.remove('hidden');
        });
        document.getElementById('show_login').addEventListener('click', function(e) {
            e.preventDefault();
            document.getElementById('register_form').classList.add('hidden');
            document.getElementById('login_form').classList.remove('hidden');
        });
        document.getElementById('logout_link').addEventListener('click', logout);
        
        // 文件上传相关事件
        document.getElementById('select_file_btn').addEventListener('click', function() {
            document.getElementById('data_file').click();
        });
        
        document.getElementById('data_file').addEventListener('change', handleFileSelect);
        
        // 清空文件选择时隐藏预览区域
        document.getElementById('data_file').addEventListener('click', function() {
            setTimeout(() => {
                if (document.getElementById('data_file').files.length === 0) {
                    document.getElementById('file_info').classList.add('hidden');
                    document.getElementById('file_previews').innerHTML = '';
                }
            }, 100);
        });

        // 拖拽上传功能
        const dropZone = document.getElementById('drop_zone');
        const fileInput = document.getElementById('data_file');
        const selectFileBtn = document.getElementById('select_file_btn');
        dropZone.addEventListener('dragover', function(e) {
            e.preventDefault();
            dropZone.style.borderColor = '#3498db';
            dropZone.style.backgroundColor = '#e3f2fd';
        });
        
        dropZone.addEventListener('dragleave', function(e) {
            e.preventDefault();
            dropZone.style.borderColor = '#ccc';
            dropZone.style.backgroundColor = '#fafafa';
        });
        
        dropZone.addEventListener('drop', function(e) {
            e.preventDefault();
            dropZone.style.borderColor = '#ccc';
            dropZone.style.backgroundColor = '#fafafa';
            
            if (e.dataTransfer.files.length) {
                document.getElementById('data_file').files = e.dataTransfer.files;
                handleFileSelect();
            }
        });

        // 功能相关事件监听
        document.querySelectorAll('.execute-btn').forEach(btn => {
            btn.addEventListener('click', executeAction);
        });
        
        // Tab切换
        document.querySelectorAll('.tab').forEach(tab => {
            tab.addEventListener('click', () => {
                // 更新活动tab
                document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
                tab.classList.add('active');
                
                // 显示对应内容
                const tabName = tab.getAttribute('data-tab');
                currentTab = tabName;
                document.querySelectorAll('.tab-content').forEach(content => {
                    content.classList.remove('active');
                });
                document.getElementById(`${tabName}_tab`).classList.add('active');
            });
        });
        
        // 添加一个标志来跟踪是否正在执行任务
        let isExecuting = false;
        
        // 处理文件选择
        async function handleFileSelect() {
            const fileInput = document.getElementById('data_file');
            if (fileInput.files.length === 0) return;
            
            const files = Array.from(fileInput.files);
            const filePreviewsContainer = document.getElementById('file_previews');
            filePreviewsContainer.innerHTML = '';
            
            // 显示文件信息
            document.getElementById('file_info').classList.remove('hidden');
            const fileInfo = files.map(file => 
                `<strong>已选择文件:</strong> ${file.name}<br>
                <strong>文件大小:</strong> ${(file.size / 1024).toFixed(2)} KB<br>
                <strong>文件类型:</strong> ${file.type || '未知'}<br>`
            ).join('<hr>');
            document.getElementById('file_info').innerHTML = fileInfo;
            
             // 预览每个文件内容
            for (let i = 0; i < files.length; i++) {
                const file = files[i];
                const filePreviewContainer = document.createElement('div');
                filePreviewContainer.className = 'file-preview-container';
                filePreviewContainer.id = `file_preview_${i}`;
                filePreviewsContainer.appendChild(filePreviewContainer);

                // 立即显示预览容器
                filePreviewContainer.classList.remove('hidden');

                // 预览文件内容
                await previewFile(file, i);
            }
        }
        
        // 预览单个文件内容
        async function previewFile(file, index) {
            const previewContainer = document.getElementById(`file_preview_${index}`);
            previewContainer.innerHTML = '<p>正在加载预览...</p>';

            if (!file.name.endsWith('.csv') && !file.name.endsWith('.xlsx') && !file.name.endsWith('.xls')) {
                previewContainer.innerHTML = '<p>不支持的文件格式，仅支持 CSV 和 Excel 文件</p>';
                return;
            }
            
            const formData = new FormData();
            formData.append('file', file);
            
            try {
                const response = await fetch('/preview_file', {
                    method: 'POST',
                    body: formData
                });
                
                const result = await response.json();
                if (result.success) {
                    previewContainer.innerHTML = `
                        <h4>预览: ${file.name}</h4>
                        <div class="table-container">
                            ${result.preview}
                        </div>
                    `;
                } else {
                    previewContainer.innerHTML = `<p>预览文件时出错 (${file.name}): ${result.error}</p>`;
                }
            } catch (error) {
                previewContainer.innerHTML = `<p>预览文件时出错 (${file.name}): ${error.message}</p>`;
            }
        }
        
        // 获取多文件预览数据
        async function getMultiFilePreview() {
            const filePreviews = document.querySelectorAll('.file-preview-container');
            let previewData = '';
            
            filePreviews.forEach((preview, index) => {
                if (!preview.classList.contains('hidden')) {
                    const fileName = preview.querySelector('h4')?.textContent?.replace('预览: ', '') || `文件${index + 1}`;
                    previewData += `\n--- ${fileName} ---\n${preview.innerHTML}\n`;
                }
            });
            
            return previewData;
        }

        // 获取多文件完整数据
        async function getMultiFileFullData() {
            const fileInput = document.getElementById('data_file');
            if (!fileInput.files.length) return '';
            
            let fullData = '';
            const files = Array.from(fileInput.files);
            
            for (let i = 0; i < files.length; i++) {
                const file = files[i];
                const formData = new FormData();
                formData.append('file', file);
                formData.append('get_full_data', 'true');
                
                try {
                    const response = await fetch('/preview_file', {
                        method: 'POST',
                        body: formData
                    });
                    
                    const result = await response.json();
                    if (result.success) {
                        fullData += `\n--- ${file.name} ---\n${result.full_data}\n`;
                    }
                } catch (error) {
                    console.error(`获取文件 ${file.name} 完整数据时出错:`, error);
                }
            }
            
            return fullData;
        }

        // 更新数据库连接信息显示
        function updateDatabaseConnectionInfo(dbName, tables) {
            document.getElementById('connected_db_name').textContent = dbName;
        
            // 构建表列表HTML，包含悬浮提示
            const dbInfoContainer = document.getElementById('db_connection_info');
            let tablesHTML = '<div style="margin-top: 8px; font-size: 12px;">';
            tables.forEach(table => {
                const columns = tableColumns[table] || [];
                const columnsText = columns.length > 0 
                    ? columns.join(', ') 
                    : '加载中...';
                    
                tablesHTML += `
                    <span class="table-info-tooltip" style="display: inline-block; margin: 0 2px;">
                        <span style="background-color: #3498db; color: white; padding: 2px 6px; border-radius: 4px; cursor: pointer;">${table}</span>
                        <span class="tooltip-text">
                            <strong>表: ${table}</strong><br>
                            <strong>字段:</strong><br>
                            ${columns.map(col => `• ${col}`).join('<br>')}
                        </span>
                    </span>
                `;
            });
            document.getElementById('tables_detail_info').innerHTML = tablesHTML;
            
            // 创建或更新表列表显示区域
            let tableListElement = document.getElementById('available_tables_list');
            if (!tableListElement) {
                // 创建表列表显示区域
                tableListElement = document.createElement('span');
                tableListElement.id = 'available_tables_list';
                tableListElement.style.marginLeft = '10px';
                
                // 插入到数据库连接信息之后
                const dbInfoContainer = document.getElementById('db_connection_info');
                dbInfoContainer.appendChild(tableListElement);
            }
            tablesContainer.innerHTML = tablesHTML;
            tablesContainer.title = `${tables.length} 个表: ${tables.join(', ')}`;
        }

        // 数据库连接功能
        async function connectToDatabase() {
            const dbType = document.getElementById('dbType').value;
            let connectionParams = {};

            if (dbType === 'mysql') {
                connectionParams = {
                    host: document.getElementById('mysqlHost').value || 'localhost',
                    port: parseInt(document.getElementById('mysqlPort').value) || 3306,
                    user: document.getElementById('mysqlUser').value || 'root',
                    password: document.getElementById('mysqlPassword').value,
                    database: document.getElementById('mysqlDatabase').value
                };
            } else if (dbType === 'postgresql') {
                connectionParams = {
                    host: document.getElementById('pgHost').value || 'localhost',
                    port: parseInt(document.getElementById('pgPort').value) || 5432,
                    user: document.getElementById('pgUser').value || 'postgres',
                    password: document.getElementById('pgPassword').value,
                    database: document.getElementById('pgDatabase').value
                };
            }

            // 验证必填字段
            if (!connectionParams.user || !connectionParams.password || !connectionParams.database) {
                alert('请填写完整数据库连接信息');
                return;
            }

            try {
                const response = await fetch('/connect_db', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({
                        db_type: dbType,
                        connection_params: connectionParams
                    })
                });
                
                const data = await response.json();
                const resultDiv = document.getElementById('db_connection_result');
                
                if (data.success) {
                    resultDiv.innerHTML = '<p style="color: green;">数据库连接成功！</p>';

                    // 设置数据库连接状态
                    isConnectedToDatabase = true;
                    currentDbInfo = {
                        type: data.db_type,
                        params: connectionParams
                    };

                    // 获取所有表的列信息
                    const tableColumns = {};
                    for (const table of data.tables) {
                        try {
                            const columnsResponse = await fetch('/get_table_columns', {
                                method: 'POST',
                                headers: {
                                    'Content-Type': 'application/json',
                                },
                                body: JSON.stringify({
                                    table_name: table
                                }),
                                credentials: 'same-origin'
                            });
                            
                            const columnsResult = await columnsResponse.json();
                            if (columnsResult.success) {
                                tableColumns[table] = columnsResult.columns;
                            } else {
                                console.error(`获取表 ${table} 列信息失败:`, columnsResult.error);
                                tableColumns[table] = ['获取失败'];
                            }
                        } catch (error) {
                            console.error(`获取表 ${table} 列信息时出错:`, error);
                            tableColumns[table] = ['获取失败'];
                        }
                    }
                    
                    // 更新数据库连接信息显示
                    updateDatabaseConnectionInfo(currentDbInfo.params.database, data.tables, tableColumns);

                    // 显示表列表区域
                    document.getElementById('tables_section').style.display = 'block';
                    
                    // 隐藏文件上传区域
                    document.getElementById('file_upload_section').style.display = 'none';
                    
                    // 显示SQL查询区域
                    document.getElementById('sql_query_section').style.display = 'block';

                    // 隐藏连接提示
                    document.getElementById('db_connection_notice').style.display = 'none';

                    // 显示表列表
                    displayTables(data.tables, data.db_type);

                    // 3秒后自动关闭弹窗
                    // setTimeout(() => {
                    //     document.getElementById('database_modal').style.display = 'none';
                    //     resultDiv.innerHTML = '';
                    // }, 3000);

                    // 显示表列表区域
                    document.getElementById('tables_section').style.display = 'block';
                    
                     // 隐藏文件上传区域
                    document.getElementById('file_upload_section').style.display = 'none';
                    
                    // 显示SQL查询区域
                    document.getElementById('sql_query_section').style.display = 'block';

                    // 显示表列表
                    displayTables(data.tables, data.db_type);
                } else {
                    resultDiv.innerHTML = `<p style="color: red;">连接失败: ${data.error}</p>`;
                    document.getElementById('tables_section').style.display = 'none';
                }
            } catch (error) {
                console.error('Error:', error);
                document.getElementById('db_connection_result').innerHTML = `<p style="color: red;">连接失败: ${error}</p>`;
                document.getElementById('tables_section').style.display = 'none';
            }
        }

        // 显示对应的数据库参数输入框
        document.getElementById('dbType').addEventListener('change', function() {
            const dbType = this.value;
            document.getElementById('mysqlParams').style.display = 'none';
            document.getElementById('postgresqlParams').style.display = 'none';
            document.getElementById(dbType + 'Params').style.display = 'block';
        });

        // 显示表列表
        function displayTables(tables, dbType) {
            const tablesListDiv = document.getElementById('tables_list');
            
            if (tables.length === 0) {
                tablesListDiv.innerHTML = '<p>数据库中没有表</p>';
                return;
            }
            
            let html = '<div style="display: flex; flex-wrap: wrap; gap: 10px;">';
            tables.forEach(table => {
                html += `<button class="table-btn" onclick="previewTable('${table}')">${table}</button>`;
            });
            html += '</div>';
            
            tablesListDiv.innerHTML = html;
        }

        // 预览表数据
        async function previewTable(tableName) {
            const previewDiv = document.getElementById('table_preview');
            previewDiv.innerHTML = '<p>正在加载表数据...</p>';
            
            try {
                const response = await fetch('/preview_table', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({
                        table_name: tableName
                    })
                });
                
                const data = await response.json();
                
                if (data.success) {
                    previewDiv.innerHTML = `
                        <h4>表 ${tableName} 的前10条数据：</h4>
                        <div class="table-container">
                            ${data.preview}
                        </div>
                    `;
                } else {
                    previewDiv.innerHTML = `<p style="color: red;">加载表数据失败: ${data.error}</p>`;
                }
            } catch (error) {
                previewDiv.innerHTML = `<p style="color: red;">加载表数据时出错: ${error.message}</p>`;
            }
        }

        // 刷新表列表功能
        async function refreshTables() {
            if (!currentDbInfo) {
                alert('请先连接数据库');
                return;
            }

            try {
                const response = await fetch('/connect_db', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({
                        db_type: currentDbInfo.type,
                        connection_params: currentDbInfo.params
                    })
                });

                const data = await response.json();

                if (data.success) {
                    // 获取所有表的列信息
                    const tableColumns = {};
                    for (const table of data.tables) {
                        try {
                            const columnsResponse = await fetch('/get_table_columns', {
                                method: 'POST',
                                headers: {
                                    'Content-Type': 'application/json',
                                },
                                body: JSON.stringify({
                                    table_name: table
                                }),
                                credentials: 'same-origin'
                            });
                            
                            const columnsResult = await columnsResponse.json();
                            if (columnsResult.success) {
                                tableColumns[table] = columnsResult.columns;
                            } else {
                                console.error(`获取表 ${table} 列信息失败:`, columnsResult.error);
                                tableColumns[table] = ['获取失败'];
                            }
                        } catch (error) {
                            console.error(`获取表 ${table} 列信息时出错:`, error);
                            tableColumns[table] = ['获取失败'];
                        }
                    }

                    // 更新表信息显示
                    updateDatabaseConnectionInfo(currentDbInfo.params.database, data.tables, tableColumns);
                   
                    // 更新表列表
                    displayTables(data.tables, data.db_type);
                    alert('表列表已刷新');
                } else {
                    alert('刷新表列表失败: ' + data.error);
                }
            } catch (error) {
                console.error('刷新表列表错误:', error);
                alert('刷新表列表时发生错误');
            }
        }

        // 关闭弹窗时清空表数据
        document.getElementById('close_db_modal').addEventListener('click', function() {
            document.getElementById('database_modal').style.display = 'none';
            // 只有在没有成功连接数据库的情况下才重新显示文件上传区域
            // 如果已经连接过数据库，在整个会话期间保持SQL区域可见
            const isConnected = document.getElementById('tables_section').style.display !== 'none';
            if(!isConnected) {
                document.getElementById('file_upload_section').style.display = 'block';
                document.getElementById('sql_query_section').style.display = 'none';
            }
            document.getElementById('tables_section').style.display = 'none';
            document.getElementById('tables_list').innerHTML = '';
            document.getElementById('table_preview').innerHTML = '';
            document.getElementById('db_connection_result').innerHTML = '';
        });
        
        // 检查登录状态
        async function checkLoginStatus() {
            try {
                const response = await fetch('/check_login', {
                    method: 'GET',
                    credentials: 'same-origin'
                });
                const result = await response.json();
                
                if (result.logged_in) {
                    document.getElementById('auth_section').classList.add('hidden');
                    document.getElementById('main_app').classList.remove('hidden');
                    document.getElementById('username_display').textContent = result.username;
                } else {
                    document.getElementById('auth_section').classList.remove('hidden');
                    document.getElementById('main_app').classList.add('hidden');
                    if (result.db_unavailable) {
                        document.getElementById('db_warning').classList.remove('hidden');
                    }
                }
            } catch (error) {
                console.error('检查登录状态时出错:', error);
            }
        }
        
        // 用户登录
        async function login() {
            const username = document.getElementById('login_username').value;
            const password = document.getElementById('login_password').value;
            
            if (!username || !password) {
                alert('请输入用户名和密码');
                return;
            }
            
            try {
                const response = await fetch('/login', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({username: username, password: password}),
                    credentials: 'same-origin'
                });
                
                const result = await response.json();
                if (result.success) {
                    document.getElementById('auth_section').classList.add('hidden');
                    document.getElementById('main_app').classList.remove('hidden');
                    document.getElementById('username_display').textContent = username;
                    alert('登录成功！');
                } else {
                    alert('登录失败: ' + result.error);
                }
            } catch (error) {
                alert('登录过程中发生错误: ' + error.message);
            }
        }
        
        // 用户注册
        async function register() {
            const username = document.getElementById('register_username').value;
            const password = document.getElementById('register_password').value;
            
            if (!username || !password ) {
                alert('请填写所有字段');
                return;
            }
            
            try {
                const response = await fetch('/register', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({
                        username: username, 
                        password: password
                    }),
                    credentials: 'same-origin'
                });
                
                const result = await response.json();
                if (result.success) {
                    alert('注册成功！现在可以登录了。');
                    document.getElementById('register_form').classList.add('hidden');
                    document.getElementById('login_form').classList.remove('hidden');
                } else {
                    alert('注册失败: ' + result.error);
                }
            } catch (error) {
                alert('注册过程中发生错误: ' + error.message);
            }
        }
        
        // 用户登出
        async function logout() {
            try {
                const response = await fetch('/logout', {
                    method: 'POST',
                    credentials: 'same-origin'
                });
                
                const result = await response.json();
                if (result.success) {
                    document.getElementById('auth_section').classList.remove('hidden');
                    document.getElementById('main_app').classList.add('hidden');
                    document.getElementById('login_form').classList.remove('hidden');
                    document.getElementById('register_form').classList.add('hidden');
                    document.getElementById('login_username').value = '';
                    document.getElementById('login_password').value = '';
                    // 清除文件
                    document.getElementById('data_file').value = '';
                    document.getElementById('file_info').classList.add('hidden');
                    document.getElementById('file_previews').innerHTML = '';
                    document.getElementById('data_description').value = '';
                    document.getElementById('question').value = '';
                }
            } catch (error) {
                alert('登出过程中发生错误: ' + error.message);
            }
        }
        
        // 执行分析操作
        async function executeAction(event) {
            const tab = event.target.getAttribute('data-tab');
            
            // 检查是否有其他任务正在执行
            if (isExecuting) {
                alert('已有其他tab在运行，请稍后');
                return;
            }

            const dataDescription = document.getElementById('data_description').value;
            if (!dataDescription) {
                alert('请输入数据描述');
                return;
            }
            
            // 设置执行状态
            isExecuting = true;

            // 显示对应的加载动画
            document.getElementById(`${tab}_loading`).style.display = 'block';
            document.getElementById(`${tab}_result_container`).style.display = 'none';
            
            try {
                let url, body;
                
                switch(tab) {
                    case 'analysis':
                        const question = document.getElementById('question').value;
                        if (!question) {
                            alert('请输入分析问题');
                            return;
                        }
                        url = '/analyze';
                        body = JSON.stringify({
                            data_description: dataDescription, 
                            question: question,
                            file_preview: await getMultiFilePreview(),
                            file_full_data: await getMultiFileFullData()
                        });
                        break;
                    case 'insights':
                        url = '/insights';
                        body = JSON.stringify({
                            data_description: dataDescription,
                            file_preview: await getMultiFilePreview(),
                            file_full_data: await getMultiFileFullData()
                        });
                        break;
                    case 'visualization':
                        url = '/visualize';
                        body = JSON.stringify({
                            data_description: dataDescription,
                            file_preview: await getMultiFilePreview(),
                            file_full_data: await getMultiFileFullData()
                        });
                        break;
                }
                
                const response = await fetch(url, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: body,
                    credentials: 'same-origin'
                });
                
                const result = await response.json();
                document.getElementById(`${tab}_result`).innerHTML = '<div style="white-space: pre-wrap; font-family: monospace;">' + result.result + '</div>';
                document.getElementById(`${tab}_result_container`).style.display = 'block';
            } catch (error) {
                document.getElementById(`${tab}_result`).innerHTML = '<p style="color:red;">处理过程中发生错误: ' + error.message + '</p>';
                document.getElementById(`${tab}_result_container`).style.display = 'block';
            } finally {
                // 隐藏加载动画
                document.getElementById(`${tab}_loading`).style.display = 'none';
                // 重置执行状态
                isExecuting = false;
            }
        }
    </script>
</body>
</html>
"""


@app.route("/")
def home():
    return render_template_string(HTML_TEMPLATE)

@app.route('/static/<path:filename>')
def static_files(filename):
    return send_from_directory('static', filename)

@app.route("/check_login")
def check_login():
    if "username" in session:
        return jsonify({"logged_in": True, "username": session["username"]})
    else:
        return jsonify({"logged_in": False, "db_unavailable": not db_available})


@app.route("/register", methods=["POST"])
def register():
    global users_memory
    try:
        data = request.get_json()
        if not data:
            return jsonify({"success": False, "error": "无效的请求数据"}), 400

        username = data.get("username")
        password = data.get("password")

        if not username or not password:
            return jsonify({"success": False, "error": "所有字段都是必填的"}), 400

        # 检查用户名是否已存在
        if db_available:
            try:
                connection = pymysql.connect(**DB_CONFIG)
                try:
                    with connection.cursor() as cursor:
                        cursor.execute(
                            "SELECT * FROM users WHERE is_deleted = 0 and user_name=%s",
                            (username,),
                        )
                        existing_user = cursor.fetchone()

                        if existing_user:
                            return (
                                jsonify({"success": False, "error": "用户名已存在"}),
                                400,
                            )

                        # 创建新用户（不使用密码哈希）
                        cursor.execute(
                            "INSERT INTO users (user_name, password) VALUES (%s, %s)",
                            (username, password),
                        )
                        connection.commit()
                        return jsonify({"success": True})
                finally:
                    connection.close()
            except Exception as e:
                return (
                    jsonify({"success": False, "error": f"数据库操作失败: {str(e)}"}),
                    500,
                )
        else:
            # 使用内存存储
            if username in users_memory:
                return jsonify({"success": False, "error": "用户名已存在"}), 400

            users_memory[username] = {"password": password}
            return jsonify({"success": True})
    except Exception as e:
        return (
            jsonify({"success": False, "error": f"注册过程中发生错误: {str(e)}"}),
            500,
        )


@app.route("/login", methods=["POST"])
def login():
    global agent, users_memory
    try:
        data = request.get_json()
        if not data:
            return jsonify({"success": False, "error": "无效的请求数据"}), 400

        username = data.get("username")
        password = data.get("password")

        if not username or not password:
            return jsonify({"success": False, "error": "用户名和密码不能为空"}), 400

        # 验证用户（不使用密码哈希）
        api_key = None
        if db_available:
            try:
                connection = pymysql.connect(**DB_CONFIG)
                try:
                    with connection.cursor() as cursor:
                        cursor.execute(
                            "SELECT user_id, password FROM users WHERE is_deleted = 0 and user_name=%s",
                            (username,),
                        )
                        user = cursor.fetchone()

                        if user and user[1] == password:  # user[1] 是password字段
                            user_id = user[0]  # user[0] 是user_id字段

                            # 记录登录日志
                            cursor.execute(
                                "INSERT INTO user_login_log (user_id, ip_address, user_agent) VALUES (%s, %s, %s)",
                                (
                                    user_id,
                                    request.remote_addr,
                                    request.headers.get("User-Agent", ""),
                                ),
                            )
                            connection.commit()

                            session["username"] = username
                            session["user_id"] = user_id  # 存储用户ID

                            # 初始化agent
                            agent = QwenDataAnalysisAgent(
                                api_key="sk-bd57e9a453fd4b1e9eb491d67fe8d513"
                            )  # 使用固定api_key
                            return jsonify({"success": True})
                        else:
                            return (
                                jsonify(
                                    {"success": False, "error": "用户名或密码错误"}
                                ),
                                401,
                            )
                finally:
                    connection.close()
            except Exception as e:
                return (
                    jsonify({"success": False, "error": f"数据库操作失败: {str(e)}"}),
                    500,
                )
        else:
            # 使用内存存储
            if (
                username in users_memory
                and users_memory[username]["password"] == password
            ):
                session["username"] = username
                session["user_id"] = username  # 在内存模式下使用用户名作为ID
                # 初始化agent
                agent = QwenDataAnalysisAgent(
                    api_key="sk-bd57e9a453fd4b1e9eb491d67fe8d513"
                )
                return jsonify({"success": True})
            else:
                return jsonify({"success": False, "error": "用户名或密码错误"}), 401
    except Exception as e:
        return (
            jsonify({"success": False, "error": f"登录过程中发生错误: {str(e)}"}),
            500,
        )


@app.route("/logout", methods=["POST"])
def logout():
    global agent
    try:
        session.pop("username", None)
        agent = None
        return jsonify({"success": True})
    except Exception as e:
        return (
            jsonify({"success": False, "error": f"登出过程中发生错误: {str(e)}"}),
            500,
        )


@app.route("/preview_file", methods=["POST"])
def preview_file():
    try:
        if "file" not in request.files:
            return jsonify({"success": False, "error": "没有上传文件"}), 400

        file = request.files["file"]
        if file.filename == "":
            return jsonify({"success": False, "error": "未选择文件"}), 400

        try:
            # 读取文件内容
            if file.filename.endswith(".csv"):
                # 读取CSV文件
                content = file.read().decode("utf-8")
                df = pd.read_csv(StringIO(content))
            elif file.filename.endswith((".xlsx", ".xls")):
                # 读取Excel文件
                content = file.read()
                df = pd.read_excel(BytesIO(content))
            else:
                return jsonify({"success": False, "error": "不支持的文件格式"}), 400

            # 生成预览HTML
            preview_html = df.head(10).to_html(
                classes="table table-striped", escape=False, index=False
            )
            full_data_description = f"""
            数据概览：
            - 总行数：{len(df)}
            - 总列数：{len(df.columns)}
            - 列名：{', '.join(df.columns.tolist())}
            - 数据类型：{dict(df.dtypes)}
            """
            # 添加数值列统计信息
            numeric_df = df.select_dtypes(include=[np.number])
            if not numeric_df.empty:
                full_data_description += f"""
            - 数值列统计信息：
            {numeric_df.describe().to_string() if not numeric_df.empty else '无数值列'}
            """
                
            # 如果有非数值列，也添加到描述中
            non_numeric_cols = df.select_dtypes(exclude=[np.number])
            if not non_numeric_cols.empty and len(non_numeric_cols.columns) > 0:
                full_data_description += f"""
            - 非数值列示例：
            {non_numeric_cols.head().to_string() if len(non_numeric_cols) > 0 else '无非数值列'}
            """
            return jsonify(
                {
                    "success": True,
                    "preview": preview_html,
                    "full_data": full_data_description.strip(),
                }
            )

        except Exception as e:
            return (
                jsonify({"success": False, "error": f"解析文件时出错: {str(e)}"}),
                500,
            )
    except Exception as e:
        return (
            jsonify({"success": False, "error": f"处理文件上传时出错: {str(e)}"}),
            500,
        )

@app.route("/preview_table", methods=["POST"])
def preview_table():
    global agent
    if not agent:
        return jsonify({"success": False, "error": "请先登录"}), 401

    try:
        data = request.get_json()
        table_name = data.get('table_name')
        
        if not table_name:
            return jsonify({"success": False, "error": "表名不能为空"}), 400
        
        # 获取当前数据库连接信息
        db_info = session.get('current_db')
        if not db_info:
            return jsonify({"success": False, "error": "请先连接数据库"}), 400
        
        # 连接数据库
        conn, db_type = connect_to_database(db_info['type'], db_info['params'])
        if not conn:
            return jsonify({"success": False, "error": "数据库连接失败"}), 500
        
        try:
            # 查询表数据
            cursor = conn.cursor()
            cursor.execute(f"SELECT * FROM {table_name} LIMIT 10")
            results = cursor.fetchall()
            
            # 获取列名
            if db_type == 'mysql':
                cursor.execute(f"DESCRIBE {table_name}")
                columns = [row[0] for row in cursor.fetchall()]
            else:  # postgresql
                cursor.execute(f"""
                    SELECT column_name 
                    FROM information_schema.columns 
                    WHERE table_name = '{table_name}' 
                    ORDER BY ordinal_position
                """)
                columns = [row[0] for row in cursor.fetchall()]
            
            # 创建DataFrame用于生成HTML
            df = pd.DataFrame(results, columns=columns)
            preview_html = df.to_html(classes='preview-table-data', escape=False, index=False)
            
            return jsonify({
                "success": True,
                "preview": preview_html,
                "table_name": table_name
            })
            
        except Exception as e:
            return jsonify({"success": False, "error": f"查询表数据失败: {str(e)}"}), 500
        finally:
            conn.close()
            
    except Exception as e:
        return jsonify({"success": False, "error": f"处理请求时出错: {str(e)}"}), 500
    
@app.route('/connect_db', methods=['POST'])
def connect_db():
    global agent
    if not agent:
        return jsonify({"success": False, "error": "请先登录"}), 401

    data = request.json
    db_type = data.get('db_type')
    connection_params = data.get('connection_params')
    
    conn, connected_db_type = connect_to_database(db_type, connection_params)
    
    if conn:
        try:
            tables = get_database_tables(conn, connected_db_type)
            session['current_db'] = {
                'type': connected_db_type,
                'params': connection_params,
                'database_name': connection_params['database']
            }
            conn.close()
            return jsonify({
                'success': True, 
                'tables': tables, 
                'message': f'{db_type}数据库连接成功',
                'db_type': connected_db_type,
                'database_name': connection_params['database']
            })
        except Exception as e:
            conn.close()
            return jsonify({'success': False, 'error': f'获取表信息失败: {str(e)}'})
    else:
        return jsonify({'success': False, 'error': '数据库连接失败'})

@app.route('/get_table_columns', methods=['POST'])
def get_table_columns():
    global agent
    if not agent:
        return jsonify({"success": False, "error": "请先登录"}), 401

    try:
        data = request.get_json()
        table_name = data.get('table_name')
        
        if not table_name:
            return jsonify({"success": False, "error": "表名不能为空"}), 400
        
        # 获取当前数据库连接信息
        db_info = session.get('current_db')
        if not db_info:
            return jsonify({"success": False, "error": "请先连接数据库"}), 400
        
        # 连接数据库
        conn, db_type = connect_to_database(db_info['type'], db_info['params'])
        if not conn:
            return jsonify({"success": False, "error": "数据库连接失败"}), 500
        
        try:
            columns = get_table_columns_func(conn, db_type, table_name)
            return jsonify({
                "success": True,
                "columns": columns,
                "table_name": table_name
            })
        except Exception as e:
            return jsonify({"success": False, "error": f"获取表列信息失败: {str(e)}"}), 500
        finally:
            conn.close()
            
    except Exception as e:
        return jsonify({"success": False, "error": f"处理请求时出错: {str(e)}"}), 500

# 重命名原始函数以避免冲突
def get_table_columns_func(conn, db_type, table_name):
    """获取指定表的列名"""
    cursor = conn.cursor()
    
    if db_type == 'mysql':
        cursor.execute(f"DESCRIBE {table_name};")
        columns = [row[0] for row in cursor.fetchall()]
    elif db_type == 'postgresql':
        cursor.execute(f"SELECT column_name FROM information_schema.columns WHERE table_name = '{table_name}';")
        columns = [row[0] for row in cursor.fetchall()]
    
    return columns

@app.route("/execute_sql", methods=["POST"])
def execute_sql():
    global agent
    if not agent:
        return jsonify({"success": False, "error": "请先登录"}), 401

    try:
        data = request.get_json()
        sql_query = data.get("sql_query")
        
        if not sql_query:
            return jsonify({"success": False, "error": "SQL查询语句不能为空"}), 400
        
        # 获取当前数据库连接信息
        db_info = session.get('current_db')
        if not db_info:
            return jsonify({"success": False, "error": "请先连接数据库"}), 400
        
        # 连接数据库
        conn, db_type = connect_to_database(db_info['type'], db_info['params'])
        if not conn:
            return jsonify({"success": False, "error": "数据库连接失败"}), 500
        
        try:
            # 执行SQL查询
            cursor = conn.cursor()
            cursor.execute(sql_query)
            
            # 获取列名
            columns = [desc[0] for desc in cursor.description]
            
            # 获取数据
            rows = cursor.fetchall()
            
            # 将数据转换为可序列化的格式
            serializable_rows = []
            for row in rows:
                serializable_row = []
                for cell in row:
                    if isinstance(cell, (datetime,)):
                        serializable_row.append(str(cell))
                    else:
                        serializable_row.append(cell)
                serializable_rows.append(serializable_row)
            
            return jsonify({
                "success": True,
                "columns": columns,
                "data": serializable_rows,
                "row_count": len(rows)
            })
            
        except Exception as e:
            return jsonify({"success": False, "error": f"SQL执行错误: {str(e)}"}), 500
        finally:
            conn.close()
            
    except Exception as e:
        return jsonify({"success": False, "error": f"处理请求时出错: {str(e)}"}), 500

@app.route("/analyze", methods=["POST"])
def analyze_data():
    global agent
    if not agent:
        return jsonify({"result": "请先登录"}), 401

    try:
        data = request.get_json()
        if not data:
            return jsonify({"result": "无效的请求数据"}), 400

        data_description = data.get("data_description")
        question = data.get("question")
        file_preview = data.get("file_preview", "")
        file_full_data = data.get("file_full_data", "")

        if not data_description or not question:
            return jsonify({"result": "数据描述和问题不能为空"}), 400

        # 如果有完整文件数据，则将其合并到数据描述中
        full_data_description = data_description
        if file_full_data:
            full_data_description = (
                f"{data_description}\n\n完整文件数据概览:\n{file_full_data}"
            )

        try:
            result = agent.analyze_data(full_data_description, question)
            return jsonify({"result": result})
        except Exception as e:
            return jsonify({"result": f"分析过程中发生错误: {str(e)}"}), 500
    except Exception as e:
        return jsonify({"result": f"处理请求时发生错误: {str(e)}"}), 500


@app.route("/insights", methods=["POST"])
def generate_insights():
    global agent
    if not agent:
        return jsonify({"result": "请先登录"}), 401

    try:
        data = request.get_json()
        if not data:
            return jsonify({"result": "无效的请求数据"}), 400

        data_description = data.get("data_description")
        file_preview = data.get("file_preview", "")
        file_full_data = data.get("file_full_data", "")

        if not data_description:
            return jsonify({"result": "数据描述不能为空"}), 400

        # 如果有完整文件数据，则将其合并到数据描述中
        full_data_description = data_description
        if file_full_data:
            full_data_description = (
                f"{data_description}\n\n完整文件数据概览:\n{file_full_data}"
            )

        try:
            result = agent.generate_insights(full_data_description)
            return jsonify({"result": result})
        except Exception as e:
            return jsonify({"result": f"生成洞察过程中发生错误: {str(e)}"}), 500
    except Exception as e:
        return jsonify({"result": f"处理请求时发生错误: {str(e)}"}), 500


@app.route("/visualize", methods=["POST"])
def suggest_visualizations():
    global agent
    if not agent:
        return jsonify({"result": "请先登录"}), 401

    try:
        data = request.get_json()
        if not data:
            return jsonify({"result": "无效的请求数据"}), 400

        data_description = data.get("data_description")
        file_preview = data.get("file_preview", "")
        file_full_data = data.get("file_full_data", "")

        if not data_description:
            return jsonify({"result": "数据描述不能为空"}), 400

        # 如果有完整文件数据，则将其合并到数据描述中
        full_data_description = data_description
        if file_full_data:
            full_data_description = (
                f"{data_description}\n\n完整文件数据概览:\n{file_full_data}"
            )

        try:
            result = agent.suggest_visualizations(full_data_description)
            return jsonify({"result": result})
        except Exception as e:
            return jsonify({"result": f"生成可视化建议过程中发生错误: {str(e)}"}), 500
    except Exception as e:
        return jsonify({"result": f"处理请求时发生错误: {str(e)}"}), 500


if __name__ == "__main__":
    print("正在启动Qwen数据分析Agent服务器...")
    if not db_available:
        print("⚠️  注意：数据库连接失败，将使用内存存储用户信息")
    print("请在浏览器中访问 http://localhost:8090")
    app.run(host="0.0.0.0", port=8090, debug=True)
