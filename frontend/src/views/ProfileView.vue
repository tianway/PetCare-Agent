<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import RiskBadge from '../components/RiskBadge.vue'
import { getPets, createPet } from '../api/pets'
import { getConsultations, createConsultation } from '../api/consultations'
import { createOwner } from '../api/owners'
import { getTriage } from '../api/owners'

const session = reactive({ ownerId: null, petId: null, petName: '' })
const myPets = ref([])
const selectedPet = ref(null)
const petHistory = ref([])
const triageResult = ref(null)
const saving = ref(false)
const statusMsg = ref('')

const form = reactive({
  ownerName: '张女士',
  phone: '13800000000',
  petName: '雪球',
  species: '猫',
  breed: '英短',
  age: '2岁',
  gender: '雌性',
  weightKg: 4.2,
  symptom: '猫咪腹泻 3 天，食欲下降，精神不好，没有便血。',
  duration: '3天',
  mentalStatus: '精神较差',
  appetite: '食欲下降',
  excretion: '腹泻，无便血',
  vomiting: '无呕吐',
  medicalHistory: '暂无已知病史',
})

function summaryLines(s) {
  return String(s || '').split(/[；;]/).map(i => i.trim()).filter(Boolean)
}

async function runTriage() {
  try {
    triageResult.value = await getTriage({
      text: form.symptom,
      pet_name: form.petName,
      species: form.species,
      breed: form.breed,
      age: form.age,
      gender: form.gender,
      weight_kg: Number(form.weightKg) || undefined,
      duration: form.duration,
      mental_status: form.mentalStatus,
      appetite: form.appetite,
      excretion: form.excretion,
      vomiting: form.vomiting,
      medical_history: form.medicalHistory,
    })
  } catch (e) {
    statusMsg.value = `预问诊失败：${e.message}`
  }
}

async function saveCase() {
  saving.value = true
  statusMsg.value = ''
  try {
    const owner = await createOwner({ name: form.ownerName, phone: form.phone })
    session.ownerId = owner.id
    const pet = await createPet({
      owner_id: owner.id,
      name: form.petName,
      species: form.species,
      breed: form.breed,
      age: form.age,
      gender: form.gender,
      weight_kg: Number(form.weightKg) || undefined,
    })
    session.petId = pet.id
    session.petName = form.petName

    if (!triageResult.value) await runTriage()
    await createConsultation({
      pet_id: pet.id,
      main_symptom: form.symptom,
      duration: form.duration,
      mental_status: form.mentalStatus,
      appetite: form.appetite,
      excretion: form.excretion,
      vomiting: form.vomiting,
      medical_history: form.medicalHistory,
      risk_level: triageResult.value?.risk_level,
      summary: triageResult.value?.summary,
      suggestion: triageResult.value?.suggestion,
      source: triageResult.value?.source,
    })
    statusMsg.value = '建档成功'
    await loadMyPets()
  } catch (e) {
    statusMsg.value = `保存失败：${e.message}`
  } finally {
    saving.value = false
  }
}

async function loadMyPets() {
  try {
    myPets.value = await getPets()
  } catch {}
}

async function viewHistory(pet) {
  selectedPet.value = pet
  try {
    petHistory.value = await getConsultations({ pet_id: pet.id })
  } catch {
    petHistory.value = []
  }
}

onMounted(loadMyPets)
</script>

<template>
  <div class="profile-view">
    <div class="panel">
      <h2>建档表单</h2>
      <p v-if="statusMsg" class="status-msg">{{ statusMsg }}</p>
      <el-form label-width="100px" label-position="left">
        <el-row :gutter="16">
          <el-col :span="12"><el-form-item label="主人姓名"><el-input v-model="form.ownerName" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="手机号"><el-input v-model="form.phone" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="宠物名称"><el-input v-model="form.petName" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="种类"><el-input v-model="form.species" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="品种"><el-input v-model="form.breed" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="年龄"><el-input v-model="form.age" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="性别"><el-input v-model="form.gender" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="体重(kg)"><el-input v-model="form.weightKg" type="number" /></el-form-item></el-col>
        </el-row>
        <el-form-item label="症状描述">
          <el-input v-model="form.symptom" type="textarea" rows="3" />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :span="12"><el-form-item label="持续时间"><el-input v-model="form.duration" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="精神状态"><el-input v-model="form.mentalStatus" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="食欲情况"><el-input v-model="form.appetite" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="排便情况"><el-input v-model="form.excretion" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="呕吐情况"><el-input v-model="form.vomiting" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="既往病史"><el-input v-model="form.medicalHistory" /></el-form-item></el-col>
        </el-row>
        <el-form-item>
          <el-button type="primary" @click="runTriage">预问诊</el-button>
          <el-button type="success" :loading="saving" @click="saveCase">建档入库</el-button>
        </el-form-item>
      </el-form>

      <div v-if="triageResult" class="triage-result">
        <h3>预问诊结果</h3>
        <dl>
          <dt>风险等级</dt><dd><RiskBadge :level="triageResult.risk_level" /></dd>
          <dt>摘要</dt><dd><ul><li v-for="l in summaryLines(triageResult.summary)" :key="l">{{ l }}</li></ul></dd>
          <dt>建议</dt><dd>{{ triageResult.suggestion }}</dd>
          <dt>安全提示</dt><dd>{{ triageResult.safety_notice }}</dd>
        </dl>
      </div>
    </div>

    <div class="panel">
      <h2>我的宠物</h2>
      <el-table :data="myPets" empty-text="暂无宠物档案">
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

    <div v-if="selectedPet" class="panel">
      <h2>{{ selectedPet.name }} — 历史问诊</h2>
      <el-table :data="petHistory" empty-text="暂无问诊记录">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="main_symptom" label="主诉" />
        <el-table-column prop="risk_level" label="风险" width="80">
          <template #default="{ row }"><RiskBadge :level="row.risk_level" /></template>
        </el-table-column>
        <el-table-column prop="created_at" label="时间" width="160">
          <template #default="{ row }">{{ new Date(row.created_at).toLocaleString() }}</template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<style scoped>
.profile-view {
  display: flex;
  flex-direction: column;
  gap: 16px;
  max-width: 1100px;
  margin: 0 auto;
  width: 100%;
}
.panel {
  background: #fff;
  border: 1px solid #d9e2ec;
  border-radius: 8px;
  box-shadow: 0 8px 24px rgb(31 41 51 / 6%);
  padding: 18px;
}
.panel h2 {
  margin: 0 0 16px;
  font-size: 18px;
}
.status-msg {
  background: #e8f3f5;
  border: 1px solid #c5dce1;
  border-radius: 6px;
  color: #134e5c;
  padding: 8px 12px;
  margin-bottom: 12px;
}
.triage-result {
  margin-top: 16px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 14px;
}
.triage-result h3 { margin: 0 0 12px; font-size: 15px; }
.triage-result dl { display: grid; grid-template-columns: 80px 1fr; gap: 8px; margin: 0; }
.triage-result dt { color: #52606d; font-size: 13px; }
.triage-result dd { margin: 0; }
.triage-result ul { margin: 0; padding-left: 18px; }
</style>