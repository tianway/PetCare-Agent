<script setup>
import { ref, reactive, computed, onMounted, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getServicePrices } from '../../api/services'
import { createServicePrice, updateServicePrice } from '../../api/admin'

const CATEGORIES = ['疫苗', '驱虫', '美容', '绝育', '检查', '治疗']

const services = ref([])
const loading = ref(false)
const filterCategory = ref('')
const showInactive = ref(false)
const dialogVisible = ref(false)
const dialogMode = ref('create')
const editingId = ref(null)
const saving = ref(false)

const blankForm = () => ({
  category: '',
  name: '',
  description: '',
  price: 0,
  unit: '',
  is_active: true,
})
const form = reactive(blankForm())

async function load() {
  loading.value = true
  try {
    const params = {}
    if (filterCategory.value) params.category = filterCategory.value
    if (showInactive.value) params.active_only = false
    services.value = await getServicePrices(params)
  } catch (e) {
    ElMessage.error(`加载失败：${e.message}`)
  } finally {
    loading.value = false
  }
}

const groupedByCategory = computed(() => {
  const groups = {}
  for (const s of services.value) {
    if (!groups[s.category]) groups[s.category] = []
    groups[s.category].push(s)
  }
  return groups
})

function openCreate() {
  dialogMode.value = 'create'
  editingId.value = null
  Object.assign(form, blankForm())
  if (filterCategory.value) form.category = filterCategory.value
  dialogVisible.value = true
}

function openEdit(row) {
  dialogMode.value = 'edit'
  editingId.value = row.id
  Object.assign(form, blankForm(), {
    category: row.category,
    name: row.name,
    description: row.description || '',
    price: row.price,
    unit: row.unit || '',
    is_active: row.is_active,
  })
  dialogVisible.value = true
}

function buildPayload() {
  return {
    category: form.category.trim(),
    name: form.name.trim(),
    description: form.description?.trim() || null,
    price: Number(form.price) || 0,
    unit: form.unit?.trim() || null,
    is_active: form.is_active,
  }
}

async function submit() {
  if (!form.category.trim() || !form.name.trim()) {
    ElMessage.warning('请填写类别和名称')
    return
  }
  if (Number(form.price) < 0) {
    ElMessage.warning('价格不能为负')
    return
  }
  saving.value = true
  try {
    if (dialogMode.value === 'create') {
      await createServicePrice(buildPayload())
      ElMessage.success('创建成功')
    } else {
      await updateServicePrice(editingId.value, buildPayload())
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
      next ? `上架【${row.name}】？` : `下架【${row.name}】？下架后用户端不展示。`,
      '确认操作',
      { type: next ? 'info' : 'warning' }
    )
    await updateServicePrice(row.id, { is_active: next })
    ElMessage.success(next ? '已上架' : '已下架')
    await load()
  } catch (e) {
    if (e === 'cancel') return
    ElMessage.error(`操作失败：${e.message || e}`)
  }
}

watch([filterCategory, showInactive], load)
onMounted(load)
</script>

<template>
  <div class="admin-services-view">
    <div class="page-header">
      <h2>服务价格管理</h2>
      <el-button type="primary" @click="openCreate">新增服务</el-button>
    </div>

    <div class="filter-row">
      <el-select v-model="filterCategory" placeholder="全部分类" clearable style="width: 180px">
        <el-option v-for="c in CATEGORIES" :key="c" :label="c" :value="c" />
      </el-select>
      <el-checkbox v-model="showInactive">显示已下架</el-checkbox>
    </div>

    <el-table v-loading="loading" :data="services" empty-text="暂无服务项目" stripe>
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column prop="category" label="类别" width="100" />
      <el-table-column prop="name" label="服务名称" />
      <el-table-column prop="description" label="说明" />
      <el-table-column label="价格" width="120">
        <template #default="{ row }">¥{{ Number(row.price).toFixed(2) }}<span v-if="row.unit"> / {{ row.unit }}</span></template>
      </el-table-column>
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'info'" size="small">
            {{ row.is_active ? '在售' : '已下架' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="180" fixed="right">
        <template #default="{ row }">
          <el-button size="small" @click="openEdit(row)">编辑</el-button>
          <el-button size="small" :type="row.is_active ? 'warning' : 'success'" @click="toggleActive(row)">
            {{ row.is_active ? '下架' : '上架' }}
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogVisible" :title="dialogMode === 'create' ? '新增服务' : '编辑服务'" width="520px">
      <el-form label-width="100px" label-position="left">
        <el-form-item label="类别" required>
          <el-select v-model="form.category" placeholder="选择或输入类别" filterable allow-create style="width: 100%">
            <el-option v-for="c in CATEGORIES" :key="c" :label="c" :value="c" />
          </el-select>
        </el-form-item>
        <el-form-item label="服务名称" required>
          <el-input v-model="form.name" maxlength="120" />
        </el-form-item>
        <el-form-item label="说明">
          <el-input v-model="form.description" type="textarea" rows="2" />
        </el-form-item>
        <el-form-item label="价格" required>
          <el-input-number v-model="form.price" :min="0" :precision="2" :step="10" controls-position="right" style="width: 180px" />
          <span class="unit-suffix">元</span>
        </el-form-item>
        <el-form-item label="单位">
          <el-input v-model="form.unit" placeholder="次 / 针 / 月 …" maxlength="20" style="width: 180px" />
        </el-form-item>
        <el-form-item label="是否上架">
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
.admin-services-view { display: flex; flex-direction: column; gap: 16px; }
.page-header { display: flex; align-items: center; justify-content: space-between; }
.page-header h2 { margin: 0; font-size: 20px; color: #1f3a47; }
.filter-row { display: flex; gap: 16px; align-items: center; }
.unit-suffix { margin-left: 8px; color: #64748b; font-size: 13px; }
</style>
