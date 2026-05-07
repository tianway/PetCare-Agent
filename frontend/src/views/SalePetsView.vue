<script setup>
import { ref, onMounted, watch } from 'vue'
import { getSalePets } from '../api/salePets'

const SPECIES_OPTIONS = ['', '猫', '犬']
const selectedSpecies = ref('')
const pets = ref([])
const loading = ref(false)

async function load() {
  loading.value = true
  try {
    pets.value = await getSalePets(selectedSpecies.value ? { species: selectedSpecies.value } : {})
  } catch {}
  finally { loading.value = false }
}

onMounted(load)
watch(selectedSpecies, load)
</script>

<template>
  <div class="sale-pets-view">
    <div class="panel">
      <h2>在售宠物</h2>
      <div class="filter-row">
        <el-select v-model="selectedSpecies" placeholder="全部种类" clearable style="width: 160px">
          <el-option v-for="s in SPECIES_OPTIONS" :key="s" :label="s || '全部'" :value="s" />
        </el-select>
      </div>
      <el-table v-loading="loading" :data="pets" empty-text="暂无在售宠物">
        <el-table-column prop="name" label="名称" width="100" />
        <el-table-column prop="species" label="种类" width="80" />
        <el-table-column prop="breed" label="品种" width="120" />
        <el-table-column prop="age" label="年龄" width="80" />
        <el-table-column prop="gender" label="性别" width="60" />
        <el-table-column prop="price" label="价格" width="100">
          <template #default="{ row }">¥{{ row.price.toFixed(2) }}</template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag v-if="row.status === 'available'" type="success" size="small">在售</el-tag>
            <el-tag v-else size="small">{{ row.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="description" label="描述" />
      </el-table>
    </div>
  </div>
</template>

<style scoped>
.sale-pets-view { max-width: 1100px; margin: 0 auto; }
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