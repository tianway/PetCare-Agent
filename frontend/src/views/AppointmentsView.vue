<script setup>
import { ref, onMounted } from 'vue'
import { getAppointments, createAppointment } from '../api/appointments'
import { getPets } from '../api/pets'
import { getConsultations } from '../api/consultations'

const appointments = ref([])
const pets = ref([])
const showDialog = ref(false)
const loading = ref(false)
const saving = ref(false)

const dialogForm = ref({
  owner_id: null,
  pet_id: null,
  consultation_id: null,
  appointment_time: '',
  remark: '',
})

function nextAppointmentTime() {
  const d = new Date()
  d.setDate(d.getDate() + 1)
  d.setHours(10, 0, 0, 0)
  return d.toISOString().slice(0, 16)
}

async function loadAppointments() {
  loading.value = true
  try { appointments.value = await getAppointments() } catch {}
  finally { loading.value = false }
}

async function loadPets() {
  try { pets.value = await getPets() } catch {}
}

async function submitAppointment() {
  saving.value = true
  try {
    await createAppointment({
      ...dialogForm.value,
      appointment_time: new Date(dialogForm.value.appointment_time).toISOString(),
    })
    showDialog.value = false
    dialogForm.value = { owner_id: null, pet_id: null, consultation_id: null, appointment_time: nextAppointmentTime(), remark: '' }
    await loadAppointments()
  } catch (e) {
    alert(`创建失败：${e.message}`)
  } finally {
    saving.value = false
  }
}

function statusLabel(s) {
  const m = { pending: '待确认', confirmed: '已确认', completed: '已完成', cancelled: '已取消' }
  return m[s] || s || '-'
}

onMounted(() => {
  loadAppointments()
  loadPets()
  dialogForm.value.appointment_time = nextAppointmentTime()
})
</script>

<template>
  <div class="appointments-view">
    <div class="panel">
      <div class="toolbar">
        <h2>预约管理</h2>
        <el-button type="primary" size="small" @click="showDialog = true">新建预约</el-button>
      </div>
      <el-table v-loading="loading" :data="appointments" empty-text="暂无预约">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="pet_id" label="宠物ID" width="80" />
        <el-table-column prop="owner_id" label="主人ID" width="80" />
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag size="small">{{ statusLabel(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="appointment_time" label="预约时间" width="160">
          <template #default="{ row }">{{ new Date(row.appointment_time).toLocaleString() }}</template>
        </el-table-column>
        <el-table-column prop="remark" label="备注" />
      </el-table>
    </div>

    <el-dialog v-model="showDialog" title="新建预约" width="500px">
      <el-form label-width="100px" label-position="left">
        <el-form-item label="主人ID">
          <el-input v-model.number="dialogForm.owner_id" type="number" />
        </el-form-item>
        <el-form-item label="宠物ID">
          <el-select v-model.number="dialogForm.pet_id" placeholder="选择宠物" style="width:100%">
            <el-option v-for="p in pets" :key="p.id" :label="`${p.name}(ID:${p.id})`" :value="p.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="预约时间">
          <el-date-picker v-model="dialogForm.appointment_time" type="datetime" value-format="YYYY-MM-DDTHH:mm:ss" style="width:100%" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="dialogForm.remark" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showDialog = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitAppointment">确认创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.appointments-view { max-width: 1100px; margin: 0 auto; }
.panel {
  background: #fff;
  border: 1px solid #d9e2ec;
  border-radius: 8px;
  box-shadow: 0 8px 24px rgb(31 41 51 / 6%);
  padding: 18px;
}
.toolbar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }
.toolbar h2 { margin: 0; font-size: 18px; }
</style>