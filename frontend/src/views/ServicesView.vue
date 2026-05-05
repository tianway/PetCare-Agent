<script setup>
import { ref, onMounted, watch } from 'vue'
import { getServicePrices } from '../api/services'

const CATEGORIES = ['疫苗', '驱虫', '美容', '绝育', '检查', '治疗']
const selectedCate = ref('')
const services = ref([])
const loading = ref(false)

async function load() {
  loading.value = true
  try { services.value = await getServicePrices(selectedCate.value ? { category: selectedCate.value } : {}) }
  catch {}
  finally { loading.value = false }
}

onMounted(load)
watch(selectedCate, load)
</script>

<template>
  <div class="services-view">
    <div class="panel">
      <h2>服务价格</h2>
      <div class="filter-row">
        <el-select v-model="selectedCate" placeholder="全部分类" clearable style="width: 180px">
          <el-option v-for="c in CATEGORIES" :key="c" :label="c" :value="c" />
        </el-select>
      </div>
      <el-table v-loading="loading" :data="services" empty-text="暂无服务项目">
        <el-table-column prop="category" label="类别" width="100" />
        <el-table-column prop="name" label="服务名称" />
        <el-table-column prop="description" label="说明" />
        <el-table-column prop="price" label="价格" width="100">
          <template #default="{ row }">¥{{ row.price.toFixed(2) }}</template>
        </el-table-column>
        <el-table-column prop="unit" label="单位" width="80" />
      </el-table>
    </div>
  </div>
</template>

<style scoped>
.services-view { max-width: 1100px; margin: 0 auto; }
.panel {
  background: #fff;
  border: 1px solid #d9e2ec;
  border-radius: 8px;
  box-shadow: 0 8px 24px rgb(31 41 51 / 6%);
  padding: 18px;
}
.panel h2 { margin: 0 0 16px; font-size: 18px; }
.filter-row { margin-bottom: 12px; }
</style>