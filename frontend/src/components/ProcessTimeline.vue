<script setup lang="ts">
import type { ProcessTimelineItem } from '@/api/types'

defineProps<{ items: ProcessTimelineItem[] }>()

const labelMap: Record<string, string> = {
  UPLOAD: '上传',
  EDIT: '编辑',
  SUBMIT: '提交',
  AI_QUERY: 'AI 提问',
  AI_RESPONSE: 'AI 回复',
  REFLECTION: '反思',
  DISCUSSION: '讨论',
  NOTE: '笔记',
}
</script>

<template>
  <el-timeline>
    <el-timeline-item
      v-for="(item, idx) in items"
      :key="idx"
      :timestamp="item.occurred_at || ''"
      placement="top"
    >
      <div class="event-line">
        <el-tag size="small">{{ labelMap[item.event_type] || item.event_type }}</el-tag>
        <span class="hash">摘要：{{ item.payload_sha256.slice(0, 12) }}</span>
      </div>
    </el-timeline-item>
  </el-timeline>
</template>

<style scoped>
.event-line {
  display: flex;
  align-items: center;
  gap: 10px;
}

.hash {
  color: #94a3b8;
  font-size: 12px;
}
</style>