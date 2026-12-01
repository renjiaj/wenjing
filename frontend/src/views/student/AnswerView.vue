<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

import StateBlock from '@/components/StateBlock.vue'
import { generateQuestions } from '@/api/submissions'
import { getSubmission } from '@/api/submissions'
import { submitAnswer, type AnswerResult } from '@/api/questions'
import type { Question } from '@/api/types'

const route = useRoute()
const router = useRouter()
const submissionId = computed(() => String(route.params.id || ''))

const loading = ref(false)
const error = ref('')
const questions = ref<Question[]>([])
const answers = reactive<Record<string, string>>({})
const results = reactive<Record<string, AnswerResult>>({})
const submittingId = ref('')
const completed = ref(false)

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const detail = await getSubmission(submissionId.value)
    completed.value = detail.data.submission.status === 'COMPLETED'
    const resp = await generateQuestions(submissionId.value)
    questions.value = resp.data
  } catch (err) {
    error.value = (err as Error).message || '加载题目失败'
  } finally {
    loading.value = false
  }
}

function isPassed(questionId: string): boolean {
  return results[questionId]?.status === 'ANSWER_PASSED'
}

async function submit(question: Question): Promise<void> {
  const content = answers[question.id]
  if (!content || !content.trim()) {
    ElMessage.warning('请先作答')
    return
  }
  submittingId.value = question.id
  try {
    const resp = await submitAnswer(question.id, content)
    results[question.id] = resp.data
    if (resp.data.status === 'ANSWER_PASSED') {
      ElMessage.success('本题通过')
    } else {
      ElMessage.warning('本题未通过：' + resp.data.reasons.join('；'))
    }
    if (resp.data.submission_status === 'COMPLETED') {
      completed.value = true
    }
    if (resp.data.submission_status === 'MANUAL_REVIEW') {
      ElMessage.info('已转人工复核')
    }
  } finally {
    submittingId.value = ''
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="toolbar">
      <h2>理解题作答</h2>
      <el-button text @click="router.back()">返回</el-button>
    </div>

    <el-result
      v-if="completed"
      icon="success"
      title="全部通过，作业已完成"
      sub-title="完成页：你的作答与检测结果已记录，可随时返回工作台查看。"
    >
      <template #extra>
        <el-button type="primary" @click="router.push('/student/dashboard')">返回工作台</el-button>
      </template>
    </el-result>

    <StateBlock
      v-else
      :loading="loading"
      :error="error"
      :empty="questions.length === 0"
      empty-text="暂无题目（需文章通过后生成）"
    >
      <el-card v-for="question in questions" :key="question.id" shadow="never" class="q-card">
        <template #header>
          <div class="q-head">
            <el-tag size="small" :type="question.question_type === 'SINGLE_CHOICE' ? 'primary' : 'warning'">
              {{ question.question_type === 'SINGLE_CHOICE' ? '单选' : '简答' }}
            </el-tag>
            <span class="stem">{{ question.stem }}</span>
            <el-tag v-if="isPassed(question.id)" type="success" size="small">已通过</el-tag>
          </div>
        </template>

        <el-radio-group
          v-if="question.question_type === 'SINGLE_CHOICE'"
          v-model="answers[question.id]"
          :disabled="isPassed(question.id)"
        >
          <el-radio
            v-for="(opt, idx) in question.options || []"
            :key="idx"
            :value="opt"
            class="option"
          >
            {{ opt }}
          </el-radio>
        </el-radio-group>
        <el-input
          v-else
          v-model="answers[question.id]"
          type="textarea"
          :rows="5"
          :disabled="isPassed(question.id)"
          placeholder="请用你自己的话作答（不少于 20 字）"
        />

        <div v-if="results[question.id]" class="feedback">
          <el-alert
            :type="results[question.id].status === 'ANSWER_PASSED' ? 'success' : 'error'"
            :closable="false"
            show-icon
            :title="results[question.id].status === 'ANSWER_PASSED' ? '本题通过' : '本题未通过'"
            :description="results[question.id].reasons.join('；') || '无'"
          />
          <p class="muted">
            本题 AI 率（参考）：{{ Math.round(results[question.id].ai_score * 100) }}% ·
            切题度：{{ Math.round(results[question.id].relevance * 100) }}% ·
            与原文重合：{{ Math.round(results[question.id].copy_ratio * 100) }}% ·
            第 {{ results[question.id].attempt_no }} 次作答
          </p>
        </div>

        <div class="q-actions">
          <el-button
            type="primary"
            :loading="submittingId === question.id"
            :disabled="isPassed(question.id)"
            @click="submit(question)"
          >
            提交本题
          </el-button>
        </div>
      </el-card>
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

.q-card {
  margin-bottom: 16px;
}

.q-head {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.stem {
  font-weight: 600;
  color: #1e293b;
}

.option {
  display: block;
  margin: 6px 0;
}

.feedback {
  margin-top: 12px;
}

.q-actions {
  margin-top: 12px;
}

.muted {
  color: #94a3b8;
  font-size: 13px;
}
</style>