<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import * as echarts from 'echarts'
import { useRouter } from 'vue-router'
import { useSessionStore } from '@/store/sessions'

const router = useRouter()
const store = useSessionStore()

const overview = ref(null)
const error = ref('')
const trendEl = ref(null)
let trendChart = null
const currency = (value) => '¥' + Number(value || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
function drawTrend() {
  if (!trendEl.value || !overview.value) return
  trendChart?.dispose()
  trendChart = echarts.init(trendEl.value)
  trendChart.setOption({
    grid: { left: 54, right: 24, top: 28, bottom: 42 },
    tooltip: { trigger: 'axis', valueFormatter: (value) => currency(value) },
    xAxis: { type: 'category', boundaryGap: false, data: overview.value.trend.map((row) => row.day.slice(5)), axisLabel: { color: '#64748b' } },
    yAxis: { type: 'value', axisLabel: { color: '#64748b' }, splitLine: { lineStyle: { color: '#edf2f7' } } },
    series: [{ type: 'line', name: '销售额', smooth: true, showSymbol: false,
      areaStyle: { color: 'rgba(39,131,99,.09)' }, lineStyle: { width: 3, color: '#278363' },
      itemStyle: { color: '#278363' }, data: overview.value.trend.map((row) => row.sales_amount) }],
  })
}
onMounted(async () => {
  try {
    const response = await fetch('/api/ecommerce/overview')
    if (!response.ok) throw new Error('经营数据暂不可用，请检查 MySQL')
    overview.value = await response.json()
    await nextTick()
    drawTrend()
    window.addEventListener('resize', drawTrend)
  } catch (cause) { error.value = cause.message }
})
onBeforeUnmount(() => { window.removeEventListener('resize', drawTrend); trendChart?.dispose() })
const statCards = computed(() => [
  { label: '已支付销售额', value: currency(overview.value?.kpi.sales_amount), icon: 'Money', color: '#2563eb' },
  { label: '支付订单', value: overview.value?.kpi.paid_orders ?? '—', icon: 'Tickets', color: '#059669' },
  { label: '客单价', value: currency(overview.value?.kpi.avg_order_value), icon: 'TrendCharts', color: '#d97706' },
  { label: '退款率', value: overview.value ? overview.value.kpi.refund_rate + '%' : '—', icon: 'RefreshLeft', color: '#7c3aed' },
])
</script>

<template>
  <div class="dashboard">
    <div class="dashboard-header">
      <div>
        <div class="dashboard-eyebrow">COMMERCE / OVERVIEW</div>
        <h1 class="dashboard-title">经营概览</h1>
        <p class="dashboard-subtitle">查看订单与商品表现，发现值得继续追问的数据。</p>
      </div>
      <el-button type="primary" @click="router.push('/analysis')">＋ 新建查询</el-button>
    </div>
    <el-alert v-if="error" :title="error" type="error" :closable="false" class="overview-error" />
    <div class="data-source"><span class="data-source-dot"></span><strong>电商业务数据库</strong><span class="data-source-divider"></span><span>当前为演示数据</span><span class="data-source-end">订单 · 商品 · 销售</span></div>

    <!-- ═══ Stats ═══ -->
    <div class="stats-grid">
      <div
        v-for="card in statCards"
        :key="card.label"
        class="stat-card"
      >
        <div class="stat-index">{{ String(statCards.indexOf(card) + 1).padStart(2, '0') }}</div>
        <div class="stat-info">
          <div class="stat-value">{{ card.value }}</div>
          <div class="stat-label">{{ card.label }}</div>
        </div>
      </div>
    </div>

    <div class="insight-grid">
      <section class="dashboard-card insight-main">
        <div class="card-header"><span><em>SALES TREND</em>近 30 天销售走势</span><small>仅统计已支付订单</small></div>
        <div v-if="overview?.trend.length" ref="trendEl" class="trend-chart"></div>
        <div v-else class="card-empty">暂无可展示的销售数据</div>
      </section>
      <section class="dashboard-card insight-side">
        <div class="card-header"><span><em>CATEGORY MIX</em>类目表现</span><small>按销售额排序</small></div>
        <div class="category-list">
          <div v-for="item in overview?.categories || []" :key="item.category" class="category-item">
            <div class="category-line"><strong>{{ item.category }}</strong><span>{{ currency(item.sales_amount) }}</span></div>
            <div class="category-track"><div :style="{ width: (overview?.categories?.[0]?.sales_amount ? item.sales_amount / overview.categories[0].sales_amount * 100 : 0) + '%' }"></div></div>
            <small>销量 {{ item.units_sold }} 件</small>
          </div>
        </div>
      </section>
    </div>
    <p v-if="overview" class="metric-note">指标口径：{{ overview.metric_note }}</p>

    <!-- ═══ Two-column ═══ -->
    <div class="dashboard-grid">
      <!-- Recent Tasks -->
      <div class="dashboard-card">
        <div class="card-header">
          <span><em>RECENT QUERIES</em>最近查询</span>
        </div>
        <div class="card-body">
          <div v-if="store.recentSessions.length === 0" class="card-empty">
            暂无查询记录，进入智能查询即可使用内置电商演示数据。
          </div>
          <div
            v-for="s in store.recentSessions"
            :key="s.id"
            class="recent-item"
            @click="router.push('/analysis'); store.select(s.id)"
          >
            <div class="recent-info">
              <div class="recent-title">{{ s.title }}</div>
              <div class="recent-meta">
                <span class="mode-tag" :class="s.tool">
                  {{ s.tool === 'sql' ? 'SQL' : s.tool === 'log' ? 'LOG' : '通用' }}
                </span>
                <span class="recent-time">{{ new Date(s.createdAt).toLocaleDateString('zh-CN', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }) }}</span>
              </div>
            </div>
            <span class="recent-msgs">{{ s.messages.length }} 条消息</span>
          </div>
        </div>
      </div>

      <!-- Quick Actions -->
      <div class="dashboard-card">
        <div class="card-header">
          <span><em>EXPLORE</em>继续探索</span>
        </div>
        <div class="card-body">
          <div class="action-grid">
            <button class="action-btn" @click="router.push('/analysis')">
              <el-icon :size="22"><TrendCharts /></el-icon>
              <span class="action-label">查询订单数据</span>
              <span class="action-desc">输入问题，查看查询结果和图表</span>
            </button>
            <button class="action-btn" @click="router.push('/ecommerce-admin')">
              <el-icon :size="22"><Goods /></el-icon>
              <span class="action-label">管理电商数据</span>
              <span class="action-desc">维护商品、查看订单与状态</span>
            </button>
            <button class="action-btn" @click="router.push('/sql-workspace')">
              <el-icon :size="22"><Document /></el-icon>
              <span class="action-label">SQL 工作台</span>
              <span class="action-desc">浏览数据结构，编写和执行查询</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.dashboard {
  max-width: 1100px;
  margin: 0 auto;
  padding: 36px 32px;
}

.dashboard-header {
  margin-bottom: 28px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.dashboard-title {
  margin: 0;
  font-size: 24px;
  font-weight: 700;
  color: #1e293b;
  letter-spacing: -0.02em;
}

.dashboard-subtitle {
  margin: 4px 0 0;
  font-size: 14px;
  color: #64748b;
}

/* ── Stats ── */
.stats-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 28px;
}

.stat-card {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  padding: 18px 20px;
  display: flex;
  align-items: center;
  gap: 14px;
}

.stat-icon {
  width: 44px;
  height: 44px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.stat-value {
  font-size: 26px;
  font-weight: 700;
  color: #1e293b;
  line-height: 1.1;
}

.stat-label {
  font-size: 12px;
  color: #64748b;
  font-weight: 500;
  margin-top: 2px;
}

/* ── Grid ── */
.dashboard-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.dashboard-card {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  overflow: hidden;
}

.dashboard-card .card-header {
  padding: 12px 18px;
  font-size: 13px;
  font-weight: 600;
  color: #475569;
  background: #f8fafc;
  border-bottom: 1px solid #e2e8f0;
}

.dashboard-card .card-body {
  padding: 14px 18px;
}

.card-empty {
  color: #94a3b8;
  font-size: 13px;
  padding: 16px 0;
}

/* ── Recent Items ── */
.recent-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 0;
  border-bottom: 1px solid #f1f5f9;
  cursor: pointer;
  transition: color 0.1s;
}
.recent-item:last-child { border-bottom: none; }
.recent-item:hover .recent-title { color: #2563eb; }

.recent-title {
  font-size: 13px;
  font-weight: 500;
  color: #1e293b;
}
.recent-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 3px;
}

.mode-tag {
  font-size: 10px;
  font-weight: 700;
  padding: 1px 5px;
  border-radius: 3px;
  letter-spacing: 0.05em;
}
.mode-tag.sql { background: #dbeafe; color: #1d4ed8; }
.mode-tag.log { background: #d1fae5; color: #059669; }

.recent-time {
  font-size: 11px;
  color: #94a3b8;
}
.recent-msgs {
  font-size: 11px;
  color: #94a3b8;
}

/* ── Quick Actions ── */
.action-grid {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.action-btn {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  background: #ffffff;
  cursor: pointer;
  text-align: left;
  transition: all 0.15s;
  font-family: inherit;
  color: #475569;
}
.action-btn:hover {
  border-color: #2563eb;
  background: #fafbff;
  color: #1e293b;
}

.action-label {
  font-size: 14px;
  font-weight: 600;
}

.action-desc {
  font-size: 12px;
  color: #94a3b8;
  margin-left: auto;
}
.overview-error { margin-bottom: 18px; }
.insight-grid { display: grid; grid-template-columns: minmax(0, 1.7fr) minmax(280px, 1fr); gap: 16px; margin: 16px 0 10px; }
.insight-grid .card-header { display: flex; align-items: center; justify-content: space-between; }
.insight-grid .card-header small { color: #94a3b8; font-size: 12px; font-weight: 400; }
.trend-chart { height: 290px; width: 100%; }
.category-list { padding: 18px 22px; display: flex; flex-direction: column; gap: 18px; }
.category-line { display: flex; align-items: center; justify-content: space-between; font-size: 13px; color: #334155; margin-bottom: 8px; }
.category-line strong { font-weight: 600; }
.category-track { height: 7px; background: #edf2f7; border-radius: 10px; overflow: hidden; }
.category-track div { height: 100%; background: linear-gradient(90deg, #2563eb, #38bdf8); border-radius: inherit; }
.category-item small { display: block; color: #94a3b8; margin-top: 5px; }
.metric-note { color: #94a3b8; font-size: 12px; margin: 10px 0 20px; }
@media (max-width: 900px) { .insight-grid { grid-template-columns: 1fr; } }

/* Editorial commerce dashboard */
.dashboard { max-width: 1380px; padding: 46px clamp(24px, 4vw, 64px) 70px; }
.dashboard-header { align-items: end; margin-bottom: 28px; }
.dashboard-eyebrow, .card-header em { display: block; font-size: 10px; font-style: normal; font-weight: 700; letter-spacing: .16em; color: #8a9b8e; margin-bottom: 8px; }
.dashboard-title { font-size: 36px; letter-spacing: -.045em; color: #202a26; line-height: 1.12; }
.dashboard-subtitle { margin-top: 10px; color: #78847d; font-size: 13px; }
.dashboard-header :deep(.el-button--primary) { height: 40px; background: #1d7055; border-color: #1d7055; padding: 0 18px; font-size: 12px; }
.dashboard-header :deep(.el-button--primary:hover) { background: #15583f; border-color: #15583f; }
.data-source { display: flex; align-items: center; gap: 9px; padding: 11px 14px; background: #f0f5f0; border: 1px solid #e2eae2; border-radius: 7px; margin-bottom: 20px; color: #829187; font-size: 11px; }
.data-source strong { color: #345f49; font-weight: 600; }
.data-source-dot { width: 7px; height: 7px; background: #278363; border-radius: 50%; }
.data-source-divider { height: 13px; width: 1px; background: #cbd8cd; margin: 0 4px; }
.data-source-end { margin-left: auto; }
.stats-grid { gap: 0; margin-bottom: 20px; background: #fff; border: 1px solid #e5eae5; border-radius: 9px; overflow: hidden; }
.stat-card { position: relative; display: block; border: 0; border-right: 1px solid #e5eae5; border-radius: 0; padding: 22px 24px 25px; min-height: 130px; }
.stat-card:last-child { border-right: 0; }
.stat-index { position: absolute; right: 23px; top: 21px; font: 12px Georgia, serif; color: #b8c4b9; }
.stat-info { display: flex; flex-direction: column-reverse; }
.stat-label { font-size: 12px; color: #718178; margin: 0 0 25px; }
.stat-value { font-size: clamp(23px, 2.2vw, 31px); letter-spacing: -.045em; color: #202a26; font-weight: 650; }
.insight-grid, .dashboard-grid { gap: 20px; }
.insight-grid { grid-template-columns: minmax(0, 1.7fr) minmax(300px, 1fr); margin: 0 0 20px; }
.dashboard-card { border-color: #e5eae5; border-radius: 9px; }
.dashboard-card .card-header { background: #fff; border: 0; padding: 24px 25px 14px; color: #26372e; font-size: 16px; }
.insight-grid .card-header small { color: #9ca9a0; font-size: 11px; background: #f5f7f4; border: 1px solid #e9eee8; border-radius: 4px; padding: 6px 8px; }
.trend-chart { height: 290px; }
.category-list { padding: 11px 25px 22px; gap: 0; }
.category-item { border-top: 1px solid #eff2ee; padding: 15px 0 10px; }
.category-line { color: #34443a; margin-bottom: 10px; }
.category-line strong { font-weight: 600; }
.category-track { background: #edf2ed; height: 5px; }
.category-track div { background: #278363; }
.category-item small { color: #9ba89d; text-align: right; }
.metric-note { color: #9ba89d; font-size: 11px; margin: -7px 0 20px; }
.dashboard-card .card-body { padding: 0 25px 18px; }
.recent-item { border-top: 1px solid #eff2ee; border-bottom: 0; padding: 15px 0; }
.recent-title { color: #35463b; }
.recent-item:hover .recent-title { color: #19735b; }
.mode-tag.sql { background: #e8f2e9; color: #247452; }
.action-grid { gap: 0; }
.action-btn { border: 0; border-top: 1px solid #eff2ee; border-radius: 0; padding: 17px 0; color: #19735b; }
.action-btn:hover { background: transparent; color: #14583f; }
.action-label { color: #2f4035; font-size: 12px; }
.action-desc { color: #9ba89d; font-size: 11px; }
@media (max-width: 1000px) { .stats-grid { grid-template-columns: repeat(2, 1fr); } .stat-card:nth-child(2) { border-right: 0; } .stat-card:nth-child(-n+2) { border-bottom: 1px solid #e5eae5; } }
@media (max-width: 780px) { .dashboard { padding: 28px 18px 48px; } .dashboard-title { font-size: 28px; } .insight-grid, .dashboard-grid { grid-template-columns: 1fr; } }
@media (max-width: 520px) { .dashboard-header { align-items: start; flex-direction: column; } .stats-grid { grid-template-columns: 1fr; } .stat-card { border-right: 0; border-bottom: 1px solid #e5eae5; } .stat-card:last-child { border-bottom: 0; } .data-source-end, .action-desc { display: none; } }
</style>
