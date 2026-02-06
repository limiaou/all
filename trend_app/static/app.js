document.addEventListener('DOMContentLoaded', function() {
    // 全局变量
    let allData = null;
    let currentChart = null;
    let isMonthlyView = true;
    let currentMonth = null;
    
    // 初始化
    init();
    
    async function init() {
        // 加载数据
        await loadData();
        
        // 初始化月度视图
        renderMonthlyView();
        
        // 绑定事件
        document.getElementById('back-to-monthly').addEventListener('click', function() {
            renderMonthlyView();
        });
    }
    
    async function loadData() {
        try {
            const response = await fetch('/api/data');
            allData = await response.json();
            
            // 更新数据摘要
            updateDataSummary();
        } catch (error) {
            console.error('加载数据失败:', error);
            alert('无法加载数据，请刷新页面重试。');
        }
    }
    
    function updateDataSummary() {
        if (!allData || !allData.monthly) return;
        
        const monthlyData = allData.monthly;
        const totalNewUsers = monthlyData.reduce((sum, item) => sum + item.new_users, 0);
        const totalConversations = monthlyData.reduce((sum, item) => sum + item.conversations, 0);
        
        document.getElementById('total-new-users').textContent = totalNewUsers.toLocaleString();
        document.getElementById('total-conversations').textContent = totalConversations.toLocaleString();
        
        if (monthlyData.length > 0) {
            const firstMonth = monthlyData[0].month;
            const lastMonth = monthlyData[monthlyData.length - 1].month;
            document.getElementById('current-period').textContent = `${firstMonth} 至 ${lastMonth}`;
        }
    }
    
    function renderMonthlyView() {
        isMonthlyView = true;
        currentMonth = null;
        
        // 更新UI
        document.getElementById('chart-title').textContent = '月度趋势图';
        document.getElementById('chart-subtitle').textContent = '新增用户与对话数趋势 (点击柱状图查看日度详情)';
        document.getElementById('back-to-monthly').style.display = 'none';
        
        // 渲染图表
        renderChart(allData.monthly, 'month', '月度');
        
        // 更新表格
        updateDataTable(allData.monthly, 'month');
    }
    
    function renderDailyView(month) {
        isMonthlyView = false;
        currentMonth = month;
        
        // 更新UI
        document.getElementById('chart-title').textContent = `日度趋势图 - ${month}`;
        document.getElementById('chart-subtitle').textContent = '每日新增用户与对话数趋势';
        document.getElementById('back-to-monthly').style.display = 'flex';
        
        // 获取该月的日度数据
        const dailyData = allData.daily[month] || [];
        
        // 渲染图表
        renderChart(dailyData, 'date', '日度');
        
        // 更新表格
        updateDataTable(dailyData, 'date');
    }
    
    function renderChart(data, timeField, timeLabel) {
        const canvas = document.getElementById('trendChart');
        const ctx = canvas.getContext('2d');
        
        // 销毁现有图表
        if (currentChart) {
            currentChart.destroy();
        }
        
        // 准备数据
        const labels = data.map(item => item[timeField]);
        const newUsersData = data.map(item => item.new_users);
        const conversationsData = data.map(item => item.conversations);
        
        // 创建图表
        currentChart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: labels,
                datasets: [
                    {
                        label: '新增用户',
                        data: newUsersData,
                        backgroundColor: 'rgba(54, 162, 235, 0.2)',
                        borderColor: 'rgba(54, 162, 235, 1)',
                        borderWidth: 3,
                        fill: true,
                        tension: 0.4,
                        pointBackgroundColor: 'rgba(54, 162, 235, 1)',
                        pointRadius: 5,
                        pointHoverRadius: 8
                    },
                    {
                        label: '对话数',
                        data: conversationsData,
                        backgroundColor: 'rgba(255, 99, 132, 0.2)',
                        borderColor: 'rgba(255, 99, 132, 1)',
                        borderWidth: 3,
                        fill: true,
                        tension: 0.4,
                        pointBackgroundColor: 'rgba(255, 99, 132, 1)',
                        pointRadius: 5,
                        pointHoverRadius: 8
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: {
                    intersect: false,
                    mode: 'index'
                },
                plugins: {
                    tooltip: {
                        mode: 'index',
                        intersect: false,
                        callbacks: {
                            label: function(context) {
                                let label = context.dataset.label || '';
                                if (label) {
                                    label += ': ';
                                }
                                label += context.parsed.y.toLocaleString();
                                return label;
                            }
                        }
                    },
                    legend: {
                        display: false
                    }
                },
                scales: {
                    x: {
                        title: {
                            display: true,
                            text: timeLabel,
                            font: {
                                size: 14,
                                weight: 'bold'
                            }
                        },
                        grid: {
                            display: true,
                            color: 'rgba(0, 0, 0, 0.05)'
                        }
                    },
                    y: {
                        beginAtZero: true,
                        title: {
                            display: true,
                            text: '数量',
                            font: {
                                size: 14,
                                weight: 'bold'
                            }
                        },
                        grid: {
                            display: true,
                            color: 'rgba(0, 0, 0, 0.05)'
                        },
                        ticks: {
                            callback: function(value) {
                                return value.toLocaleString();
                            }
                        }
                    }
                },
                onClick: (evt, elements) => {
                    // 只在月度视图下允许点击切换
                    if (!isMonthlyView || elements.length === 0) return;
                    
                    const elementIndex = elements[0].index;
                    const month = allData.monthly[elementIndex].month;
                    
                    renderDailyView(month);
                }
            }
        });
    }
    
    function updateDataTable(data, timeField) {
        const tableBody = document.getElementById('dataTableBody');
        tableBody.innerHTML = '';
        
        data.forEach(item => {
            const row = document.createElement('tr');
            
            // 时间列
            const timeCell = document.createElement('td');
            timeCell.textContent = item[timeField];
            row.appendChild(timeCell);
            
            // 新增用户列
            const newUsersCell = document.createElement('td');
            newUsersCell.textContent = item.new_users.toLocaleString();
            row.appendChild(newUsersCell);
            
            // 对话数列
            const conversationsCell = document.createElement('td');
            conversationsCell.textContent = item.conversations.toLocaleString();
            row.appendChild(conversationsCell);
            
            // 用户/对话比列
            const ratioCell = document.createElement('td');
            const ratio = (item.conversations / item.new_users).toFixed(2);
            ratioCell.textContent = ratio;
            row.appendChild(ratioCell);
            
            tableBody.appendChild(row);
        });
    }
});