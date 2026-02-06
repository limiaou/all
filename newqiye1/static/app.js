const funnelData = {
    labels: {{ funnel_data.labels|tojson }},
    data: {{ funnel_data.data|tojson }},
    colors: {{ funnel_data.colors|tojson }},
    conversionRates: {{ funnel_data.conversion_rates|tojson }}
};

// 创作者排行
const creatorData = {
    labels: {{ creator_data.labels|tojson }}, 
    data: {{ creator_data.data|tojson }}       
};

// 产品使用情况表格数据
const user_name = {{ user_name|tojson }};
const created_date = {{ created_date|tojson }};
const dialogues_numbers = {{ dialogues_numbers|tojson }};
const dialogues_frequency = {{ dialogues_frequency|tojson }};

// 导出为图片功能
async function exportToImage() {
    const exportBtn = document.querySelector('button[onclick="exportToImage()"]');
    const originalText = exportBtn.innerHTML;
    const element = document.querySelector('.container');
    exportBtn.innerHTML = '<i class="fas fa-spinner fa-spin mr-2"></i> 导出中...';
    exportBtn.disabled = true;

    try {
        // 隐藏导出按钮
        document.querySelector('.flex.space-x-2.mt-2').style.visibility = 'hidden';

        // 处理 margin
        const originalMargin = element.style.margin;
        element.style.margin = '0';

        // 等待所有图表渲染完成
        await new Promise(resolve => setTimeout(resolve, 1000));

        // 使用html-to-image生成图片
        
        const dataUrl = await htmlToImage.toPng(element, {
            backgroundColor: '#ffffff',
            quality: 0.95,
            pixelRatio: 2
        });

        // 创建下载链接
        const link = document.createElement('a');
        link.download = `新启业用户数据分析报告_${new Date().toISOString().slice(0, 10)}.png`;
        link.href = dataUrl;
        link.click();

        // 恢复导出按钮
        document.querySelector('.flex.space-x-2.mt-2').style.visibility = 'visible';
        exportBtn.innerHTML = originalText;
        exportBtn.disabled = false;
        
        alert('图片导出成功！');
        element.style.margin = originalMargin;
    } catch (error) {
        console.error('导出图片失败:', error);
        alert('导出图片失败，请重试');
    } 
}


<!-- 修改导出为PDF功能 -->
async function exportToPDF() {
    const { jsPDF } = window.jspdf;

    const exportBtn = document.querySelector('button[onclick="exportToPDF()"]');
    const originalText = exportBtn.innerHTML;
    const actionBar = document.querySelector('.flex.space-x-2.mt-2');
    const element = document.querySelector('.container');

    exportBtn.innerHTML = '<i class="fas fa-spinner fa-spin mr-2"></i> 导出中...';
    exportBtn.disabled = true;

    try {
        actionBar.style.visibility = 'hidden';
        document.body.classList.add('exporting');

        /* ===== 2. 去掉 container margin ===== */
        const originalMargin = element.style.margin;
        element.style.margin = '0';

        await new Promise(r => requestAnimationFrame(r));

        const dataUrl = await htmlToImage.toPng(element, {
            backgroundColor: '#ffffff',
            pixelRatio: 2
        });

        /* ===== 5. 读取图片真实尺寸 ===== */
        const img = new Image();
        img.src = dataUrl;

        await new Promise(resolve => {
            img.onload = resolve;
        });

        const pdfWidth = img.width;
        const pdfHeight = img.height;

        /* ===== 6. 创建「内容尺寸 PDF」 ===== */
        const pdf = new jsPDF({
            orientation: pdfWidth > pdfHeight ? 'l' : 'p',
            unit: 'px',
            format: [pdfWidth, pdfHeight]
        });

        pdf.addImage(dataUrl, 'PNG', 0, 0, pdfWidth, pdfHeight);

        /* ===== 6. 保存 ===== */
        pdf.save(`新启业用户数据分析报告_${new Date().toISOString().slice(0, 10)}.pdf`);

        alert('PDF 导出成功！');
        
        /* ===== 7. 恢复样式 ===== */
        element.style.margin = originalMargin;

    } catch (error) {
        console.error('导出 PDF 失败:', error);
        alert('导出 PDF 失败，请重试');
    } 
}


// 创作者排行的动画
function renderCreatorRanking() {
    const list = document.getElementById('creatorList');
    if (!list) return;

    const labels = creatorData.labels || [];
    const values = creatorData.data || [];
    if (labels.length !== values.length) {
        list.innerHTML = '<div style="padding: 16px; color: #dc2626; font-weight: 600;">数据长度不一致，请检查！</div>';
        return;
    }

    const maxValue = Math.max(...values, 1);
    list.innerHTML = '';

    labels.forEach((label, index) => {
        const value = values[index] ?? 0;

        const row = document.createElement('div');
        row.className = 'creator-row';

        const nameCell = document.createElement('div');
        nameCell.className = 'creator-name';

        const badge = document.createElement('span');
        badge.className = 'ranking-badge';
        badge.textContent = index + 1;
        if (index === 0) badge.classList.add('top-1');
        if (index === 1) badge.classList.add('top-2');
        if (index === 2) badge.classList.add('top-3');

        const nameText = document.createElement('span');
        nameText.textContent = label;

        nameCell.appendChild(badge);
        nameCell.appendChild(nameText);

        const barWrapper = document.createElement('div');
        barWrapper.className = 'bar-wrapper';

        const bar = document.createElement('div');
        bar.className = 'bar';
        const percent = Math.max((value / maxValue) * 100, 3);
        bar.style.width = '0%';

        const valueTag = document.createElement('span');
        valueTag.className = 'bar-value';
        valueTag.textContent = value;

        barWrapper.appendChild(bar);
        barWrapper.appendChild(valueTag);

        row.appendChild(nameCell);
        row.appendChild(barWrapper);

        list.appendChild(row);

        requestAnimationFrame(() => {
            requestAnimationFrame(() => {
                bar.style.width = `${percent}%`;
            });
        });
    });

    if (labels.length <= 10) {
        list.style.maxHeight = 'unset';
    } else {
        list.style.maxHeight = '200px';
    }
}

// 渲染产品使用情况表格
function renderUsageLogTable() {
    const tableBody = document.getElementById('usageLogTable');
    if (!tableBody) return;

    // 检查数据完整性
    if (!user_name || !created_date || !dialogues_numbers || !dialogues_frequency) {
        tableBody.innerHTML = `
            <tr>
                <td colspan="4" class="px-6 py-4 text-center text-gray-500">
                    暂无数据可用
                </td>
            </tr>
        `;
        return;
    }

    // 清空表格
    tableBody.innerHTML = '';

    // 渲染表格数据
    user_name.forEach((name, index) => {
        const row = document.createElement('tr');
        row.className = index % 2 === 0 ? 'bg-white' : 'bg-gray-50';
        row.style.opacity = '0';
        row.style.transform = 'translateY(10px)';
        row.style.transition = 'opacity 0.3s ease, transform 0.3s ease';

        // 格式化日期（去除时间部分），如果没有则显示'未知日期'
        let dateStr = created_date && created_date[index] ? created_date[index] : '';
        if (dateStr) {
            try {
                // 只取日期部分，不要时间
                dateStr = dateStr.split(' ')[0];
                // 格式化为 YYYY-MM-DD（只要有 - 符号）
                if (dateStr.includes('-')) {
                    dateStr = dateStr.substring(0, 10);
                }
            } catch (e) {
                console.warn('日期格式化错误:', e);
                dateStr = '';
            }
        }
        if (!dateStr) {
            dateStr = '未知日期';
        }

        row.innerHTML = `
            <td class="truncate" title="${name || '未知用户'}">
                ${name || '未知用户'}
            </td>
            <td>${dateStr}</td>
            <td class="font-semibold text-blue-600">${dialogues_numbers[index] || 0}</td>
            <td class="font-semibold text-green-600">${dialogues_frequency[index] || 0}</td>
        `;

        tableBody.appendChild(row);

        // 添加渐入动画
        setTimeout(() => {
            row.style.opacity = '1';
            row.style.transform = 'translateY(0)';
        }, 50 * index);
    });
}

function initGrowthChart(){
    // 初始化用户增长趋势图
    const growthCtx = document.getElementById('growthChart').getContext('2d');
    // 修改用户增长趋势图配置
    new Chart(growthCtx, {
        type: 'line',
        data: {
            labels: {{ data.growth_labels|tojson }},
            datasets: [
                {
                    label: '新增用户数',
                    data: {{ data.growth_data|tojson }},
                    backgroundColor: 'rgba(59, 130, 246, 0.1)',
                    borderColor: 'rgba(59, 130, 246, 1)',
                    borderWidth: 2,
                    tension: 0.3,
                    fill: true,
                    pointBackgroundColor: 'rgba(59, 130, 246, 1)',
                    pointRadius: 4,
                    pointHoverRadius: 6,
                    yAxisID: 'y'  // 使用左侧Y轴
                },
                {
                    label: '月度对话数',
                    data: {{ data.monthly_dialogues_data|tojson }},
                    backgroundColor: 'rgba(16, 185, 129, 0.1)',
                    borderColor: 'rgba(16, 185, 129, 1)',
                    borderWidth: 2,
                    tension: 0.3,
                    fill: false,
                    pointBackgroundColor: 'rgba(16, 185, 129, 1)',
                    pointRadius: 4,
                    pointHoverRadius: 6,
                    borderDash: [5, 5],  // 虚线样式
                    yAxisID: 'y1'  // 使用右侧Y轴
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'top',
                    labels: {
                        font: { size: 11 },
                        usePointStyle: true
                    }
                },
                tooltip: {
                    mode: 'index',
                    intersect: false,
                    callbacks: {
                        label: function(context) {
                            let label = context.dataset.label || '';
                            if (label) {
                                label += ': ';
                            }
                            if (context.parsed.y !== null) {
                                label += context.parsed.y.toLocaleString();
                                if (context.dataset.label === '新增用户数') {
                                    label += '人';
                                } else if (context.dataset.label === '月度对话数') {
                                    label += '次';
                                }
                            }
                            return label;
                        }
                    }
                }
            },
            scales: {
                x: {
                    title: {
                        display: true,
                        text: '月份',
                        font: { size: 12 }
                    },
                    ticks: {
                        font: { size: 10 }
                    }
                },
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: '新增用户数',
                        font: { size: 12 }
                    },
                    ticks: {
                        precision: 0,
                        font: { size: 10 }
                    },
                    position: 'left'
                },
                y1: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: '对话数',
                        font: { size: 12 }
                    },
                    ticks: {
                        precision: 0,
                        font: { size: 10 }
                    },
                    position: 'right',
                    grid: {
                        drawOnChartArea: false  // 避免右侧网格线与左侧重叠
                    }
                }
            },
            animation: {
                duration: 2000,
                easing: 'easeOutQuart'
            }
        }
    });
}

// 初始化专业漏斗图
function initProfessionalFunnel() {
    const container = d3.select('#funnelChart');
    const loadingElement = document.getElementById('chartLoading');
    
    // 初始化工具提示
    const tooltip = d3.select("#funnelTooltip");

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
    const containerHeight = 250;
    const margin = { top: 10, right: 100, bottom: 40, left: 100 };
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
    const segmentHeight = (height-margin.bottom) / (funnelData.data.length - 1);
    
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
    
    // 添加X轴标签
    svg.append('text')
        .attr('x', width / 2)
        .attr('y', height + 35)
        .attr('text-anchor', 'middle')
        .attr('fill', '#6B7280')
        .attr('font-size', '12px')
        .text('转化阶段');
    
    // 添加Y轴标签
    svg.append('text')
        .attr('transform', 'rotate(-90)')
        .attr('x', -height / 2)
        .attr('y', -70)
        .attr('text-anchor', 'middle')
        .attr('fill', '#6B7280')
        .attr('font-size', '12px')
        .text('用户数量');
    
    // 隐藏加载状态
    if (loadingElement) {
        loadingElement.style.display = 'none';
    }
    console.log('漏斗图初始化成功');
}

// 数字动画效果
function animateNumber(elementId, targetNumber, suffix = '') {
    const element = document.getElementById(elementId);
    if (!element) return;
    
    // 先将元素内容设为0，确保动画从0开始
    element.textContent = '0' + suffix;
    
    const duration = 2000;
    const startTime = performance.now();
    
    function updateNumber(currentTime) {
        const elapsed = currentTime - startTime;
        const progress = Math.min(elapsed / duration, 1);
        const currentNumber = Math.floor(progress * targetNumber);
        element.textContent = currentNumber + suffix;
        
        if (progress < 1) {
            requestAnimationFrame(updateNumber);
        } else {
            // 确保最终值准确
            element.textContent = targetNumber + suffix;
        }
    }
    
    requestAnimationFrame(updateNumber);
}

// 渐显动画效果（用于百分比等，不跳动数字）
function animateFadeIn(elementId, targetNumber, decimals = 1, suffix = '') {
    const element = document.getElementById(elementId);
    if (!element) return;
    
    // 检查元素中是否已经有百分号或其他后缀
    const originalText = element.textContent;
    const hasPercent = originalText.includes('%');
    
    // 直接设置最终值（不跳动），保留原有的后缀
    if (hasPercent && !suffix) {
        // 如果元素中已有百分号且没有传递suffix，保留百分号
        element.textContent = targetNumber.toFixed(decimals) + '%';
    } else {
        element.textContent = targetNumber.toFixed(decimals) + suffix;
    }
    
    // 初始状态：完全透明
    element.style.opacity = '0';
    element.style.transition = 'none'; // 先禁用过渡，确保初始状态立即应用
    
    // 使用双重 requestAnimationFrame 确保样式已应用后再开始动画
    requestAnimationFrame(() => {
        requestAnimationFrame(() => {
            // 启用过渡并渐显到完全不透明
            element.style.transition = 'opacity 0.5s ease-in-out';
            element.style.opacity = '1';
        });
    });
}

// 页面加载时的淡入效果
document.addEventListener('DOMContentLoaded', () => {
    const cards = document.querySelectorAll('.card-hover');
    cards.forEach((card, index) => {
        setTimeout(() => {
            card.style.opacity = '1';
            card.style.transform = 'translateY(0)';
        }, 100 * index);
    });
});
// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    // 渲染创作者排行
    renderCreatorRanking();
    
    // 渲染产品使用情况表格
    renderUsageLogTable();
    
    // 初始化用户增长趋势图
    initGrowthChart();
    
    // 初始化漏斗图
    initProfessionalFunnel();
    
    // 延迟启动数字动画
    setTimeout(() => {
    //  animateNumber('validUsers', {{ data.total_users }});
    //  animateNumber('avgMonthly', {{ data.last_week_signups }});
    //  animateNumber('totalUsers', {{ data.total_users }});
    //  animateNumber('orderCount', {{ data.total_orders }});
    //  animateFadeIn('wechatPercentage', {{ data.wechat_percentage }}, 1);
    //  animateNumber('dialogueCount', {{ data.today_dialogues_frequency }}, '');
    }, 800);
});