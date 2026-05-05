<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { getAppointments } from '../../api/appointments'
import { updateAppointment } from '../../api/admin'
import { appointmentStatusLabel, appointmentStatusTagType } from '../../utils/labels'

const appointments = ref([])
const loading = ref(false)
const filterStatus = ref('')
const updatingId = ref(null)

async function load() {
  loading.value = true
  try {
    appointments.value = await getAppointments()
  } catch (e) {
    ElMessage.error(`加载失败：${e.message}`)
  } finally {
    loading.value = false
  }
}

async function changeStatus(row, newStatus) {
  if (newStatus === row.status) return
  updatingId.value = row.id
  try {
    const updated = await updateAppointment(row.id, { status: newStatus })
    Object.assign(row, updated)
    ElMessage.success('状态已更新')
  } catch (e) {
    ElMessage.error(`更新失败：${e.message}`)
  } finally {
    updatingId.value = null
  }
}

const filtered = computed(() => {
  if (!filterStatus.value) return appointments.value
  return appointments.value.filter(a => a.status === filterStatus.value)
})

onMounted(load)
</script>

<template>
  <div class="admin-appointments-view">
    <div class="page-header">
      <h2>预约管理</h2>
      <el-button @click="load">刷新</el-button>
    </div>

    <div class="filter-row">
      <el-select v-model="filterStatus" placeholder="全部状态" clearable style="width: 160px">
        <el-option label="待确认" value="pending" />
        <el-option label="已确认" value="confirmed" />
        <el-option label="已完成" value="completed" />
        <el-option label="已取消" value="cancelled" />
      </el-select>
      <span class="count-hint">共 {{ filtered.length }} 条</span>
    </div>

    <el-table v-loading="loading" :data="filtered" empty-text="暂无预约" stripe>
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="owner_id" label="主人ID" width="80" />
      <el-table-column prop="pet_id" label="宠物ID" width="80" />
      <el-table-column prop="consultation_id" label="问诊ID" width="80">
        <template #default="{ row }">{{ row.consultation_id || '-' }}</template>
      </el-table-column>
      <el-table-column label="预约时间" width="180">
        <template #default="{ row }">{{ new Date(row.appointment_time).toLocaleString() }}</template>
      </el-table-column>
      <el-table-column label="状态" width="140">
        <template #default="{ row }">
          <el-tag :type="appointmentStatusTagType(row.status)" size="small">{{ appointmentStatusLabel(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="remark" label="备注" />
      <el-table-column label="创建时间" width="160">
        <template #default="{ row }">{{ new Date(row.created_at).toLocaleString() }}</template>
      </el-table-column>
      <el-table-column label="操作" width="160" fixed="right">
        <template #default="{ row }">
          <el-select
            :model-value="row.status"
            size="small"
            :loading="updatingId === row.id"
            :disabled="updatingId === row.id"
            @change="(v) => changeStatus(row, v)"
          >
            <el-option label="待确认" value="pending" />
            <el-option label="已确认" value="confirmed" />
            <el-option label="已完成" value="completed" />
            <el-option label="已取消" value="cancelled" />
          </el-select>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<style scoped>
.admin-appointments-view { display: flex; flex-direction: column; gap: 16px; }
.page-header { display: flex; align-items: center; justify-content: space-between; }
.page-header h2 { margin: 0; font-size: 20px; color: #1f3a47; }
.filter-row { display: flex; gap: 12px; align-items: center; }
.count-hint { color: #64748b; font-size: 13px; white-space: nowrap; }
</style>
