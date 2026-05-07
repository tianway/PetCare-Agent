<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { createOwner } from '../../api/owners'
import { createPet } from '../../api/pets'

const router = useRouter()
const saving = ref(false)
const statusMsg = ref('')

const form = reactive({
  ownerName: '',
  phone: '',
  petName: '',
  species: '',
  breed: '',
  age: '',
  gender: '',
  weightKg: null,
})

async function saveCase() {
  if (!form.ownerName || !form.phone || !form.petName || !form.species) {
    ElMessage.warning('请填写主人姓名、手机号、宠物名称、种类')
    return
  }
  saving.value = true
  statusMsg.value = ''
  try {
    const owner = await createOwner({ name: form.ownerName, phone: form.phone })
    await createPet({
      owner_id: owner.id,
      name: form.petName,
      species: form.species,
      breed: form.breed,
      age: form.age,
      gender: form.gender,
      weight_kg: Number(form.weightKg) || undefined,
    })
    ElMessage.success('建档成功')
    router.push('/admin/pets')
  } catch (e) {
    statusMsg.value = `保存失败：${e.message}`
    ElMessage.error(statusMsg.value)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="admin-pet-create-view">
    <div class="page-header">
      <h2>新增建档</h2>
      <el-button @click="router.push('/admin/pets')">返回列表</el-button>
    </div>

    <div class="panel">
      <p class="hint">前台到店时录入主人与宠物基本信息。问诊记录由医生在问诊环节单独补录，或通过用户端 AI 聊天自动落库。</p>
      <el-form label-width="100px" label-position="left">
        <el-divider content-position="left">主人信息</el-divider>
        <el-row :gutter="16">
          <el-col :span="12"><el-form-item label="主人姓名" required><el-input v-model="form.ownerName" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="手机号" required><el-input v-model="form.phone" /></el-form-item></el-col>
        </el-row>

        <el-divider content-position="left">宠物信息</el-divider>
        <el-row :gutter="16">
          <el-col :span="12"><el-form-item label="宠物名称" required><el-input v-model="form.petName" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="种类" required><el-input v-model="form.species" placeholder="如 犬 / 猫" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="品种"><el-input v-model="form.breed" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="年龄"><el-input v-model="form.age" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="性别"><el-input v-model="form.gender" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="体重(kg)"><el-input v-model="form.weightKg" type="number" /></el-form-item></el-col>
        </el-row>

        <el-form-item>
          <el-button type="success" :loading="saving" @click="saveCase">建档入库</el-button>
        </el-form-item>
      </el-form>
    </div>
  </div>
</template>

<style scoped>
.admin-pet-create-view { display: flex; flex-direction: column; gap: 16px; max-width: 900px; }
.page-header { display: flex; align-items: center; justify-content: space-between; }
.page-header h2 { margin: 0; font-size: 20px; color: #1f3a47; }
.panel { background: #fff; border: 1px solid #d9e2ec; border-radius: 8px; box-shadow: 0 8px 24px rgb(31 41 51 / 6%); padding: 18px; }
.hint { margin: 0 0 12px; color: #52606d; font-size: 13px; line-height: 1.6; }
</style>
