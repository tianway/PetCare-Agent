<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { getConsultations } from '../../api/consultations'
import RiskBadge from '../../components/RiskBadge.vue'
import { sourceLabel } from '../../utils/labels'

const consultations = ref([])
const loading = ref(false)
const filterPetId = ref('')
const filterRisk = ref('')

async function load() {
  loading.value = true
  try {
    const params = {}
    const id = Number(filterPetId.value)
    if (filterPetId.value && !Number.isNaN(id) && id > 0) params.pet_id = id
    consultations.value = await getConsultations(params)
  } catch (e) {
    ElMessage.error(`加载失败：${e.message}`)
  } finally {
    loading.value = false
  }
}

const filtered = computed(() => {
  if (!filterRisk.value) return consultations.value
  return consultations.value.filter(c => {
    const m = { high: '高风险', medium: '中风险', low: '低风险' }
    return c.risk_level === filterRisk.value || c.risk_level === m[filterRisk.value]
  })
})

const detailVisible = ref(false)
const detail = ref(null)
function viewDetail(row) {
  detail.value = row
  detailVisible.value = true
}

watch(filterPetId, load)
onMounted(load)
</script>

<template>
  <div class="admin-consultations-view">
    <div class="page-header">
      <h2>问诊记录</h2>
      <el-button @click="load">刷新</el-button>
    </div>

    <div class="filter-row">
      <el-input v-model="filterPetId" placeholder="按宠物 ID 筛选" clearable style="width: 180px" />
      <el-select v-model="filterRisk" placeholder="全部风险" clearable style="width: 140px">
        <el-option label="高风险" value="high" />
        <el-option label="中风险" value="medium" />
        <el-option label="低风险" value="low" />
      </el-select>
      <span class="count-hint">共 {{ filtered.length }} 条</span>
    </div>

    <el-table v-loading="loading" :data="filtered" empty-text="暂无问诊记录" stripe>
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="pet_id" label="宠物ID" width="80" />
      <el-table-column label="风险" width="100">
        <template #default="{ row }"><RiskBadge :level="row.risk_level" /></template>
      </el-table-column>
      <el-table-column prop="main_symptom" label="主诉" show-overflow-tooltip />
      <el-table-column label="来源" width="120">
        <template #default="{ row }">{{ sourceLabel(row.source) }}</template>
      </el-table-column>
      <el-table-column label="时间" width="160">
        <template #default="{ row }">{{ new Date(row.created_at).toLocaleString() }}</template>
      </el-table-column>
      <el-table-column label="操作" width="100" fixed="right">
        <template #default="{ row }">
          <el-button size="small" @click="viewDetail(row)">详情</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="detailVisible" title="问诊详情" width="640px">
      <div v-if="detail" class="detail-grid">
        <div><strong>宠物 ID：</strong>{{ detail.pet_id }}</div>
        <div><strong>风险等级：</strong><RiskBadge :level="detail.risk_level" /></div>
        <div><strong>来源：</strong>{{ sourceLabel(detail.source) }}</div>
        <div><strong>时间：</strong>{{ new Date(detail.created_at).toLocaleString() }}</div>
        <div class="full"><strong>主诉：</strong>{{ detail.main_symptom }}</div>
        <div><strong>持续时间：</strong>{{ detail.duration || '-' }}</div>
        <div><strong>精神状态：</strong>{{ detail.mental_status || '-' }}</div>
        <div><strong>食欲：</strong>{{ detail.appetite || '-' }}</div>
        <div><strong>排便：</strong>{{ detail.excretion || '-' }}</div>
        <div><strong>呕吐：</strong>{{ detail.vomiting || '-' }}</div>
        <div class="full"><strong>既往病史：</strong>{{ detail.medical_history || '-' }}</div>
        <div class="full"><strong>摘要：</strong><div class="block">{{ detail.summary }}</div></div>
        <div class="full"><strong>建议：</strong><div class="block">{{ detail.suggestion }}</div></div>
      </div>
    </el-dialog>
  </div>
</template>

<style scoped>
.admin-consultations-view { display: flex; flex-direction: column; gap: 16px; }
.page-header { display: flex; align-items: center; justify-content: space-between; }
.page-header h2 { margin: 0; font-size: 20px; color: #1f3a47; }
.filter-row { display: flex; gap: 12px; align-items: center; }
.count-hint { color: #64748b; font-size: 13px; }
.detail-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px 16px; font-size: 14px; }
.detail-grid .full { grid-column: 1 / span 2; }
.detail-grid strong { color: #52606d; font-weight: 500; margin-right: 4px; }
.detail-grid .block { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 8px; margin-top: 4px; white-space: pre-wrap; }
</style>
