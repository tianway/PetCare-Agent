<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getDoctors } from '../../api/doctors'
import { createDoctor, updateDoctor } from '../../api/admin'

const doctors = ref([])
const loading = ref(false)
const dialogVisible = ref(false)
const dialogMode = ref('create') // create | edit
const saving = ref(false)
const editingId = ref(null)

const blankForm = () => ({
  name: '',
  title: '',
  specialty: '',
  years_of_experience: null,
  bio: '',
  phone: '',
  avatar_url: '',
  is_active: true,
})
const form = reactive(blankForm())

async function load() {
  loading.value = true
  try {
    doctors.value = await getDoctors()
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
    title: row.title || '',
    specialty: row.specialty || '',
    years_of_experience: row.years_of_experience,
    bio: row.bio || '',
    phone: row.phone || '',
    avatar_url: row.avatar_url || '',
    is_active: row.is_active,
  })
  dialogVisible.value = true
}

function buildPayload() {
  return {
    name: form.name.trim(),
    title: form.title?.trim() || null,
    specialty: form.specialty?.trim() || null,
    years_of_experience: form.years_of_experience === '' || form.years_of_experience == null ? null : Number(form.years_of_experience),
    bio: form.bio?.trim() || null,
    phone: form.phone?.trim() || null,
    avatar_url: form.avatar_url?.trim() || null,
    is_active: form.is_active,
  }
}

async function submit() {
  if (!form.name.trim()) {
    ElMessage.warning('请填写姓名')
    return
  }
  saving.value = true
  try {
    if (dialogMode.value === 'create') {
      await createDoctor(buildPayload())
      ElMessage.success('创建成功')
    } else {
      await updateDoctor(editingId.value, buildPayload())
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

async function toggleActive(row) {
  const next = !row.is_active
  try {
    await ElMessageBox.confirm(
      next ? `启用医生【${row.name}】？` : `停用医生【${row.name}】？停用后不在用户端展示。`,
      '确认操作',
      { type: next ? 'info' : 'warning' }
    )
    await updateDoctor(row.id, { is_active: next })
    ElMessage.success(next ? '已启用' : '已停用')
    await load()
  } catch (e) {
    if (e === 'cancel') return
    ElMessage.error(`操作失败：${e.message || e}`)
  }
}

onMounted(load)
</script>

<template>
  <div class="admin-doctors-view">
    <div class="page-header">
      <h2>医生管理</h2>
      <el-button type="primary" @click="openCreate">新增医生</el-button>
    </div>

    <el-table v-loading="loading" :data="doctors" empty-text="暂无医生" stripe>
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="name" label="姓名" width="100" />
      <el-table-column prop="title" label="职称" width="120" />
      <el-table-column prop="specialty" label="擅长" />
      <el-table-column prop="years_of_experience" label="年限" width="80">
        <template #default="{ row }">{{ row.years_of_experience != null ? `${row.years_of_experience} 年` : '-' }}</template>
      </el-table-column>
      <el-table-column prop="phone" label="电话" width="130" />
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'info'" size="small">
            {{ row.is_active ? '在职' : '停用' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="180" fixed="right">
        <template #default="{ row }">
          <el-button size="small" @click="openEdit(row)">编辑</el-button>
          <el-button size="small" :type="row.is_active ? 'warning' : 'success'" @click="toggleActive(row)">
            {{ row.is_active ? '停用' : '启用' }}
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogVisible" :title="dialogMode === 'create' ? '新增医生' : '编辑医生'" width="560px">
      <el-form label-width="100px" label-position="left">
        <el-form-item label="姓名" required>
          <el-input v-model="form.name" maxlength="80" />
        </el-form-item>
        <el-form-item label="职称">
          <el-input v-model="form.title" placeholder="主治医师 / 副主任医师 …" maxlength="80" />
        </el-form-item>
        <el-form-item label="擅长">
          <el-input v-model="form.specialty" placeholder="猫科内科 / 犬科外科 …" maxlength="120" />
        </el-form-item>
        <el-form-item label="从业年限">
          <el-input-number v-model="form.years_of_experience" :min="0" :max="80" controls-position="right" style="width: 140px" />
        </el-form-item>
        <el-form-item label="电话">
          <el-input v-model="form.phone" maxlength="30" />
        </el-form-item>
        <el-form-item label="头像 URL">
          <el-input v-model="form.avatar_url" placeholder="https://..." maxlength="255" />
        </el-form-item>
        <el-form-item label="个人简介">
          <el-input v-model="form.bio" type="textarea" rows="3" />
        </el-form-item>
        <el-form-item label="是否在职">
          <el-switch v-model="form.is_active" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.admin-doctors-view { display: flex; flex-direction: column; gap: 16px; }
.page-header { display: flex; align-items: center; justify-content: space-between; }
.page-header h2 { margin: 0; font-size: 20px; color: #1f3a47; }
</style>
