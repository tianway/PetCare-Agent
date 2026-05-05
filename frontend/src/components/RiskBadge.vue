<script setup>
import { computed } from 'vue'

const props = defineProps({
  level: { type: String, default: '' },
})

const RISK_COLOR = {
  '高风险': 'danger', '中风险': 'warning', '低风险': 'success',
  high: 'danger', medium: 'warning', low: 'success',
}

const LABEL = {
  '高风险': '高风险', '中风险': '中风险', '低风险': '低风险',
  high: '高风险', medium: '中风险', low: '低风险',
}

const type = computed(() => (props.level ? (RISK_COLOR[props.level] || 'info') : 'info'))
const text = computed(() => LABEL[props.level] || props.level || '-')
</script>

<template>
  <el-tag :type="type" effect="light" size="small">{{ text }}</el-tag>
</template>
