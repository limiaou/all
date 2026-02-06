import json
import os
import requests
from datetime import datetime
from typing import List, Dict, Any, Optional
import re
from flask import Flask, render_template_string, request, jsonify, session
import pymysql
import pandas as pd
from io import StringIO, BytesIO
import numpy as np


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
        self.base_url = "https://dashscope.aliyuncs.com/compatible-mode/v1"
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
        }

        payload = {
            "model": self.model_name,
            "input": {"messages": messages},
            "parameters": {"temperature": temperature, "max_tokens": 2048},
        }

        try:
            response = requests.post(
                self.base_url, headers=headers, data=json.dumps(payload)
            )
            response.raise_for_status()
            result = response.json()
            return result["output"]["text"]
        except Exception as e:
            return f"调用Qwen API时出错: {str(e)}"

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
            INSERT INTO users (user_name ,password)values('root','root');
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
    </style>
</head>
<body>
    <div class="container">
        <div id="auth_section" class="auth-section">
            <h1>🤖 Qwen数据分析Agent</h1>
            
            <div id="db_warning" class="warning hidden">
                ⚠️ 注意：无法连接到数据库，用户信息将存储在内存中，重启应用后会丢失。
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
            
            <div class="form-group">
                <label for="data_file">上传数据文件 (CSV/Excel):</label>
                <div class="file-upload" id="drop_zone">
                    <p>拖拽文件到这里或点击选择文件</p>
                    <input type="file" id="data_file" accept=".csv,.xlsx,.xls" style="display: none;">
                    <button id="select_file_btn">选择文件</button>
                </div>
                <div id="file_info" class="file-info hidden"></div>
                <div id="file_preview" class="preview-table hidden"></div>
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
            </div>
            
            <div id="insights_tab" class="tab-content">
                <p>点击"执行"按钮生成数据洞察</p>
            </div>
            
            <div id="visualization_tab" class="tab-content">
                <p>点击"执行"按钮获取可视化建议</p>
            </div>
            
            <button id="execute">执行</button>
            
            <div class="loading" id="loading">
                <div class="spinner"></div>
                <p>正在处理中，请稍候...</p>
            </div>
            
            <div class="result-container" id="result_container">
                <h3 class="result-title">分析结果</h3>
                <div id="result"></div>
            </div>
        </div>
    </div>

    <script>
        let currentTab = 'analysis';
        let uploadedFile = null;
        let filePreviewData = "";
        
        // 页面加载完成后检查登录状态
        document.addEventListener('DOMContentLoaded', function() {
            checkLoginStatus();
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
        
        // 拖拽上传功能
        const dropZone = document.getElementById('drop_zone');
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
        document.getElementById('execute').addEventListener('click', executeAction);
        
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
        
        // 处理文件选择
        async function handleFileSelect() {
            const fileInput = document.getElementById('data_file');
            if (fileInput.files.length === 0) return;
            
            const file = fileInput.files[0];
            uploadedFile = file;
            
            // 显示文件信息
            document.getElementById('file_info').classList.remove('hidden');
            document.getElementById('file_info').innerHTML = `
                <strong>已选择文件:</strong> ${file.name}<br>
                <strong>文件大小:</strong> ${(file.size / 1024).toFixed(2)} KB<br>
                <strong>文件类型:</strong> ${file.type || '未知'}
            `;
            
            // 预览文件内容
            await previewFile(file);
        }
        
        // 预览文件内容
        async function previewFile(file) {
            const previewContainer = document.getElementById('file_preview');
            previewContainer.classList.add('hidden');
            previewContainer.innerHTML = '';
            
            if (!file.name.endsWith('.csv') && !file.name.endsWith('.xlsx') && !file.name.endsWith('.xls')) {
                previewContainer.innerHTML = '<p>不支持的文件格式，仅支持 CSV 和 Excel 文件</p>';
                previewContainer.classList.remove('hidden');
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
                    filePreviewData = result.preview;
                    previewContainer.innerHTML = result.preview;
                    previewContainer.classList.remove('hidden');
                } else {
                    previewContainer.innerHTML = `<p>预览文件时出错: ${result.error}</p>`;
                    previewContainer.classList.remove('hidden');
                }
            } catch (error) {
                previewContainer.innerHTML = `<p>预览文件时出错: ${error.message}</p>`;
                previewContainer.classList.remove('hidden');
            }
        }
        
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
                    // 显示数据库警告（如果适用）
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
            const api_key = document.getElementById('register_api_key').value;
            
            if (!username || !password || !api_key) {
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
                        password: password,
                        api_key: api_key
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
                    document.getElementById('file_preview').classList.add('hidden');
                    document.getElementById('data_description').value = '';
                    document.getElementById('question').value = '';
                }
            } catch (error) {
                alert('登出过程中发生错误: ' + error.message);
            }
        }
        
        // 执行分析操作
        async function executeAction() {
            const dataDescription = document.getElementById('data_description').value;
            if (!dataDescription) {
                alert('请输入数据描述');
                return;
            }
            
            document.getElementById('loading').style.display = 'block';
            document.getElementById('result_container').style.display = 'none';
            
            try {
                let url, body;
                
                switch(currentTab) {
                    case 'analysis':
                        const question = document.getElementById('question').value;
                        if (!question) {
                            alert('请输入分析问题');
                            document.getElementById('loading').style.display = 'none';
                            return;
                        }
                        url = '/analyze';
                        body = JSON.stringify({
                            data_description: dataDescription, 
                            question: question,
                            file_preview: filePreviewData
                        });
                        break;
                    case 'insights':
                        url = '/insights';
                        body = JSON.stringify({
                            data_description: dataDescription,
                            file_preview: filePreviewData
                        });
                        break;
                    case 'visualization':
                        url = '/visualize';
                        body = JSON.stringify({
                            data_description: dataDescription,
                            file_preview: filePreviewData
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
                document.getElementById('result').innerHTML = '<pre>' + result.result + '</pre>';
                document.getElementById('result_container').style.display = 'block';
            } catch (error) {
                document.getElementById('result').innerHTML = '<p style="color:red;">处理过程中发生错误: ' + error.message + '</p>';
                document.getElementById('result_container').style.display = 'block';
            } finally {
                document.getElementById('loading').style.display = 'none';
            }
        }
    </script>
</body>
</html>
"""


@app.route("/")
def home():
    return render_template_string(HTML_TEMPLATE)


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
                            "SELECT * FROM users WHERE is_deleted = 0 and user_name=%s",
                            (username,),
                        )
                        user = cursor.fetchone()

                        if user and user[2] == password:  # user[2] 是password字段
                            session["username"] = username
                            # 初始化agent
                            agent = QwenDataAnalysisAgent(
                                api_key=user[3]
                            )  # user[3] 是api_key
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
                # 初始化agent
                agent = QwenDataAnalysisAgent(api_key=users_memory[username]["api_key"])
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
            return jsonify({"success": True, "preview": preview_html})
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

        if not data_description or not question:
            return jsonify({"result": "数据描述和问题不能为空"}), 400

        # 如果有文件预览数据，则将其合并到数据描述中
        full_data_description = data_description
        if file_preview:
            full_data_description = (
                f"{data_description}\n\n上传文件数据预览:\n{file_preview}"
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

        if not data_description:
            return jsonify({"result": "数据描述不能为空"}), 400

        # 如果有文件预览数据，则将其合并到数据描述中
        full_data_description = data_description
        if file_preview:
            full_data_description = (
                f"{data_description}\n\n上传文件数据预览:\n{file_preview}"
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

        if not data_description:
            return jsonify({"result": "数据描述不能为空"}), 400

        # 如果有文件预览数据，则将其合并到数据描述中
        full_data_description = data_description
        if file_preview:
            full_data_description = (
                f"{data_description}\n\n上传文件数据预览:\n{file_preview}"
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
