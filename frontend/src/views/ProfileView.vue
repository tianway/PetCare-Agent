<script setup>
import { ref, onMounted } from 'vue'
import RiskBadge from '../components/RiskBadge.vue'
import { getPets } from '../api/pets'
import { getConsultations } from '../api/consultations'

const myPets = ref([])
const selectedPet = ref(null)
const petHistory = ref([])
const loading = ref(false)
const drawerVisible = ref(false)
const drawerLoading = ref(false)

async function loadMyPets() {
  try {
    myPets.value = await getPets()
  } catch {}
}

async function viewHistory(pet) {
  selectedPet.value = pet
  drawerVisible.value = true
  drawerLoading.value = true
  petHistory.value = []
  try {
    petHistory.value = await getConsultations({ pet_id: pet.id })
  } catch {
    petHistory.value = []
  } finally {
    drawerLoading.value = false
  }
}

onMounted(loadMyPets)
</script>

<template>
  <div class="profile-view">
    <div class="panel">
      <h2>我的宠物</h2>
      <p class="info-note">当前展示所有宠物，登录后将只显示属于你的。</p>
      <el-table v-loading="loading" :data="myPets" empty-text="暂无宠物档案" stripe>
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="name" label="名称" />
        <el-table-column prop="species" label="种类" />
        <el-table-column prop="breed" label="品种" />
        <el-table-column prop="age" label="年龄" />
        <el-table-column label="操作">
          <template #default="{ row }">
            <el-button size="small" @click="viewHistory(row)">查看历史</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <el-drawer v-model="drawerVisible" :title="selectedPet ? `${selectedPet.name} — 历史问诊` : ''" size="60%">
      <div v-loading="drawerLoading">
        <el-table :data="petHistory" empty-text="暂无问诊记录" stripe>
          <el-table-column prop="id" label="ID" width="60" />
          <el-table-column prop="main_symptom" label="主诉" />
          <el-table-column prop="risk_level" label="风险" width="100">
            <template #default="{ row }"><RiskBadge :level="row.risk_level" /></template>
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
.profile-view { display: flex; flex-direction: column; gap: 16px; max-width: 1100px; margin: 0 auto; width: 100%; }
.panel { background: #fff; border: 1px solid #d9e2ec; border-radius: 8px; box-shadow: 0 8px 24px rgb(31 41 51 / 6%); padding: 18px; }
.panel h2 { margin: 0 0 16px; font-size: 18px; }
.info-note { color: #64748b; font-size: 13px; margin: 0 0 12px; }
</style>