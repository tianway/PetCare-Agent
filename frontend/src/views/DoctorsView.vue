<script setup>
import { ref, onMounted } from 'vue'
import { getDoctors } from '../api/doctors'

const doctors = ref([])
const loading = ref(false)

onMounted(async () => {
  loading.value = true
  try { doctors.value = await getDoctors() }
  catch {}
  finally { loading.value = false }
})
</script>

<template>
  <div class="doctors-view">
    <div class="panel">
      <h2>医生团队</h2>
      <el-table v-loading="loading" :data="doctors" empty-text="暂无医生数据">
        <el-table-column prop="name" label="姓名" width="100" />
        <el-table-column prop="title" label="职称" width="120" />
        <el-table-column prop="specialty" label="擅长" />
        <el-table-column prop="years_of_experience" label="从业年限" width="100">
          <template #default="{ row }">{{ row.years_of_experience ? `${row.years_of_experience} 年` : '-' }}</template>
        </el-table-column>
        <el-table-column prop="phone" label="电话" width="130" />
        <el-table-column prop="bio" label="简介" />
      </el-table>
    </div>
  </div>
</template>

<style scoped>
.doctors-view { max-width: 1100px; margin: 0 auto; }
.panel {
  background: #fff;
  border: 1px solid #d9e2ec;
  border-radius: 8px;
  box-shadow: 0 8px 24px rgb(31 41 51 / 6%);
  padding: 18px;
}
.panel h2 { margin: 0 0 16px; font-size: 18px; }
</style>