<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'

import StateBlock from '@/components/StateBlock.vue'
import { generateTemplates, getDesignSuggestions } from '@/api/assignments'
import { useAssignmentStore } from '@/stores/assignment'

const assignmentStore = useAssignmentStore()
const selectedId = ref('')
const loadingTips = ref(false)
const loadingTemplate = ref(false)
const error = ref('')
const tips = ref<string[]>([])
const note = ref('')
const markdown = ref('')

async function loadAssignments(): Promise<void> {
  await assignmentStore.load()
  if (assignmentStore.items.length && !selectedId.value) {
    selectedId.value = assignmentStore.items[0].id
    await loadTips()
  }
}

async function loadTips(): Promise<void> {
  if (!selectedId.value) return
  loadingTips.value = true
  error.value = ''
  try {
    const resp = await getDesignSuggestions(selectedId.value)
    tips.value = resp.data.tips
    note.value = resp.data.note
  } catch (err) {
    error.value = (err as Error).message || '加载设计建议失败'
  } finally {
    loadingTips.value = false
  }
}

async function loadTemplate(): Promise<void> {
  if (!selectedId.value) return
  loadingTemplate.value = true
  try {
    const resp = await generateTemplates(selectedId.value)
    markdown.value = resp.data.markdown
    note.value = resp.data.note
    ElMessage.success('模板已生成（可编辑）')
  } finally {
    loadingTemplate.value = false
  }
}

onMounted(loadAssignments)
</script>

<template>
  <div>
    <div class="toolbar"><h2>作业设计助手</h2></div>
    <el-alert type="info" :closable="false" show-icon title="辅助建议，不自动改作业；最终由教师决定。" class="mb" />

    <el-select v-model="selectedId" placeholder="选择作业" style="width: 320px; margin-bottom: 16px" @change="loadTips">
      <el-option v-for="a in assignmentStore.items" :key="a.id" :label="a.title" :value="a.id" />
    </el-select>

    <StateBlock :loading="loadingTips" :error="error" :empty="tips.length === 0" empty-text="暂无设计建议">
      <el-card shadow="never" class="mb">
        <template #header>易被 AI 直接复现提示与改造建议</template>
        <ul class="tips">
          <li v-for="(tip, idx) in tips" :key="idx">{{ tip }}</li>
        </ul>
        <p class="muted">{{ note }}</p>
      </el-card>
    </StateBlock>

    <el-card shadow="never">
      <template #header>
        <div class="head">
          <span>提交要求模板（迭代稿 / AI 日志 / 反思说明 / 审辨任务）</span>
          <el-button :loading="loadingTemplate" @click="loadTemplate">生成模板</el-button>
        </div>
      </template>
      <pre v-if="markdown" class="markdown">{{ markdown }}</pre>
      <el-empty v-else description="点击“生成模板”获取可编辑 Markdown" />
      <p class="muted">{{ note }}</p>
    </el-card>
  </div>
</template>

<style scoped>
.toolbar {
  margin-bottom: 12px;
}

.mb {
  margin-bottom: 16px;
}

.head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.tips {
  margin: 0;
  padding-left: 18px;
  color: #475569;
  line-height: 1.9;
}

.muted {
  color: #94a3b8;
  font-size: 13px;
}

.markdown {
  background: #f8fafc;
  padding: 16px;
  border-radius: 6px;
  white-space: pre-wrap;
  color: #334155;
}
</style>