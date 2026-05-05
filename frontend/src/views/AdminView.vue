<script setup>
import { ref, onMounted } from 'vue'
import { getStatistics } from '../api/admin'
import { getPets } from '../api/pets'
import { getConsultations } from '../api/consultations'
import { getAppointments } from '../api/appointments'
import RiskBadge from '../components/RiskBadge.vue'

const stats = ref(null)
const pets = ref([])
const consultations = ref([])
const appointments = ref([])
const loading = ref(false)

const tabs = ['宠物', '问诊', '预约']

async function load() {
  loading.value = true
  try {
    const [s, p, c, a] = await Promise.all([
      getStatistics(),
      getPets(),
      getConsultations(),
      getAppointments(),
    ])
    stats.value = s
    pets.value = p
    consultations.value = c
    appointments.value = a
  } catch {}
  finally { loading.value = false }
}

onMounted(load)
</script>

<template>
  <div class="admin-view">
    <div v-if="stats" class="stat-cards">
      <el-card shadow="hover">
        <div class="stat-num">{{ stats.total_consultations }}</div>
        <div class="stat-label">总咨询数</div>
      </el-card>
      <el-card shadow="hover">
        <div class="stat-num">{{ stats.consultations_today }}</div>
        <div class="stat-label">今日咨询</div>
      </el-card>
      <el-card shadow="hover">
        <div class="stat-num">{{ stats.pending_appointments }}</div>
        <div class="stat-label">待处理预约</div>
      </el-card>
      <el-card shadow="hover">
        <div class="stat-num">{{ stats.consultations_by_risk?.高风险 || stats.consultations_by_risk?.high || 0 }}</div>
        <div class="stat-label">高风险数</div>
      </el-card>
    </div>

    <el-tabs v-loading="loading" default-tab="宠物">
      <el-tab-pane label="宠物" name="宠物">
        <el-table :data="pets" empty-text="暂无数据">
          <el-table-column prop="id" label="ID" width="60" />
          <el-table-column prop="name" label="名称" />
          <el-table-column prop="species" label="种类" />
          <el-table-column prop="breed" label="品种" />
          <el-table-column prop="age" label="年龄" />
        </el-table>
      </el-tab-pane>
      <el-tab-pane label="问诊" name="问诊">
        <el-table :data="consultations" empty-text="暂无数据">
          <el-table-column prop="id" label="ID" width="60" />
          <el-table-column prop="pet_id" label="宠物ID" width="80" />
          <el-table-column prop="risk_level" label="风险" width="80">
            <template #default="{ row }"><RiskBadge :level="row.risk_level" /></template>
          </el-table-column>
          <el-table-column prop="main_symptom" label="主诉" />
          <el-table-column prop="created_at" label="时间" width="160">
            <template #default="{ row }">{{ new Date(row.created_at).toLocaleString() }}</template>
          </el-table-column>
        </el-table>
      </el-tab-pane>
      <el-tab-pane label="预约" name="预约">
        <el-table :data="appointments" empty-text="暂无数据">
          <el-table-column prop="id" label="ID" width="60" />
          <el-table-column prop="pet_id" label="宠物ID" width="80" />
          <el-table-column prop="status" label="状态" width="100" />
          <el-table-column prop="appointment_time" label="时间" width="160">
            <template #default="{ row }">{{ new Date(row.appointment_time).toLocaleString() }}</template>
          </el-table-column>
        </el-table>
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<style scoped>
.admin-view { max-width: 1100px; margin: 0 auto; display: flex; flex-direction: column; gap: 16px; }
.stat-cards { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
.stat-card { text-align: center; }
.stat-num { font-size: 28px; font-weight: 700; color: #16677a; }
.stat-label { font-size: 13px; color: #52606d; margin-top: 4px; }
</style>