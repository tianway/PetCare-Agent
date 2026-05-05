<script setup>
const props = defineProps({
  label: { type: String, default: '未知' },
  type: { type: String, default: 'info' },
})
</script>

<template>
  <span class="source-badge" :class="`type-${type}`">{{ label }}</span>
</template>

<style scoped>
.source-badge {
  border-radius: 999px;
  display: inline-block;
  font-size: 12px;
  padding: 3px 10px;
}
.type-success { background: #eef2ff; border: 1px solid #c7d2fe; color: #3730a3; }
.type-warning { background: #fef3c7; border: 1px solid #fcd34d; color: #92400e; }
.type-info    { background: #f3f4f6; border: 1px solid #d1d5db; color: #374151; }
.type-danger  { background: #fee2e2; border: 1px solid #fca5a5; color: #991b1b; }
</style>