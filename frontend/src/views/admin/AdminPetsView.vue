<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getPets } from '../../api/pets'
import { getConsultations } from '../../api/consultations'
import RiskBadge from '../../components/RiskBadge.vue'
import { sourceLabel } from '../../utils/labels'

const pets = ref([])
const loading = ref(false)
const drawerVisible = ref(false)
const drawerPet = ref(null)
const drawerHistory = ref([])
const drawerLoading = ref(false)
const router = useRouter()

async function load() {
  loading.value = true
  try {
    pets.value = await getPets()
  } catch (e) {
    ElMessage.error(`加载失败：${e.message}`)
  } finally {
    loading.value = false
  }
}

async function viewHistory(pet) {
  drawerPet.value = pet
  drawerVisible.value = true
  drawerHistory.value = []
  drawerLoading.value = true
  try {
    drawerHistory.value = await getConsultations({ pet_id: pet.id })
  } catch (e) {
    ElMessage.error(`加载历史失败：${e.message}`)
  } finally {
    drawerLoading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="admin-pets-view">
    <div class="page-header">
      <h2>宠物档案</h2>
      <div class="header-actions">
        <el-button @click="load">刷新</el-button>
        <el-button type="primary" @click="router.push('/admin/pets/new')">新增建档</el-button>
      </div>
    </div>

    <el-table v-loading="loading" :data="pets" empty-text="暂无宠物" stripe>
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="name" label="名称" width="100" />
      <el-table-column prop="species" label="种类" width="80" />
      <el-table-column prop="breed" label="品种" width="120" />
      <el-table-column prop="age" label="年龄" width="80" />
      <el-table-column prop="gender" label="性别" width="60" />
      <el-table-column label="体重" width="80">
        <template #default="{ row }">{{ row.weight_kg != null ? `${row.weight_kg} kg` : '-' }}</template>
      </el-table-column>
      <el-table-column prop="owner_id" label="主人ID" width="80" />
      <el-table-column label="建档时间" width="160">
        <template #default="{ row }">{{ new Date(row.created_at).toLocaleString() }}</template>
      </el-table-column>
      <el-table-column label="操作" width="120" fixed="right">
        <template #default="{ row }">
          <el-button size="small" @click="viewHistory(row)">查看历史</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-drawer v-model="drawerVisible" :title="drawerPet ? `${drawerPet.name} — 历史问诊` : ''" size="60%">
      <div v-loading="drawerLoading">
        <el-table :data="drawerHistory" empty-text="暂无问诊记录" stripe>
          <el-table-column prop="id" label="ID" width="60" />
          <el-table-column label="风险" width="100">
            <template #default="{ row }"><RiskBadge :level="row.risk_level" /></template>
          </el-table-column>
          <el-table-column prop="main_symptom" label="主诉" />
          <el-table-column label="来源" width="120">
            <template #default="{ row }">{{ sourceLabel(row.source) }}</template>
          </el-table-column>
          <el-table-column label="时间" width="160">
            <template #default="{ row }">{{ new Date(row.created_at).toLocaleString() }}</template>
          </el-table-column>
        </el-table>
      </div>
    </el-drawer>
  </div>
</template>

<style scoped>
.admin-pets-view { display: flex; flex-direction: column; gap: 16px; }
.page-header { display: flex; align-items: center; justify-content: space-between; }
.page-header h2 { margin: 0; font-size: 20px; color: #1f3a47; }
.header-actions { display: flex; gap: 8px; }
</style>
