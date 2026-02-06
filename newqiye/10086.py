from flask import Flask, render_template_string, jsonify
import random
from datetime import datetime, timedelta
import pandas as pd
import numpy as np

app = Flask(__name__)

# 模拟漏斗数据
def generate_funnel_data():
    """生成四层漏斗图数据"""
    return {
        'labels': ['网站访问', '产品试用', '用户注册', '付费转化'],
        'data': [10000, 3500, 1200, 450],
        'colors': ['#4285F4', '#DB4437', '#F4B400', '#0F9D58'],
        'conversion_rates': ['100%', '35%', '34.3%', '37.5%']
    }

# HTML模板
HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>用户转化漏斗图</title>
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
    <script src="https://cdn.tailwindcss.com"></script>
    <!-- 引入D3.js -->
    <script src="https://d3js.org/d3.v7.min.js"></script>
    <style>
        .glass-card {
            background: rgba(255, 255, 255, 0.9);
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255, 255, 255, 0.2);
        }
        .funnel-stage {
            transition: all 0.3s ease;
        }
        .funnel-stage:hover {
            transform: translateY(-2px);
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.1);
        }
        .stat-card {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
        }
        .funnel-container {
            position: relative;
            height: 500px;
            width: 100%;
        }
        .tooltip {
            position: absolute;
            padding: 10px 15px;
            background: rgba(0, 0, 0, 0.8);
            color: white;
            border-radius: 6px;
            font-size: 12px;
            pointer-events: none;
            opacity: 0;
            transition: opacity 0.3s;
            z-index: 100;
            max-width: 250px;
        }
        .loading-overlay {
            position: absolute;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background: rgba(255, 255, 255, 0.9);
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            z-index: 10;
        }
        .loading-spinner {
            width: 40px;
            height: 40px;
            border: 3px solid #f3f3f3;
            border-top: 3px solid #3b82f6;
            border-radius: 50%;
            animation: spin 1s linear infinite;
        }
        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }
    </style>
</head>
<body class="bg-gray-50 min-h-screen p-4 md:p-8">
    <div class="max-w-7xl mx-auto">
        <!-- 标题区域 -->
        <div class="text-center mb-8">
            <h1 class="text-3xl md:text-4xl font-bold text-gray-800 mb-2">用户转化漏斗分析</h1>
            <p class="text-gray-600">专业的四层转化漏斗图</p>
            <div class="mt-4 flex justify-center">
                <span class="text-sm text-gray-500">最后更新: {{ current_time }}</span>
            </div>
        </div>
        
        <!-- 统计数据卡片 -->
        <div class="grid grid-cols-1 md:grid-cols-4 gap-4 mb-8">
            {% for i in range(4) %}
            <div class="stat-card rounded-xl p-6 shadow-lg">
                <div class="flex items-center justify-between mb-4">
                    <div>
                        <p class="text-sm opacity-90">{{ funnel_data.labels[i] }}</p>
                        <p class="text-2xl font-bold mt-2">{{ "{:,}".format(funnel_data.data[i]) }}</p>
                    </div>
                    <div class="w-12 h-12 bg-white bg-opacity-20 rounded-full flex items-center justify-center">
                        <i class="fas fa-{{ ['eye', 'play-circle', 'user-plus', 'credit-card'][i] }} text-xl"></i>
                    </div>
                </div>
                <div class="pt-4 border-t border-white border-opacity-20">
                    <p class="text-sm opacity-90">转化率: {{ funnel_data.conversion_rates[i] }}</p>
                </div>
            </div>
            {% endfor %}
        </div>
        
        <!-- 主图表区域 -->
        <div class="grid grid-cols-1 lg:grid-cols-3 gap-8">
            <!-- 漏斗图 -->
            <div class="lg:col-span-2">
                <div class="glass-card rounded-xl shadow-lg p-6">
                    <div class="flex items-center justify-between mb-6">
                        <h2 class="text-xl font-semibold text-gray-800">转化漏斗图</h2>
                        <div class="flex space-x-2">
                            <button onclick="refreshData()" class="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition text-sm">
                                <i class="fas fa-sync-alt mr-2"></i>刷新数据
                            </button>
                        </div>
                    </div>
                    <div class="funnel-container">
                        <div id="chartLoading" class="loading-overlay">
                            <div class="loading-spinner"></div>
                            <p class="mt-3 text-gray-600">图表加载中...</p>
                        </div>
                        <div id="funnelChart"></div>
                    </div>
                    <div class="mt-6 text-sm text-gray-600">
                        <i class="fas fa-info-circle mr-2"></i>
                        专业的D3.js漏斗图，精确展示用户从访问到付费的完整转化路径
                    </div>
                </div>
            </div>
            
            <!-- 详细信息面板 -->
            <div>
                <div class="glass-card rounded-xl shadow-lg p-6 h-full">
                    <h2 class="text-xl font-semibold text-gray-800 mb-6">转化阶段详情</h2>
                    <div class="space-y-4">
                        {% for i in range(4) %}
                        <div class="funnel-stage bg-white border border-gray-200 rounded-lg p-4">
                            <div class="flex items-center mb-2">
                                <div class="w-8 h-8 rounded-full flex items-center justify-center text-white mr-3" 
                                     style="background-color: {{ funnel_data.colors[i] }}">
                                    {{ i+1 }}
                                </div>
                                <h3 class="font-semibold text-gray-800">{{ funnel_data.labels[i] }}</h3>
                            </div>
                            <div class="flex justify-between items-center">
                                <div>
                                    <p class="text-2xl font-bold text-gray-900">{{ "{:,}".format(funnel_data.data[i]) }}</p>
                                    <p class="text-sm text-gray-600">用户数量</p>
                                </div>
                                <div class="text-right">
                                    <p class="text-lg font-semibold text-green-600">{{ funnel_data.conversion_rates[i] }}</p>
                                    <p class="text-sm text-gray-600">转化率</p>
                                </div>
                            </div>
                            {% if i < 3 %}
                            <div class="mt-3 pt-3 border-t border-gray-100">
                                <div class="flex justify-between text-sm text-gray-600">
                                    <span>流失用户</span>
                                    <span class="font-semibold text-red-600">
                                        {{ "{:,}".format(funnel_data.data[i] - funnel_data.data[i+1]) }}
                                    </span>
                                </div>
                            </div>
                            {% endif %}
                        </div>
                        {% endfor %}
                    </div>
                </div>
            </div>
        </div>
        
        <!-- 数据表格 -->
        <div class="mt-8">
            <div class="glass-card rounded-xl shadow-lg p-6">
                <h2 class="text-xl font-semibold text-gray-800 mb-6">详细数据</h2>
                <div class="overflow-x-auto">
                    <table class="w-full">
                        <thead>
                            <tr class="bg-gray-50">
                                <th class="py-3 px-4 text-left text-sm font-semibold text-gray-700">阶段</th>
                                <th class="py-3 px-4 text-left text-sm font-semibold text-gray-700">用户数量</th>
                                <th class="py-3 px-4 text-left text-sm font-semibold text-gray-700">转化率</th>
                                <th class="py-3 px-4 text-left text-sm font-semibold text-gray-700">流失数量</th>
                                <th class="py-3 px-4 text-left text-sm font-semibold text-gray-700">流失率</th>
                            </tr>
                        </thead>
                        <tbody>
                            {% for i in range(4) %}
                            <tr class="border-b border-gray-100 hover:bg-gray-50">
                                <td class="py-3 px-4">
                                    <div class="flex items-center">
                                        <div class="w-3 h-3 rounded-full mr-2" style="background-color: {{ funnel_data.colors[i] }}"></div>
                                        {{ funnel_data.labels[i] }}
                                    </div>
                                </td>
                                <td class="py-3 px-4 font-semibold text-gray-900">{{ "{:,}".format(funnel_data.data[i]) }}</td>
                                <td class="py-3 px-4">
                                    <span class="px-2 py-1 bg-green-100 text-green-800 rounded text-sm">{{ funnel_data.conversion_rates[i] }}</span>
                                </td>
                                <td class="py-3 px-4">
                                    {% if i < 3 %}
                                        {{ "{:,}".format(funnel_data.data[i] - funnel_data.data[i+1]) }}
                                    {% else %}
                                        <span class="text-gray-400">-</span>
                                    {% endif %}
                                </td>
                                <td class="py-3 px-4">
                                    {% if i < 3 %}
                                        <span class="px-2 py-1 bg-red-100 text-red-800 rounded text-sm">
                                            {{ "{:.1f}%".format((1 - funnel_data.data[i+1]/funnel_data.data[i]) * 100) }}
                                        </span>
                                    {% else %}
                                        <span class="text-gray-400">-</span>
                                    {% endif %}
                                </td>
                            </tr>
                            {% endfor %}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    </div>
    
    <div id="tooltip" class="tooltip"></div>
    
    <script>
        // 数据变量
        const funnelData = {
            labels: {{ funnel_data.labels|tojson }},
            data: {{ funnel_data.data|tojson }},
            colors: {{ funnel_data.colors|tojson }},
            conversionRates: {{ funnel_data.conversion_rates|tojson }}
        };
        
        // 工具提示函数
        const tooltip = d3.select('#tooltip');
        
        // 初始化专业漏斗图
        function initProfessionalFunnel() {
            const container = d3.select('#funnelChart');
            const loadingElement = document.getElementById('chartLoading');
            
            if (container.empty()) {
                console.error('未找到漏斗图容器');
                return;
            }
            
            // 检查D3.js是否可用
            if (typeof d3 === 'undefined') {
                console.error('D3.js 未正确加载');
                if (loadingElement) {
                    loadingElement.innerHTML = `
                        <div class="text-center text-red-600">
                            <i class="fas fa-exclamation-triangle text-3xl mb-4"></i>
                            <p>D3.js 加载失败</p>
                            <p class="text-sm mt-2">请检查网络连接后刷新页面</p>
                        </div>
                    `;
                }
                return;
            }
            
            // 清空容器
            container.html('');
            
            // 设置图表尺寸
            const containerWidth = container.node().clientWidth;
            const containerHeight = 400;
            const margin = { top: 40, right: 100, bottom: 40, left: 100 };
            const width = containerWidth - margin.left - margin.right;
            const height = containerHeight - margin.top - margin.bottom;
            
            // 创建SVG
            const svg = container.append('svg')
                .attr('width', containerWidth)
                .attr('height', containerHeight)
                .append('g')
                .attr('transform', `translate(${margin.left},${margin.top})`);
            
            // 计算最大值
            const maxValue = d3.max(funnelData.data);
            
            // 计算漏斗形状
            const funnelWidth = width * 0.7;
            const segmentHeight = height / (funnelData.data.length - 1);
            
            // 创建漏斗路径
            funnelData.data.forEach((value, i) => {
                const segmentWidth = (value / maxValue) * funnelWidth;
                const x = (width - segmentWidth) / 2;
                const y = i * segmentHeight;
                
                // 如果这不是最后一个段，我们需要连接点
                if (i < funnelData.data.length - 1) {
                    const nextValue = funnelData.data[i + 1];
                    const nextSegmentWidth = (nextValue / maxValue) * funnelWidth;
                    const nextX = (width - nextSegmentWidth) / 2;
                    
                    // 创建梯形路径
                    const path = d3.path();
                    path.moveTo(x, y);
                    path.lineTo(x + segmentWidth, y);
                    path.lineTo(nextX + nextSegmentWidth, y + segmentHeight);
                    path.lineTo(nextX, y + segmentHeight);
                    path.closePath();
                    
                    // 添加漏斗段
                    const segment = svg.append('path')
                        .attr('d', path.toString())
                        .attr('fill', funnelData.colors[i])
                        .attr('stroke', '#fff')
                        .attr('stroke-width', 2)
                        .attr('opacity', 0.8)
                        .on('mouseover', function(event) {
                            // 高亮效果
                            d3.select(this)
                                .transition()
                                .duration(200)
                                .attr('opacity', 1)
                                .attr('stroke-width', 3);
                            
                            // 显示工具提示
                            const mouseX = event.pageX;
                            const mouseY = event.pageY;
                            
                            tooltip.style('opacity', 1)
                                .style('left', (mouseX + 10) + 'px')
                                .style('top', (mouseY - 10) + 'px')
                                .html(`
                                    <div class="font-semibold mb-1">${funnelData.labels[i]}</div>
                                    <div>用户数量: <span class="font-semibold">${value.toLocaleString()}</span></div>
                                    <div>转化率: <span class="font-semibold">${funnelData.conversionRates[i]}</span></div>
                                    ${i < funnelData.data.length - 1 ? 
                                        `<div>流失数量: <span class="font-semibold text-red-600">${(value - funnelData.data[i+1]).toLocaleString()}</span></div>` : 
                                        ''}
                                `);
                        })
                        .on('mouseout', function() {
                            // 恢复正常效果
                            d3.select(this)
                                .transition()
                                .duration(200)
                                .attr('opacity', 0.8)
                                .attr('stroke-width', 2);
                            
                            // 隐藏工具提示
                            tooltip.style('opacity', 0);
                        });
                    
                    // 添加标签
                    const labelX = width / 2;
                    const labelY = y + (segmentHeight / 2);
                    
                    // 左侧标签
                    svg.append('text')
                        .attr('x', labelX - segmentWidth/2 - 10)
                        .attr('y', labelY)
                        .attr('text-anchor', 'end')
                        .attr('alignment-baseline', 'middle')
                        .attr('fill', '#374151')
                        .attr('font-weight', '600')
                        .attr('font-size', '12px')
                        .text(funnelData.labels[i]);
                    
                    // 数值标签
                    svg.append('text')
                        .attr('x', labelX)
                        .attr('y', labelY)
                        .attr('text-anchor', 'middle')
                        .attr('alignment-baseline', 'middle')
                        .attr('fill', '#111827')
                        .attr('font-weight', 'bold')
                        .attr('font-size', '14px')
                        .text(value.toLocaleString());
                    
                    // 右侧转化率标签
                    svg.append('text')
                        .attr('x', labelX + segmentWidth/2 + 10)
                        .attr('y', labelY)
                        .attr('text-anchor', 'start')
                        .attr('alignment-baseline', 'middle')
                        .attr('fill', '#059669')
                        .attr('font-weight', '600')
                        .attr('font-size', '12px')
                        .text(funnelData.conversionRates[i]);
                }
                
                // 如果是最后一个段，添加矩形
                if (i === funnelData.data.length - 1) {
                    svg.append('rect')
                        .attr('x', (width - segmentWidth) / 2)
                        .attr('y', y)
                        .attr('width', segmentWidth)
                        .attr('height', segmentHeight)
                        .attr('fill', funnelData.colors[i])
                        .attr('stroke', '#fff')
                        .attr('stroke-width', 2)
                        .attr('opacity', 0.8)
                        .on('mouseover', function(event) {
                            d3.select(this)
                                .transition()
                                .duration(200)
                                .attr('opacity', 1)
                                .attr('stroke-width', 3);
                            
                            const mouseX = event.pageX;
                            const mouseY = event.pageY;
                            
                            tooltip.style('opacity', 1)
                                .style('left', (mouseX + 10) + 'px')
                                .style('top', (mouseY - 10) + 'px')
                                .html(`
                                    <div class="font-semibold mb-1">${funnelData.labels[i]}</div>
                                    <div>用户数量: <span class="font-semibold">${value.toLocaleString()}</span></div>
                                    <div>转化率: <span class="font-semibold">${funnelData.conversionRates[i]}</span></div>
                                `);
                        })
                        .on('mouseout', function() {
                            d3.select(this)
                                .transition()
                                .duration(200)
                                .attr('opacity', 0.8)
                                .attr('stroke-width', 2);
                            
                            tooltip.style('opacity', 0);
                        });
                    
                    // 添加标签
                    const labelY = y + (segmentHeight / 2);
                    
                    // 左侧标签
                    svg.append('text')
                        .attr('x', width/2 - segmentWidth/2 - 10)
                        .attr('y', labelY)
                        .attr('text-anchor', 'end')
                        .attr('alignment-baseline', 'middle')
                        .attr('fill', '#374151')
                        .attr('font-weight', '600')
                        .attr('font-size', '12px')
                        .text(funnelData.labels[i]);
                    
                    // 数值标签
                    svg.append('text')
                        .attr('x', width/2)
                        .attr('y', labelY)
                        .attr('text-anchor', 'middle')
                        .attr('alignment-baseline', 'middle')
                        .attr('fill', '#111827')
                        .attr('font-weight', 'bold')
                        .attr('font-size', '14px')
                        .text(value.toLocaleString());
                    
                    // 右侧转化率标签
                    svg.append('text')
                        .attr('x', width/2 + segmentWidth/2 + 10)
                        .attr('y', labelY)
                        .attr('text-anchor', 'start')
                        .attr('alignment-baseline', 'middle')
                        .attr('fill', '#059669')
                        .attr('font-weight', '600')
                        .attr('font-size', '12px')
                        .text(funnelData.conversionRates[i]);
                }
            });
            
            // 添加标题
            svg.append('text')
                .attr('x', width / 2)
                .attr('y', -10)
                .attr('text-anchor', 'middle')
                .attr('fill', '#374151')
                .attr('font-weight', '600')
                .attr('font-size', '16px')
                .text('用户转化漏斗图');
            
            // 添加X轴标签
            svg.append('text')
                .attr('x', width / 2)
                .attr('y', height + 30)
                .attr('text-anchor', 'middle')
                .attr('fill', '#6B7280')
                .attr('font-size', '12px')
                .text('转化阶段');
            
            // 添加Y轴标签
            svg.append('text')
                .attr('transform', 'rotate(-90)')
                .attr('x', -height / 2)
                .attr('y', -80)
                .attr('text-anchor', 'middle')
                .attr('fill', '#6B7280')
                .attr('font-size', '12px')
                .text('用户数量');
            
            // 隐藏加载状态
            if (loadingElement) {
                loadingElement.style.display = 'none';
            }
        }
        
        // 刷新数据
        async function refreshData() {
            const refreshBtn = document.querySelector('button[onclick="refreshData()"]');
            const originalText = refreshBtn.innerHTML;
            
            refreshBtn.innerHTML = '<i class="fas fa-spinner fa-spin mr-2"></i>刷新中';
            refreshBtn.disabled = true;
            
            try {
                const response = await fetch('/api/refresh-funnel');
                if (!response.ok) throw new Error('刷新失败');
                
                const data = await response.json();
                
                // 重新加载页面
                window.location.reload();
            } catch (error) {
                console.error('刷新数据失败:', error);
                alert('刷新数据失败，请稍后重试');
                refreshBtn.innerHTML = originalText;
                refreshBtn.disabled = false;
            }
        }
        
        // 页面加载完成后初始化图表
        document.addEventListener('DOMContentLoaded', function() {
            // 等待D3.js加载
            if (typeof d3 !== 'undefined') {
                initProfessionalFunnel();
            } else {
                // 如果D3.js未加载，等待后重试
                setTimeout(function() {
                    if (typeof d3 !== 'undefined') {
                        initProfessionalFunnel();
                    } else {
                        console.error('D3.js 加载超时');
                        const loadingElement = document.getElementById('chartLoading');
                        if (loadingElement) {
                            loadingElement.innerHTML = `
                                <div class="text-center text-red-600">
                                    <i class="fas fa-exclamation-triangle text-3xl mb-4"></i>
                                    <p>D3.js 加载失败</p>
                                    <p class="text-sm mt-2">请检查网络连接后刷新页面</p>
                                </div>
                            `;
                        }
                    }
                }, 2000);
            }
            
            // 添加窗口大小变化监听
            window.addEventListener('resize', function() {
                if (typeof d3 !== 'undefined') {
                    initProfessionalFunnel();
                }
            });
        });
    </script>
</body>
</html>
'''

@app.route('/')
def index():
    """主页面 - 渲染漏斗图"""
    funnel_data = generate_funnel_data()
    current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    return render_template_string(
        HTML_TEMPLATE,
        funnel_data=funnel_data,
        current_time=current_time
    )

@app.route('/api/refresh-funnel')
def refresh_funnel():
    """API接口 - 刷新漏斗图数据"""
    # 在实际应用中，这里可以重新查询数据库或重新计算数据
    # 这里我们只返回成功状态，页面会重新加载
    return jsonify({
        'success': True,
        'message': '数据已刷新',
        'timestamp': datetime.now().isoformat()
    })

@app.route('/health')
def health():
    """健康检查接口"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat()
    })

if __name__ == '__main__':
    print("=" * 60)
    print("专业漏斗图数据可视化应用")
    print("=" * 60)
    print("访问地址: http://localhost:5000")
    print("API接口:")
    print("  - GET  /                 # 主页面")
    print("  - GET  /api/refresh-funnel  # 刷新数据")
    print("  - GET  /health          # 健康检查")
    print("=" * 60)
    
    app.run(host='0.0.0.0', port=5000, debug=True)
