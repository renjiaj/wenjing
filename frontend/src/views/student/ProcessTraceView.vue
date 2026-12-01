<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

import ProcessTimeline from '@/components/ProcessTimeline.vue'
import StateBlock from '@/components/StateBlock.vue'
import { createAiUsageLog, createArtifact, createProcessEvent } from '@/api/process'
import { getProcess } from '@/api/submissions'
import type { ProcessTimelineItem } from '@/api/types'

const route = useRoute()
const router = useRouter()
const submissionId = computed(() => String(route.params.id || ''))

const loading = ref(false)
const error = ref('')
const timeline = ref<ProcessTimelineItem[]>([])
const summary = ref<Record<string, unknown>>({})

const eventForm = reactive({ event_type: 'NOTE', payload: '' })
const aiForm = reactive({ prompt: '', response: '', tool_name: '' })
const artifactForm = reactive({ artifact_type: 'REFLECTION', filename: '', content: '' })

const EVENT_TYPES = ['UPLOAD', 'EDIT', 'SUBMIT', 'AI_QUERY', 'AI_RESPONSE', 'REFLECTION', 'DISCUSSION', 'NOTE']
const ARTIFACT_TYPES = ['ITERATION', 'AI_LOG', 'REFLECTION', 'DISCUSSION', 'NOTE']

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const resp = await getProcess(submissionId.value)
    timeline.value = resp.data.timeline
    summary.value = resp.data.summary
  } catch (err) {
    error.value = (err as Error).message || '加载过程留痕失败'
  } finally {
    loading.value = false
  }
}

async function addEvent(): Promise<void> {
  if (!eventForm.payload.trim()) {
    ElMessage.warning('请填写事件内容')
    return
  }
  await createProcessEvent({
    submission_id: submissionId.value,
    event_type: eventForm.event_type,
    payload: eventForm.payload,
  })
  ElMessage.success('已记录过程事件')
  eventForm.payload = ''
  await load()
}

async function addAiLog(): Promise<void> {
  if (!aiForm.prompt.trim() || !aiForm.response.trim()) {
    ElMessage.warning('请填写提问与回复')
    return
  }
  await createAiUsageLog({
    submission_id: submissionId.value,
    prompt: aiForm.prompt,
    response: aiForm.response,
    tool_name: aiForm.tool_name || undefined,
  })
  ElMessage.success('已记录 AI 使用日志')
  aiForm.prompt = ''
  aiForm.response = ''
  await load()
}

async function addArtifact(): Promise<void> {
  if (!artifactForm.content.trim()) {
    ElMessage.warning('请填写工件内容')
    return
  }
  await createArtifact({
    submission_id: submissionId.value,
    artifact_type: artifactForm.artifact_type,
    filename: artifactForm.filename || undefined,
    content: artifactForm.content,
  })
  ElMessage.success('已上传过程工件')
  artifactForm.content = ''
  await load()
}

onMounted(load)
</script>

<template>
  <div>
    <div class="toolbar">
      <h2>过程留痕</h2>
      <el-button text @click="router.back()">返回</el-button>
    </div>
    <el-alert
      type="info"
      :closable="false"
      show-icon
      title="过程留痕仅作复核线索，不单独提高检测分；内容加密保存，展示为脱敏时间线。"
      class="mb"
    />

    <StateBlock :loading="loading" :error="error">
      <el-card shadow="never" class="mb">
        <template #header>脱敏时间线（共 {{ timeline.length }} 条）</template>
        <ProcessTimeline v-if="timeline.length" :items="timeline" />
        <el-empty v-else description="暂无过程事件" />
        <p class="muted">AI 使用摘要：{{ JSON.stringify(summary) }}</p>
      </el-card>

      <div class="grid">
        <el-card shadow="never">
          <template #header>新增过程事件</template>
          <el-select v-model="eventForm.event_type" style="width: 100%">
            <el-option v-for="t in EVENT_TYPES" :key="t" :label="t" :value="t" />
          </el-select>
          <el-input v-model="eventForm.payload" type="textarea" :rows="3" placeholder="事件内容（加密保存）" class="mt8" />
          <el-button type="primary" class="mt8" @click="addEvent">记录事件</el-button>
        </el-card>

        <el-card shadow="never">
          <template #header>AI 使用日志</template>
          <el-input v-model="aiForm.tool_name" placeholder="工具名称（可选）" />
          <el-input v-model="aiForm.prompt" type="textarea" :rows="2" placeholder="提问（加密保存）" class="mt8" />
          <el-input v-model="aiForm.response" type="textarea" :rows="2" placeholder="回复（加密保存）" class="mt8" />
          <el-button type="primary" class="mt8" @click="addAiLog">记录 AI 日志</el-button>
        </el-card>

        <el-card shadow="never">
          <template #header>过程工件</template>
          <el-select v-model="artifactForm.artifact_type" style="width: 100%">
            <el-option v-for="t in ARTIFACT_TYPES" :key="t" :label="t" :value="t" />
          </el-select>
          <el-input v-model="artifactForm.filename" placeholder="文件名（可选）" class="mt8" />
          <el-input v-model="artifactForm.content" type="textarea" :rows="3" placeholder="工件内容（加密保存）" class="mt8" />
          <el-button type="primary" class="mt8" @click="addArtifact">上传工件</el-button>
        </el-card>
      </div>
    </StateBlock>
  </div>
</template>

<style scoped>
.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.mb {
  margin-bottom: 16px;
}

.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 16px;
}

.mt8 {
  margin-top: 8px;
}

.muted {
  color: #94a3b8;
  font-size: 13px;
  word-break: break-all;
}
</style>