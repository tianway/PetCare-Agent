<script setup>
import { ref, onMounted, computed } from 'vue'
import { getStatistics } from '../../api/admin'
import { riskLabel, sourceLabel } from '../../utils/labels'

const stats = ref(null)
const loading = ref(false)
const error = ref('')

async function load() {
  loading.value = true
  error.value = ''
  try {
    stats.value = await getStatistics()
  } catch (e) {
    if (String(e).includes('403')) {
      error.value = '当前角色无权查看统计'
    } else {
      error.value = e.message
    }
  } finally {
    loading.value = false
  }
}

const kpis = computed(() => {
  if (!stats.value) return []
  const s = stats.value
  return [
    { label: '注册主人', value: s.total_owners, hint: '累计建档主人数' },
    { label: '宠物总数', value: s.total_pets, hint: '累计建档宠物数' },
    { label: '总咨询', value: s.total_consultations, hint: '历史问诊总数' },
    { label: '今日咨询', value: s.consultations_today, hint: '今日新增问诊', highlight: true },
    { label: '总预约', value: s.total_appointments, hint: '累计预约数' },
    { label: '待处理预约', value: s.pending_appointments, hint: '状态 pending', warn: s.pending_appointments > 0 },
    { label: '在职医生', value: s.total_doctors, hint: 'is_active=true' },
    { label: '服务项目', value: s.total_service_items, hint: 'is_active=true' },
    { label: '在售宠物', value: s.total_sale_pets_available, hint: 'status=available' },
  ]
})

const riskDist = computed(() => {
  const m = stats.value?.consultations_by_risk || {}
  const total = Object.values(m).reduce((a, b) => a + b, 0) || 1
  return Object.entries(m).map(([k, v]) => ({
    key: k, label: riskLabel(k), count: v, pct: Math.round(v / total * 100),
  })).sort((a, b) => b.count - a.count)
})

const sourceDist = computed(() => {
  const m = stats.value?.consultations_by_source || {}
  const total = Object.values(m).reduce((a, b) => a + b, 0) || 1
  return Object.entries(m).map(([k, v]) => ({
    key: k, label: sourceLabel(k), count: v, pct: Math.round(v / total * 100),
  })).sort((a, b) => b.count - a.count)
})

function riskBarColor(key) {
  if (key === 'high' || key === '高风险') return '#dc2626'
  if (key === 'medium' || key === '中风险') return '#f59e0b'
  if (key === 'low' || key === '低风险') return '#10b981'
  return '#94a3b8'
}

const errorIsForbidden = computed(() => error.value === '当前角色无权查看统计')

onMounted(load)
</script>

<template>
  <div class="dashboard-view" v-loading="loading">
    <div class="page-header">
      <h2>概览</h2>
      <el-button size="small" @click="load">刷新</el-button>
    </div>
    <el-alert
      v-if="error && errorIsForbidden"
      :title="error"
      type="info"
      :closable="false"
    />
    <el-alert
      v-else-if="error"
      :title="`加载失败：${error}`"
      type="error"
      :closable="false"
    />

    <div class="kpi-grid" v-if="stats">
      <el-card v-for="k in kpis" :key="k.label" shadow="hover" class="kpi-card" :class="{ highlight: k.highlight, warn: k.warn }">
        <div class="kpi-num">{{ k.value }}</div>
        <div class="kpi-label">{{ k.label }}</div>
        <div class="kpi-hint">{{ k.hint }}</div>
      </el-card>
    </div>

    <div class="dist-row" v-if="stats">
      <el-card shadow="hover" class="dist-card">
        <template #header><span class="card-title">风险分布</span></template>
        <div v-if="riskDist.length === 0" class="empty">暂无数据</div>
        <div v-for="r in riskDist" :key="r.key" class="dist-item">
          <div class="dist-meta">
            <span>{{ r.label }}</span>
            <span class="dist-num">{{ r.count }} 例 · {{ r.pct }}%</span>
          </div>
          <div class="dist-bar"><div class="dist-fill" :style="{ width: r.pct + '%', background: riskBarColor(r.key) }" /></div>
        </div>
      </el-card>
      <el-card shadow="hover" class="dist-card">
        <template #header><span class="card-title">问诊来源分布</span></template>
        <div v-if="sourceDist.length === 0" class="empty">暂无数据</div>
        <div v-for="r in sourceDist" :key="r.key" class="dist-item">
          <div class="dist-meta">
            <span>{{ r.label }}</span>
            <span class="dist-num">{{ r.count }} 次 · {{ r.pct }}%</span>
          </div>
          <div class="dist-bar"><div class="dist-fill" :style="{ width: r.pct + '%', background: '#16677a' }" /></div>
        </div>
      </el-card>
    </div>
  </div>
</template>

<style scoped>
.dashboard-view { display: flex; flex-direction: column; gap: 16px; }
.page-header { display: flex; align-items: center; justify-content: space-between; }
.page-header h2 { margin: 0; font-size: 20px; color: #1f3a47; }
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 12px;
}
.kpi-card { text-align: left; }
.kpi-num { font-size: 32px; font-weight: 700; color: #16677a; line-height: 1; }
.kpi-card.highlight .kpi-num { color: #2563eb; }
.kpi-card.warn .kpi-num { color: #dc2626; }
.kpi-label { font-size: 14px; color: #1f3a47; margin-top: 6px; }
.kpi-hint { font-size: 12px; color: #94a3b8; margin-top: 2px; }
.dist-row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
@media (max-width: 768px) { .dist-row { grid-template-columns: 1fr; } }
.card-title { font-size: 15px; font-weight: 600; color: #1f3a47; }
.dist-item { margin-bottom: 12px; }
.dist-item:last-child { margin-bottom: 0; }
.dist-meta { display: flex; justify-content: space-between; font-size: 13px; color: #334e68; margin-bottom: 4px; }
.dist-num { color: #64748b; }
.dist-bar { height: 8px; background: #e5e9ef; border-radius: 4px; overflow: hidden; }
.dist-fill { height: 100%; transition: width 0.3s; }
.empty { color: #94a3b8; font-size: 13px; padding: 8px 0; }
</style>
