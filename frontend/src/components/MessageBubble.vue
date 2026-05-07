<script setup>
import SourceBadge from './SourceBadge.vue'
import { sourceLabel, intentLabel, sourceBadgeType } from '../utils/labels'

const props = defineProps({
  role: { type: String, required: true },
  content: { type: String, default: '' },
  intent: { type: String, default: null },
  source: { type: String, default: null },
  citations: { type: Array, default: () => [] },
  safetyNotice: { type: String, default: '' },
})
</script>

<template>
  <div class="bubble" :class="role">
    <div class="content">{{ content }}</div>
    <div v-if="role === 'assistant'" class="meta">
      <div class="meta-badges">
        <span v-if="intent" class="intent-tag">{{ intentLabel(intent) }}</span>
        <SourceBadge v-if="source" :label="sourceLabel(source)" :type="sourceBadgeType(source)" />
      </div>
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
.meta-badges {
  display: flex;
  gap: 6px;
  align-items: center;
  flex-wrap: wrap;
}
.intent-tag {
  border-radius: 999px;
  display: inline-block;
  font-size: 12px;
  padding: 3px 10px;
  background: #e0f2fe;
  border: 1px solid #7dd3fc;
  color: #0369a1;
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