<script setup>
import { ref, reactive, onMounted, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getSalePets } from '../../api/salePets'
import { createSalePet, updateSalePet } from '../../api/admin'
import { salePetStatusLabel } from '../../utils/labels'

const SPECIES_OPTIONS = ['犬', '猫', '兔', '其他']
const STATUS_OPTIONS = [
  { label: '在售', value: 'available' },
  { label: '已预订', value: 'reserved' },
  { label: '已售', value: 'sold' },
  { label: '已下架', value: 'withdrawn' },
]

const pets = ref([])
const loading = ref(false)
const filterSpecies = ref('')
const showAll = ref(false)
const dialogVisible = ref(false)
const dialogMode = ref('create')
const editingId = ref(null)
const saving = ref(false)

const blankForm = () => ({
  name: '',
  species: '',
  breed: '',
  age: '',
  gender: '',
  color: '',
  price: 0,
  description: '',
  photo_url: '',
  status: 'available',
})
const form = reactive(blankForm())

async function load() {
  loading.value = true
  try {
    const params = {}
    if (filterSpecies.value) params.species = filterSpecies.value
    if (showAll.value) params.available_only = false
    pets.value = await getSalePets(params)
  } catch (e) {
    ElMessage.error(`加载失败：${e.message}`)
  } finally {
    loading.value = false
  }
}

function openCreate() {
  dialogMode.value = 'create'
  editingId.value = null
  Object.assign(form, blankForm())
  dialogVisible.value = true
}

function openEdit(row) {
  dialogMode.value = 'edit'
  editingId.value = row.id
  Object.assign(form, blankForm(), {
    name: row.name,
    species: row.species,
    breed: row.breed || '',
    age: row.age || '',
    gender: row.gender || '',
    color: row.color || '',
    price: row.price,
    description: row.description || '',
    photo_url: row.photo_url || '',
    status: row.status || 'available',
  })
  dialogVisible.value = true
}

function buildPayload() {
  return {
    name: form.name.trim(),
    species: form.species.trim(),
    breed: form.breed?.trim() || null,
    age: form.age?.trim() || null,
    gender: form.gender?.trim() || null,
    color: form.color?.trim() || null,
    price: Number(form.price) || 0,
    description: form.description?.trim() || null,
    photo_url: form.photo_url?.trim() || null,
    status: form.status,
  }
}

async function submit() {
  if (!form.name.trim() || !form.species.trim()) {
    ElMessage.warning('请填写名称和种类')
    return
  }
  if (Number(form.price) < 0) {
    ElMessage.warning('价格不能为负')
    return
  }
  saving.value = true
  try {
    if (dialogMode.value === 'create') {
      await createSalePet(buildPayload())
      ElMessage.success('创建成功')
    } else {
      await updateSalePet(editingId.value, buildPayload())
      ElMessage.success('更新成功')
    }
    dialogVisible.value = false
    await load()
  } catch (e) {
    ElMessage.error(`保存失败：${e.message}`)
  } finally {
    saving.value = false
  }
}

async function changeStatus(row, nextStatus) {
  const label = salePetStatusLabel(nextStatus)
  try {
    await ElMessageBox.confirm(`将【${row.name}】状态改为「${label}」？`, '确认操作', { type: 'info' })
    await updateSalePet(row.id, { status: nextStatus })
    ElMessage.success('已更新')
    await load()
  } catch (e) {
    if (e === 'cancel') return
    ElMessage.error(`操作失败：${e.message || e}`)
  }
}

function statusTagType(s) {
  return s === 'available' ? 'success' : s === 'reserved' ? 'warning' : s === 'sold' ? 'primary' : 'info'
}

watch([filterSpecies, showAll], load)
onMounted(load)
</script>

<template>
  <div class="admin-sale-pets-view">
    <div class="page-header">
      <h2>在售宠物管理</h2>
      <el-button type="primary" @click="openCreate">新增宠物</el-button>
    </div>

    <div class="filter-row">
      <el-select v-model="filterSpecies" placeholder="全部种类" clearable style="width: 160px">
        <el-option v-for="s in SPECIES_OPTIONS" :key="s" :label="s" :value="s" />
      </el-select>
      <el-checkbox v-model="showAll">显示已售/下架</el-checkbox>
    </div>

    <el-table v-loading="loading" :data="pets" empty-text="暂无在售宠物" stripe>
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="name" label="名称" width="100" />
      <el-table-column prop="species" label="种类" width="80" />
      <el-table-column prop="breed" label="品种" width="120" />
      <el-table-column prop="age" label="年龄" width="80" />
      <el-table-column prop="gender" label="性别" width="60" />
      <el-table-column prop="color" label="毛色" width="80" />
      <el-table-column label="价格" width="120">
        <template #default="{ row }">¥{{ Number(row.price).toFixed(2) }}</template>
      </el-table-column>
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="statusTagType(row.status)" size="small">{{ salePetStatusLabel(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="240" fixed="right">
        <template #default="{ row }">
          <el-button size="small" @click="openEdit(row)">编辑</el-button>
          <el-dropdown trigger="click" @command="(c) => changeStatus(row, c)">
            <el-button size="small">改状态</el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item v-for="s in STATUS_OPTIONS" :key="s.value" :command="s.value" :disabled="s.value === row.status">{{ s.label }}</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogVisible" :title="dialogMode === 'create' ? '新增在售宠物' : '编辑在售宠物'" width="600px">
      <el-form label-width="100px" label-position="left">
        <el-row :gutter="16">
          <el-col :span="12"><el-form-item label="名称" required><el-input v-model="form.name" maxlength="80" /></el-form-item></el-col>
          <el-col :span="12">
            <el-form-item label="种类" required>
              <el-select v-model="form.species" filterable allow-create style="width: 100%">
                <el-option v-for="s in SPECIES_OPTIONS" :key="s" :label="s" :value="s" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12"><el-form-item label="品种"><el-input v-model="form.breed" maxlength="80" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="年龄"><el-input v-model="form.age" maxlength="40" /></el-form-item></el-col>
          <el-col :span="12">
            <el-form-item label="性别">
              <el-select v-model="form.gender" clearable style="width: 100%">
                <el-option label="雄性" value="雄性" />
                <el-option label="雌性" value="雌性" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12"><el-form-item label="毛色"><el-input v-model="form.color" maxlength="40" /></el-form-item></el-col>
          <el-col :span="12">
            <el-form-item label="价格" required>
              <el-input-number v-model="form.price" :min="0" :precision="2" :step="100" controls-position="right" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="状态">
              <el-select v-model="form.status" style="width: 100%">
                <el-option v-for="s in STATUS_OPTIONS" :key="s.value" :label="s.label" :value="s.value" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="照片 URL"><el-input v-model="form.photo_url" placeholder="https://..." maxlength="255" /></el-form-item>
        <el-form-item label="描述"><el-input v-model="form.description" type="textarea" rows="3" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.admin-sale-pets-view { display: flex; flex-direction: column; gap: 16px; }
.page-header { display: flex; align-items: center; justify-content: space-between; }
.page-header h2 { margin: 0; font-size: 20px; color: #1f3a47; }
.filter-row { display: flex; gap: 16px; align-items: center; }
</style>
