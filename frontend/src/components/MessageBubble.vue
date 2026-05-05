<script setup>
import SourceBadge from './SourceBadge.vue'

const props = defineProps({
  role: { type: String, required: true },
  content: { type: String, default: '' },
  source: { type: String, default: null },
  citations: { type: Array, default: () => [] },
  safetyNotice: { type: String, default: '' },
})

function sourceLabel(source) {
  if (!source) return { text: '未知', type: 'info' }
  if (source === 'dify_chat') return { text: 'Dify 对话', type: 'success' }
  if (source.includes('rag_only')) return { text: 'RagFlow 检索', type: 'warning' }
  if (source.includes('fallback')) return { text: '本地兜底', type: 'info' }
  return { text: source, type: 'info' }
}
</script>

<template>
  <div class="bubble" :class="role">
    <div class="content">{{ content }}</div>
    <div v-if="role === 'assistant'" class="meta">
      <SourceBadge v-if="source" :label="sourceLabel(source).text" :type="sourceLabel(source).type" />
      <div v-if="citations && citations.length" class="citations">
        <p class="cite-label">引用：</p>
        <el-collapse>
          <el-collapse-item
            v-for="(c, i) in citations"
            :key="i"
            :title="c.document_name || `来源 ${i + 1}`"
          >
            <p class="cite-text">{{ c.chunk_text }}</p>
            <p v-if="c.score" class="cite-score">相似度: {{ (c.score * 100).toFixed(1) }}%</p>
          </el-collapse-item>
        </el-collapse>
      </div>
      <p v-if="safetyNotice" class="safety">{{ safetyNotice }}</p>
    </div>
  </div>
</template>

<style scoped>
.bubble {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-width: 75%;
}
.user { align-self: flex-end; }
.assistant { align-self: flex-start; }
.content {
  border-radius: 12px;
  line-height: 1.6;
  padding: 12px 16px;
  white-space: pre-wrap;
  word-break: break-word;
}
.user .content {
  background: #16677a;
  color: #fff;
}
.assistant .content {
  background: #f1f5f9;
  color: #1f2933;
}
.meta {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-left: 4px;
}
.citations {
  font-size: 13px;
}
.cite-label {
  color: #52606d;
  margin: 0 0 4px;
  font-size: 12px;
}
.cite-text {
  color: #334e68;
  margin: 0;
  line-height: 1.5;
}
.cite-score {
  color: #94a3b8;
  font-size: 11px;
  margin: 4px 0 0;
}
.safety {
  color: #64748b;
  font-size: 12px;
  margin: 4px 0 0;
}
</style>