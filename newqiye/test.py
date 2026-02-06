from flask import Flask, render_template_string, request, jsonify
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError
import urllib.parse
import logging
import traceback
from functools import wraps
import time
import json

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 数据库连接参数
app_conn_params = {
    "host": "10.220.69.89",
    "port": "5432",
    "dbname": "nep_app",
    "user": "nep",
    "password": "Nep6yhn7ujmnepdev",
}

# 对密码进行URL编码
encoded_password = urllib.parse.quote_plus(app_conn_params["password"])

# 创建 SQLAlchemy 引擎
engine = create_engine(
    f"postgresql://{app_conn_params['user']}:{encoded_password}@{app_conn_params['host']}:{app_conn_params['port']}/{app_conn_params['dbname']}",
    pool_size=10,
    max_overflow=20,
    pool_recycle=3600,
    pool_pre_ping=True,
)

# SQL 查询定义
users_query = "SELECT * FROM nep_user WHERE is_deleted = 0"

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
          count(DISTINCT created_at) AS dialogues_frequency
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

mcp_count = "SELECT user_id, COUNT(*) AS mcp_count FROM titan_mcp WHERE status = 1 AND enable_flag = 1 AND user_id IS NOT NULL GROUP BY user_id"
tool_count = "SELECT user_id, COUNT(*) AS tool_count FROM titan_tool WHERE status = 1 AND enable_flag = 1 AND user_id IS NOT NULL GROUP BY user_id"

# HTML模板字符串
html_template = '''
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>产品使用情况统计</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        .fade-in {
            animation: fadeIn 0.5s ease-in;
        }
        
        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(10px); }
            to { opacity: 1; transform: translateY(0); }
        }
        
        .slide-in {
            animation: slideIn 0.6s ease-out;
        }
        
        @keyframes slideIn {
            from { transform: translateX(-20px); opacity: 0; }
            to { transform: translateX(0); opacity: 1; }
        }
        
        .hover-grow {
            transition: transform 0.3s ease;
        }
        
        .hover-grow:hover {
            transform: scale(1.02);
        }
        
        .stat-card {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            border-radius: 12px;
            box-shadow: 0 10px 20px rgba(0,0,0,0.1);
        }
        
        .table-header {
            background: linear-gradient(90deg, #f6f8fa 0%, #f0f4f8 100%);
        }
        
        .sortable-header {
            cursor: pointer;
            user-select: none;
            transition: background-color 0.2s ease;
        }
        
        .sortable-header:hover {
            background-color: rgba(59, 130, 246, 0.1);
        }
        
        .sort-icon {
            display: inline-block;
            margin-left: 8px;
            opacity: 0.5;
            transition: opacity 0.3s ease;
        }
        
        .sort-icon.active {
            opacity: 1;
            color: #3b82f6;
        }
    </style>
</head>
<body class="bg-gray-50 min-h-screen p-4 md:p-6">
    <div class="max-w-7xl mx-auto">
        <!-- 标题区域 -->
        <div class="mb-8 text-center">
            <h1 class="text-3xl font-bold text-gray-800 mb-2">产品使用情况统计</h1>
            <p class="text-gray-600">实时监控产品使用数据和用户活跃度</p>
        </div>
        
        <!-- 数据统计卡片 -->
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
            <div class="stat-card text-white p-6 slide-in">
                <div class="flex items-center justify-between mb-4">
                    <h3 class="text-lg font-semibold">总用户数</h3>
                    <svg class="w-8 h-8" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197m13.67 3.137a4 4 0 00-5.71 0M21 21v-1a3 3 0 00-3-3M3 13a3 3 0 006 0 3 3 0 00-6 0z" />
                    </svg>
                </div>
                <p class="text-3xl font-bold mb-2" id="totalUsers">0</p>
                <p class="text-blue-200 text-sm">较上月增长 12.5%</p>
            </div>
            
            <div class="stat-card text-white p-6 slide-in" style="animation-delay: 0.1s;">
                <div class="flex items-center justify-between mb-4">
                    <h3 class="text-lg font-semibold">总订单数</h3>
                    <svg class="w-8 h-8" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
                    </svg>
                </div>
                <p class="text-3xl font-bold mb-2" id="orderCount">0</p>
                <p class="text-blue-200 text-sm">今日新增 24 单</p>
            </div>
            
            <div class="stat-card text-white p-6 slide-in" style="animation-delay: 0.2s;">
                <div class="flex items-center justify-between mb-4">
                    <h3 class="text-lg font-semibold">本月新增</h3>
                    <svg class="w-8 h-8" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6" />
                    </svg>
                </div>
                <p class="text-3xl font-bold mb-2" id="avgMonthly">0</p>
                <p class="text-blue-200 text-sm">同比增长 8.3%</p>
            </div>
            
            <div class="stat-card text-white p-6 slide-in" style="animation-delay: 0.3s;">
                <div class="flex items-center justify-between mb-4">
                    <h3 class="text-lg font-semibold">今日活跃</h3>
                    <svg class="w-8 h-8" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
                    </svg>
                </div>
                <p class="text-3xl font-bold mb-2" id="deleteRate">0</p>
                <p class="text-blue-200 text-sm">较昨日增长 5.2%</p>
            </div>
        </div>
        
        <div class="grid grid-cols-1 lg:grid-cols-3 gap-8">
            <!-- 产品使用情况表格 -->
            <div class="lg:col-span-2">
                <div class="bg-white rounded-xl shadow-lg overflow-hidden fade-in">
                    <div class="table-header px-6 py-4 border-b">
                        <div class="flex justify-between items-center">
                            <h2 class="text-xl font-semibold text-gray-800">产品使用情况</h2>
                            <div class="flex items-center space-x-4">
                                <div class="text-sm text-gray-600">
                                    当前排序: 
                                    <span id="currentSortInfo" class="font-medium text-blue-600">创建时间 (降序)</span>
                                </div>
                                <div class="flex items-center space-x-2">
                                    <button onclick="toggleSortOrder()" class="px-4 py-2 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700 transition">
                                        切换升降序
                                    </button>
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    <div class="overflow-x-auto">
                        <table class="w-full">
                            <thead class="bg-gray-50">
                                <tr>
                                    <th class="py-3 px-6 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">用户</th>
                                    <th class="py-3 px-6 text-left text-xs font-medium text-gray-500 uppercase tracking-wider sortable-header" data-sort-by="date">
                                        创建时间
                                        <span class="sort-icon" id="dateSortIcon">↓</span>
                                    </th>
                                    <th class="py-3 px-6 text-left text-xs font-medium text-gray-500 uppercase tracking-wider sortable-header" data-sort-by="dialogues">
                                        对话数
                                        <span class="sort-icon" id="dialoguesSortIcon"></span>
                                    </th>
                                    <th class="py-3 px-6 text-left text-xs font-medium text-gray-500 uppercase tracking-wider sortable-header" data-sort-by="frequency">
                                        使用频率
                                        <span class="sort-icon" id="frequencySortIcon"></span>
                                    </th>
                                </tr>
                            </thead>
                            <tbody id="usageLogTable" class="bg-white divide-y divide-gray-200">
                                <!-- 表格数据将通过JavaScript动态填充 -->
                            </tbody>
                        </table>
                    </div>
                    
                    <div class="px-6 py-4 border-t bg-gray-50">
                        <div class="flex justify-between items-center">
                            <p class="text-sm text-gray-600">共 <span id="totalRecords">0</span> 条记录</p>
                            <div class="flex space-x-2">
                                <button onclick="refreshData()" class="px-4 py-2 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700 transition">
                                    刷新数据
                                </button>
                                <button onclick="resetSort()" class="px-4 py-2 bg-gray-200 text-gray-700 text-sm font-medium rounded-lg hover:bg-gray-300 transition">
                                    重置排序
                                </button>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
            
            <!-- 用户排名图表 -->
            <div>
                <div class="bg-white rounded-xl shadow-lg overflow-hidden fade-in" style="animation-delay: 0.2s;">
                    <div class="px-6 py-4 border-b">
                        <h2 class="text-xl font-semibold text-gray-800">用户对话排名</h2>
                    </div>
                    <div class="p-6">
                        <div class="h-64">
                            <canvas id="creatorRankingChart"></canvas>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <script>
        // 排序状态
        let sortConfig = {
            key: 'date',      // 当前排序的字段: 'date', 'dialogues', 'frequency'
            direction: 'desc'  // 排序方向: 'asc' 升序, 'desc' 降序
        };

        // 数字动画效果
        function animateNumber(elementId, targetValue) {
            const element = document.getElementById(elementId);
            if (!element) return;
            
            let current = 0;
            const increment = targetValue / 100;
            const timer = setInterval(() => {
                current += increment;
                if (current >= targetValue) {
                    current = targetValue;
                    clearInterval(timer);
                }
                element.textContent = Math.round(current).toLocaleString();
            }, 20);
        }

        // 格式化日期显示
        function formatDate(dateStr) {
            if (!dateStr) return '未知日期';
            try {
                // 提取日期部分
                return dateStr.split(' ')[0];
            } catch (e) {
                return dateStr;
            }
        }

        // 更新排序图标显示
        function updateSortIcons() {
            // 重置所有图标
            document.getElementById('dateSortIcon').className = 'sort-icon';
            document.getElementById('dialoguesSortIcon').className = 'sort-icon';
            document.getElementById('frequencySortIcon').className = 'sort-icon';
            
            // 清空图标文本
            document.getElementById('dateSortIcon').textContent = '';
            document.getElementById('dialoguesSortIcon').textContent = '';
            document.getElementById('frequencySortIcon').textContent = '';
            
            // 根据当前排序状态设置对应图标
            if (sortConfig.key === 'date') {
                document.getElementById('dateSortIcon').className = 'sort-icon active';
                document.getElementById('dateSortIcon').textContent = sortConfig.direction === 'desc' ? '↓' : '↑';
            } else if (sortConfig.key === 'dialogues') {
                document.getElementById('dialoguesSortIcon').className = 'sort-icon active';
                document.getElementById('dialoguesSortIcon').textContent = sortConfig.direction === 'desc' ? '↓' : '↑';
            } else if (sortConfig.key === 'frequency') {
                document.getElementById('frequencySortIcon').className = 'sort-icon active';
                document.getElementById('frequencySortIcon').textContent = sortConfig.direction === 'desc' ? '↓' : '↑';
            }
            
            // 更新排序信息显示
            const sortFieldNames = {
                'date': '创建时间',
                'dialogues': '对话数',
                'frequency': '使用频率'
            };
            
            const sortDirectionNames = {
                'asc': '升序',
                'desc': '降序'
            };
            
            document.getElementById('currentSortInfo').textContent = 
                `${sortFieldNames[sortConfig.key]} (${sortDirectionNames[sortConfig.direction]})`;
        }

        // 渲染产品使用情况表格
        function renderUsageLogTable(userData) {
            const tableBody = document.getElementById('usageLogTable');
            if (!tableBody) return;

            // 清空表格
            tableBody.innerHTML = '';

            // 对数据进行排序
            const sortedData = [...userData].sort((a, b) => {
                let aValue, bValue;
                
                // 根据排序字段获取比较值
                if (sortConfig.key === 'date') {
                    aValue = new Date(a.date);
                    bValue = new Date(b.date);
                } else if (sortConfig.key === 'dialogues') {
                    aValue = a.dialogues;
                    bValue = b.dialogues;
                } else if (sortConfig.key === 'frequency') {
                    aValue = a.frequency;
                    bValue = b.frequency;
                } else {
                    aValue = new Date(a.date);
                    bValue = new Date(b.date);
                }
                
                // 根据排序方向进行比较
                if (sortConfig.direction === 'asc') {
                    return aValue < bValue ? -1 : aValue > bValue ? 1 : 0;
                } else {
                    return aValue > bValue ? -1 : aValue < bValue ? 1 : 0;
                }
            });

            // 更新总记录数
            document.getElementById('totalRecords').textContent = sortedData.length;

            // 渲染表格数据
            sortedData.forEach((item, index) => {
                const row = document.createElement('tr');
                row.className = index % 2 === 0 ? 'bg-white' : 'bg-gray-50 hover:bg-gray-100';
                row.style.opacity = '0';
                row.style.transform = 'translateY(10px)';
                row.style.transition = 'opacity 0.3s ease, transform 0.3s ease, background-color 0.2s ease';

                row.innerHTML = `
                    <td class="px-6 py-4 whitespace-nowrap">
                        <div class="flex items-center">
                            <div class="flex-shrink-0 h-10 w-10 bg-blue-100 rounded-full flex items-center justify-center">
                                <span class="text-blue-600 font-semibold">${item.name.charAt(0)}</span>
                            </div>
                            <div class="ml-4">
                                <div class="text-sm font-medium text-gray-900">${item.name}</div>
                                <div class="text-sm text-gray-500">活跃用户</div>
                            </div>
                        </div>
                    </td>
                    <td class="px-6 py-4 whitespace-nowrap">
                        <div class="text-sm text-gray-900 font-medium">${formatDate(item.date)}</div>
                        <div class="text-sm text-gray-500">${item.date.split(' ')[1] || ''}</div>
                    </td>
                    <td class="px-6 py-4 whitespace-nowrap">
                        <div class="text-sm font-semibold text-blue-600">${item.dialogues}</div>
                        <div class="text-xs text-gray-500">次对话</div>
                    </td>
                    <td class="px-6 py-4 whitespace-nowrap">
                        <div class="text-sm font-semibold text-green-600">${item.frequency}/天</div>
                        <div class="text-xs text-gray-500">平均频率</div>
                    </td>
                `;

                tableBody.appendChild(row);

                // 添加渐入动画
                setTimeout(() => {
                    row.style.opacity = '1';
                    row.style.transform = 'translateY(0)';
                }, 50 * index);
            });
        }

        // 切换排序字段
        function sortBy(field) {
            if (sortConfig.key === field) {
                // 如果已经是当前字段，切换升降序
                sortConfig.direction = sortConfig.direction === 'asc' ? 'desc' : 'asc';
            } else {
                // 如果是新字段，设置该字段并按降序排序
                sortConfig.key = field;
                sortConfig.direction = 'desc';
            }
            
            updateSortIcons();
            // 获取数据并重新渲染表格
            fetchDataAndRender();
            
            // 显示排序提示
            showNotification(`已按${field === 'date' ? '创建时间' : field === 'dialogues' ? '对话数' : '使用频率'}${sortConfig.direction === 'asc' ? '升序' : '降序'}排序`, 'info');
        }

        // 切换升降序
        function toggleSortOrder() {
            sortConfig.direction = sortConfig.direction === 'asc' ? 'desc' : 'asc';
            updateSortIcons();
            fetchDataAndRender();
            
            showNotification(`已切换为${sortConfig.direction === 'asc' ? '升序' : '降序'}排列`, 'info');
        }

        // 重置排序
        function resetSort() {
            sortConfig = {
                key: 'date',
                direction: 'desc'
            };
            updateSortIcons();
            fetchDataAndRender();
            
            showNotification('已重置为默认排序（创建时间降序）', 'info');
        }

        // 渲染用户排名图表
        function renderCreatorRanking(creatorData) {
            const ctx = document.getElementById('creatorRankingChart');
            if (!ctx) return;

            // 销毁之前的图表实例
            if (window.creatorChart) {
                window.creatorChart.destroy();
            }

            window.creatorChart = new Chart(ctx, {
                type: 'bar',
                data: {
                    labels: creatorData.labels,
                    datasets: [{
                        label: '对话数量',
                        data: creatorData.data,
                        backgroundColor: [
                            'rgba(59, 130, 246, 0.8)',
                            'rgba(16, 185, 129, 0.8)',
                            'rgba(245, 158, 11, 0.8)',
                            'rgba(239, 68, 68, 0.8)',
                            'rgba(139, 92, 246, 0.8)',
                            'rgba(14, 165, 233, 0.8)',
                            'rgba(236, 72, 153, 0.8)',
                            'rgba(6, 182, 212, 0.8)'
                        ],
                        borderColor: [
                            'rgb(59, 130, 246)',
                            'rgb(16, 185, 129)',
                            'rgb(245, 158, 11)',
                            'rgb(239, 68, 68)',
                            'rgb(139, 92, 246)',
                            'rgb(14, 165, 233)',
                            'rgb(236, 72, 153)',
                            'rgb(6, 182, 212)'
                        ],
                        borderWidth: 1,
                        borderRadius: 8,
                        borderSkipped: false,
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {
                        y: {
                            beginAtZero: true,
                            grid: {
                                drawBorder: false
                            },
                            ticks: {
                                callback: function(value) {
                                    return value;
                                }
                            }
                        },
                        x: {
                            grid: {
                                display: false
                            }
                        }
                    },
                    plugins: {
                        legend: {
                            display: false
                        },
                        tooltip: {
                            backgroundColor: 'rgba(0, 0, 0, 0.7)',
                            titleFont: {
                                size: 14
                            },
                            bodyFont: {
                                size: 13
                            },
                            padding: 12,
                            cornerRadius: 8
                        }
                    }
                }
            });
        }

        // 从后端获取数据
        async function fetchDataAndRender() {
            try {
                const response = await fetch('/api/data');
                const data = await response.json();
                
                // 更新统计数据
                animateNumber('totalUsers', data.total_users || 0);
                animateNumber('orderCount', data.total_orders || 0);
                animateNumber('avgMonthly', data.current_month_signups || 0);
                animateNumber('deleteRate', data.today_dialogues_frequency || 0);
                
                // 渲染用户排名图表
                if (data.creator_data) {
                    renderCreatorRanking(data.creator_data);
                }
                
                // 处理表格数据
                const userData = [];
                const userNames = data.user_name || [];
                const createdDates = data.created_date || [];
                const dialoguesNumbers = data.dialogues_numbers || [];
                const dialoguesFrequency = data.dialogues_frequency || [];
                
                for (let i = 0; i < userNames.length; i++) {
                    userData.push({
                        name: userNames[i] || '未知用户',
                        date: createdDates[i] || '',
                        dialogues: dialoguesNumbers[i] || 0,
                        frequency: dialoguesFrequency[i] || 0
                    });
                }
                
                // 渲染表格
                renderUsageLogTable(userData);
                
            } catch (error) {
                console.error('获取数据失败:', error);
                showNotification('获取数据失败，请稍后重试', 'error');
            }
        }

        // 刷新数据
        async function refreshData() {
            const refreshButton = document.querySelector('button[onclick="refreshData()"]');
            if (refreshButton) {
                const originalText = refreshButton.textContent;
                refreshButton.textContent = '刷新中...';
                refreshButton.disabled = true;
                
                try {
                    const response = await fetch('/refresh');
                    if (response.ok) {
                        await fetchDataAndRender();
                        showNotification('数据已刷新', 'success');
                    } else {
                        showNotification('刷新数据失败', 'error');
                    }
                } catch (error) {
                    console.error('刷新数据失败:', error);
                    showNotification('刷新数据失败，请稍后重试', 'error');
                } finally {
                    refreshButton.textContent = originalText;
                    refreshButton.disabled = false;
                }
            }
        }

        // 显示通知
        function showNotification(message, type = 'info') {
            // 移除之前的通知
            const oldNotification = document.querySelector('.notification');
            if (oldNotification) {
                oldNotification.remove();
            }
            
            // 创建新通知
            const notification = document.createElement('div');
            notification.className = `notification fixed top-4 right-4 px-6 py-3 rounded-lg shadow-lg text-white font-medium ${
                type === 'success' ? 'bg-green-500' : 
                type === 'error' ? 'bg-red-500' : 
                'bg-blue-500'
            } z-50 transform transition-all duration-300 translate-x-full`;
            notification.textContent = message;
            
            document.body.appendChild(notification);
            
            // 触发动画
            setTimeout(() => {
                notification.style.transform = 'translateX(0)';
            }, 10);
            
            // 自动移除
            setTimeout(() => {
                notification.style.transform = 'translateX(100%)';
                setTimeout(() => {
                    notification.remove();
                }, 300);
            }, 3000);
        }

        // 页面加载完成后初始化
        document.addEventListener('DOMContentLoaded', function() {
            updateSortIcons();
            fetchDataAndRender();
            
            // 为可排序的表头添加点击事件
            document.querySelectorAll('.sortable-header').forEach(header => {
                header.addEventListener('click', function() {
                    const sortByField = this.getAttribute('data-sort-by');
                    if (sortByField) {
                        sortBy(sortByField);
                    }
                });
            });
            
            // 添加表格行的悬停效果
            document.addEventListener('mouseover', function(e) {
                if (e.target.closest('tbody tr')) {
                    const row = e.target.closest('tr');
                    row.classList.add('hover-grow');
                }
            });
            
            document.addEventListener('mouseout', function(e) {
                if (e.target.closest('tbody tr')) {
                    const row = e.target.closest('tr');
                    row.classList.remove('hover-grow');
                }
            });
        });
    </script>
</body>
</html>
'''

# 初始化数据变量
data = {
    "total_users": 0,
    "valid_users": 0,
    "valid_user_ratio": 0,
    "username_set": 0,
    "username_percentage": 0,
    "generated_time": datetime.now().strftime("%Y/%m/%d"),
    "growth_labels": [],
    "growth_data": [],
    "current_week_signups": 0,
    "last_week_signups": 0,
    "current_month_signups": 0,
    "current_month_orders_count": 0,
    "current_month_people_count": 0,
    "total_orders": 0,
    "today_dialogues_frequency": 0
}

creator_data = {"labels": [], "data": []}

app = Flask(__name__)

def create_empty_dataframe(columns=None):
    """创建空的DataFrame"""
    if columns:
        return pd.DataFrame(columns=columns)
    return pd.DataFrame()

def safe_read_sql(query, connection, default_df=None):
    """安全执行SQL查询"""
    try:
        return pd.read_sql(query, connection)
    except Exception as e:
        logger.error(f"查询执行失败: {str(e)}")
        logger.error(f"失败查询: {query[:100]}...")
        return default_df if default_df is not None else pd.DataFrame()

def fetch_data():
    """从数据库获取数据"""
    results = {}
    
    try:
        logger.info("正在从nep_app数据库查询数据...")
        
        with engine.connect() as connection:
            # 分别执行每个查询，单独处理异常
            queries = {
                'user_df': users_query,
                'agent_df': "SELECT user_id, COUNT(*) AS agent_count FROM titan_agent WHERE status = 1 AND enable_flag = 1 AND user_id IS NOT NULL GROUP BY user_id",
                'agent_sort_df': agent_sort,
                'mcp_df': mcp_count,
                'tool_df': tool_count,
                'order_df': order_query,
                'usage_log_df': user_log_query,
                'valid_users_df': vaild_users_query
            }
            
            for key, query in queries.items():
                try:
                    results[key] = pd.read_sql(query, connection)
                    logger.info(f"成功查询到 {len(results[key])} 条{key}记录")
                except Exception as e:
                    logger.error(f"{key} 查询失败: {str(e)}")
                    results[key] = create_empty_dataframe()
        
        return results
        
    except SQLAlchemyError as e:
        logger.error(f"数据库连接错误: {str(e)}")
        # 返回空的DataFrame集合
        return {key: create_empty_dataframe() for key in queries.keys()}
    except Exception as e:
        logger.error(f"发生未知错误: {str(e)}")
        return {key: create_empty_dataframe() for key in queries.keys()}

def process_user_data(dataframes):
    """处理用户数据"""
    global data, creator_data
    
    user_df = dataframes.get('user_df', create_empty_dataframe())
    valid_users_df = dataframes.get('valid_users_df', create_empty_dataframe())
    order_df = dataframes.get('order_df', create_empty_dataframe())
    agent_sort_df = dataframes.get('agent_sort_df', create_empty_dataframe())
    usage_log_df = dataframes.get('usage_log_df', create_empty_dataframe())
    
    # 基础统计
    total_users = len(user_df) if not user_df.empty else 0
    valid_users_count = len(valid_users_df) if not valid_users_df.empty else 0
    valid_user_ratio = round(valid_users_count / total_users * 100, 1) if total_users > 0 else 0
    
    # 用户注册时间分析
    if not user_df.empty:
        try:
            user_df["created_at"] = pd.to_datetime(user_df["created_at"])
            user_df["created_date"] = user_df["created_at"].dt.date
            user_df["created_month"] = user_df["created_at"].dt.to_period("M")
            
            monthly_signups = user_df["created_month"].value_counts().sort_index()
            growth_labels = [period.strftime("%Y-%m") for period in monthly_signups.index]
            growth_data = monthly_signups.values.tolist()
            
            # 计算本月注册人数
            current_month = pd.Timestamp.now().to_period("M")
            current_month_signups = monthly_signups.get(current_month, 0)
            
            # 计算周注册人数
            user_df["created_week"] = user_df["created_at"].dt.isocalendar().week
            user_df["created_year"] = user_df["created_at"].dt.isocalendar().year
            
            current_week = pd.Timestamp.now().isocalendar().week
            current_year = pd.Timestamp.now().year
            
            current_week_mask = ((user_df["created_week"] == current_week) & 
                                (user_df["created_year"] == current_year))
            current_week_signups = user_df[current_week_mask].shape[0]
            
            last_week = current_week - 1 if current_week > 1 else 52
            last_year = current_year if current_week > 1 else current_year - 1
            last_week_mask = ((user_df["created_week"] == last_week) & 
                             (user_df["created_year"] == last_year))
            last_week_signups = user_df[last_week_mask].shape[0]
            
            # 用户名设置情况
            username_set = user_df["user_name"].notna().sum()
            username_percentage = round(username_set / total_users * 100, 1) if total_users > 0 else 0
            
        except Exception as e:
            logger.error(f"用户数据分析错误: {str(e)}")
            growth_labels, growth_data = [], []
            current_month_signups = current_week_signups = last_week_signups = 0
            username_set = username_percentage = 0
    else:
        growth_labels, growth_data = [], []
        current_month_signups = current_week_signups = last_week_signups = 0
        username_set = username_percentage = 0
    
    # 订单数据分析
    if not order_df.empty:
        try:
            total_orders = order_df["order_counts"].sum()
            order_df["pay_date"] = pd.to_datetime(order_df["pay_date"])
            order_df["pay_month"] = order_df["pay_date"].dt.to_period("M")
            
            current_month = pd.Timestamp.now().to_period("M")
            current_month_mask = order_df['pay_month'] == current_month
            current_month_orders_count = order_df.loc[current_month_mask, "order_counts"].sum()
            current_month_people_count = order_df.loc[current_month_mask, "people_counts"].sum()
        except Exception as e:
            logger.error(f"订单数据分析错误: {str(e)}")
            total_orders = current_month_orders_count = current_month_people_count = 0
    else:
        total_orders = current_month_orders_count = current_month_people_count = 0
    
    # 对话数据分析
    if not usage_log_df.empty:
        try:
            # 今日对话数
            today = pd.Timestamp.now().date()
            today_data = usage_log_df[usage_log_df['created_date'] == today]
            today_dialogues_count = today_data['dialogues_numbers'].sum() if not today_data.empty else 0
            
            # 获取用户使用数据
            log_data = {
                "user_name": usage_log_df['user_name'].tolist() if 'user_name' in usage_log_df.columns else [],
                "created_date": usage_log_df['created_date'].astype(str).tolist() if 'created_date' in usage_log_df.columns else [],
                "dialogues_numbers": usage_log_df['dialogues_numbers'].tolist() if 'dialogues_numbers' in usage_log_df.columns else [],
                "dialogues_frequency": usage_log_df['dialogues_frequency'].tolist() if 'dialogues_frequency' in usage_log_df.columns else []
            }
        except Exception as e:
            logger.error(f"对话数据分析错误: {str(e)}")
            today_dialogues_count = 0
            log_data = {"user_name": [], "created_date": [], "dialogues_numbers": [], "dialogues_frequency": []}
    else:
        today_dialogues_count = 0
        log_data = {"user_name": [], "created_date": [], "dialogues_numbers": [], "dialogues_frequency": []}
    
    # 创作者数据分析
    if not agent_sort_df.empty:
        try:
            result_df = agent_sort_df.sort_values(by="agent_count", ascending=False).head(8)
            creator_data = {
                "labels": result_df["user_name"].fillna("Unknown").tolist(),
                "data": result_df["agent_count"].tolist(),
            }
        except Exception as e:
            logger.error(f"创作者数据分析错误: {str(e)}")
            creator_data = {"labels": [], "data": []}
    else:
        creator_data = {"labels": [], "data": []}
    
    # 更新全局数据
    data.update({
        "total_users": total_users,
        "valid_users": valid_users_count,
        "valid_user_ratio": valid_user_ratio,
        "username_set": int(username_set),
        "username_percentage": username_percentage,
        "generated_time": datetime.now().strftime("%Y/%m/%d"),
        "growth_labels": growth_labels,
        "growth_data": growth_data,
        "current_week_signups": int(current_week_signups),
        "last_week_signups": int(last_week_signups),
        "current_month_signups": int(current_month_signups),
        "current_month_orders_count": int(current_month_orders_count),
        "current_month_people_count": int(current_month_people_count),
        "total_orders": int(total_orders),
        "today_dialogues_frequency": int(today_dialogues_count)
    })
    
    return log_data

@app.route("/")
def index():
    """主页面"""
    try:
        dataframes = fetch_data()
        log_data = process_user_data(dataframes)
        
        return render_template_string(
            html_template, 
            data=data, 
            creator_data=creator_data,
            user_name=log_data.get("user_name", []),
            created_date=log_data.get("created_date", []),
            dialogues_numbers=log_data.get("dialogues_numbers", []),
            dialogues_frequency=log_data.get("dialogues_frequency", [])
        )
    except Exception as e:
        logger.error(f"页面渲染错误: {str(e)}")
        return f"<h1>服务器错误</h1><p>{str(e)}</p>", 500

@app.route("/api/data")
def api_data():
    """API接口，返回JSON格式数据"""
    try:
        dataframes = fetch_data()
        log_data = process_user_data(dataframes)
        
        return jsonify({
            "total_users": data["total_users"],
            "total_orders": data["total_orders"],
            "current_month_signups": data["current_month_signups"],
            "today_dialogues_frequency": data["today_dialogues_frequency"],
            "creator_data": creator_data,
            "user_name": log_data.get("user_name", []),
            "created_date": log_data.get("created_date", []),
            "dialogues_numbers": log_data.get("dialogues_numbers", []),
            "dialogues_frequency": log_data.get("dialogues_frequency", [])
        })
    except Exception as e:
        logger.error(f"API数据获取错误: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route("/refresh")
def refresh_route():
    """手动刷新数据接口"""
    try:
        # 重新获取数据
        dataframes = fetch_data()
        process_user_data(dataframes)
        logger.info("数据刷新成功")
        return "数据刷新成功", 200
    except Exception as e:
        logger.error(f"数据刷新失败: {str(e)}")
        return f"数据刷新失败: {str(e)}", 500

@app.route("/health")
def health_check():
    """健康检查接口"""
    try:
        with engine.connect() as conn:
            conn.execute("SELECT 1")
        return "服务正常", 200
    except Exception as e:
        return f"服务异常: {str(e)}", 500

if __name__ == "__main__":
    # 预加载数据
    try:
        dataframes = fetch_data()
        process_user_data(dataframes)
        logger.info("数据预加载完成")
    except Exception as e:
        logger.error(f"数据预加载失败: {str(e)}")
    
    app.run(host='0.0.0.0', port=5050, debug=False)
