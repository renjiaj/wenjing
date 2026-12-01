<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import type { UploadFile } from 'element-plus'

import { getSubmission, uploadSubmission } from '@/api/submissions'
import { useAssignmentStore } from '@/stores/assignment'

const router = useRouter()
const assignmentStore = useAssignmentStore()

const selectedId = ref('')
const file = ref<File | null>(null)
const fileChars = ref(0)
const pasteText = ref('')
const submitting = ref(false)
const polling = ref(false)
const currentSubmissionId = ref('')

const ALLOWED = ['.txt', '.md', '.docx']

function countCjk(text: string): number {
  return (text.match(/[\u4e00-\u9fff]/g) || []).length
}

const pasteChars = computed(() => countCjk(pasteText.value))
const totalChars = computed(() => fileChars.value + pasteChars.value)
const pasteRatio = computed(() => {
  const total = totalChars.value
  return total ? Math.round((pasteChars.value / total) * 100) : 0
})

function onFileChange(uploadFile: UploadFile): void {
  const raw = uploadFile.raw
  if (!raw) return
  const lower = raw.name.toLowerCase()
  if (!ALLOWED.some((ext) => lower.endsWith(ext))) {
    ElMessage.error('仅支持 .txt / .md / .docx 文件')
    file.value = null
    return
  }
  if (raw.size > 10 * 1024 * 1024) {
    ElMessage.error('文件超过 10MB 上限')
    file.value = null
    return
  }
  file.value = raw
  if (lower.endsWith('.txt') || lower.endsWith('.md')) {
    const reader = new FileReader()
    reader.onload = () => {
      fileChars.value = countCjk(String(reader.result || ''))
    }
    reader.readAsText(raw, 'utf-8')
  } else {
    fileChars.value = 0
  }
}

async function pollDetection(id: string): Promise<void> {
  polling.value = true
  try {
    for (let i = 0; i < 30; i += 1) {
      const resp = await getSubmission(id)
      const status = resp.data.submission.status
      if (resp.data.detection && status !== 'SUBMITTED') {
        router.push(`/student/result/${id}`)
        return
      }
      await new Promise((resolve) => setTimeout(resolve, 2000))
    }
    ElMessage.info('检测耗时较长，可稍后在结果页查看')
    router.push(`/student/result/${id}`)
  } finally {
    polling.value = false
  }
}

async function submit(): Promise<void> {
  if (!selectedId.value) {
    ElMessage.warning('请选择作业')
    return
  }
  if (!file.value) {
    ElMessage.warning('请先选择文件')
    return
  }
  submitting.value = true
  try {
    const resp = await uploadSubmission(selectedId.value, file.value)
    currentSubmissionId.value = resp.data.submission.id
    ElMessage.success('提交成功，正在检测（每 2 秒刷新，最多 60 秒）')
    await pollDetection(resp.data.submission.id)
  } finally {
    submitting.value = false
  }
}

onMounted(() => {
  assignmentStore.load()
})
</script>

<template>
  <div>
    <el-alert
      type="info"
      :closable="false"
      show-icon
      title="分数为参考分，非事实认定；请配合过程留痕与教师复核。"
      class="mb"
    />

    <el-card shadow="never" class="mb">
      <template #header>选择作业</template>
      <el-select v-model="selectedId" placeholder="请选择作业" style="width: 100%; max-width: 420px">
        <el-option
          v-for="item in assignmentStore.items"
          :key="item.id"
          :label="item.title"
          :value="item.id"
        />
      </el-select>
    </el-card>

    <div class="grid">
      <el-card shadow="never">
        <template #header>上传正文（拖拽，≤10MB）</template>
        <el-upload
          drag
          :auto-upload="false"
          :limit="1"
          :on-change="onFileChange"
          :on-remove="() => { file = null; fileChars = 0 }"
        >
          <el-icon class="upload-icon">↑</el-icon>
          <div class="el-upload__text">将文件拖到此处，或点击选择</div>
          <template #tip>
            <div class="el-upload__tip">支持 .txt / .md / .docx，单文件不超过 10MB</div>
          </template>
        </el-upload>
        <p class="muted">实时字数（中文）：{{ fileChars }}（docx 由后端统计）</p>
      </el-card>

      <el-card shadow="never">
        <template #header>过程留痕（可选）</template>
        <p class="muted">粘贴的内容仅用于统计“粘贴占比”聚合值，不单独检测。</p>
        <el-input
          v-model="pasteText"
          type="textarea"
          :rows="6"
          placeholder="可粘贴部分内容用于估算粘贴占比"
        />
        <p class="muted">
          粘贴占比：{{ pasteRatio }}%（聚合值，仅供参考）
        </p>
      </el-card>
    </div>

    <div class="submit-bar">
      <el-button
        type="primary"
        size="large"
        :loading="submitting || polling"
        @click="submit"
      >
        {{ polling ? '检测中…' : '提交并检测' }}
      </el-button>
      <span class="muted">总字数（中文，估算）：{{ totalChars }}</span>
    </div>

    <el-card v-if="currentSubmissionId" shadow="never" class="mt">
      <template #header>过程留痕入口</template>
      <p class="muted">当前提交：{{ currentSubmissionId }}</p>
      <div class="entry-buttons">
        <el-button @click="router.push(`/student/process/${currentSubmissionId}`)">迭代稿</el-button>
        <el-button @click="router.push(`/student/process/${currentSubmissionId}`)">AI 使用日志</el-button>
        <el-button @click="router.push(`/student/process/${currentSubmissionId}`)">反思说明</el-button>
        <el-button @click="router.push(`/student/process/${currentSubmissionId}`)">讨论笔记</el-button>
      </div>
    </el-card>
  </div>
</template>

<style scoped>
.mb {
  margin-bottom: 16px;
}

.mt {
  margin-top: 16px;
}

.grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.upload-icon {
  font-size: 28px;
  color: #94a3b8;
}

.muted {
  color: #94a3b8;
  font-size: 13px;
}

.submit-bar {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-top: 16px;
  flex-wrap: wrap;
}

.entry-buttons {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

@media (max-width: 900px) {
  .grid {
    grid-template-columns: 1fr;
  }
}
</style>