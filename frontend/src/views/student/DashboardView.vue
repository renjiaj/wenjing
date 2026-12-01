<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import type { EChartsOption } from 'echarts'

import EChart from '@/components/EChart.vue'
import StateBlock from '@/components/StateBlock.vue'
import { listMySubmissions, type MySubmissionItem } from '@/api/mySubmissions'
import { getTrend } from '@/api/submissions'
import { useAssignmentStore } from '@/stores/assignment'

const router = useRouter()
const assignmentStore = useAssignmentStore()

const loading = ref(false)
const error = ref('')
const items = ref<MySubmissionItem[]>([])
const trendPoints = ref<Array<{ version: number; final_score: number | null }>>([])
const trendLoading = ref(false)

const statusLabel: Record<string, string> = {
  SUBMITTED: '已提交',
  ARTICLE_REJECTED: '文章被打回',
  ARTICLE_PASSED: '文章已通过',
  COMPLETED: '已完成',
  MANUAL_REVIEW: '人工复核',
}

const statusType: Record<string, 'success' | 'warning' | 'danger' | 'info' | 'primary'> = {
  SUBMITTED: 'info',
  ARTICLE_REJECTED: 'danger',
  ARTICLE_PASSED: 'primary',
  COMPLETED: 'success',
  MANUAL_REVIEW: 'warning',
}

const trendOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'axis' },
  grid: { left: 40, right: 20, top: 30, bottom: 30 },
  xAxis: { type: 'category', data: trendPoints.value.map((p) => `v${p.version}`) },
  yAxis: { type: 'value', max: 100 },
  series: [
    {
      type: 'line',
      smooth: true,
      data: trendPoints.value.map((p) => p.final_score ?? 0),
      itemStyle: { color: '#2563eb' },
      areaStyle: { opacity: 0.15 },
    },
  ],
}))

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    await assignmentStore.load()
    const resp = await listMySubmissions()
    items.value = resp.data
    const latest = resp.data[0]
    if (latest) {
      trendLoading.value = true
      try {
        const trend = await getTrend(latest.id)
        trendPoints.value = trend.data.points
      } finally {
        trendLoading.value = false
      }
    }
  } catch (err) {
    error.value = (err as Error).message || '加载失败'
  } finally {
    loading.value = false
  }
}

function viewResult(id: string): void {
  router.push(`/student/result/${id}`)
}

function viewProcess(id: string): void {
  router.push(`/student/process/${id}`)
}

onMounted(load)
</script>

<template>
  <div>
    <el-alert
      type="info"
      :closable="false"
      show-icon
      title="分数为参考分，非事实认定；检测结果不直接用于惩罚。"
      class="mb"
    />

    <div class="toolbar">
      <h2>学生工作台</h2>
      <el-button type="primary" @click="router.push('/student/submit')">提交新作业</el-button>
    </div>

    <StateBlock :loading="loading" :error="error" :empty="items.length === 0" empty-text="还没有提交记录">
      <div class="cards">
        <el-card v-for="item in items" :key="item.id" class="work-card" shadow="hover">
          <div class="card-head">
            <span class="title">{{ item.assignment_title || '未命名作业' }}</span>
            <el-tag :type="statusType[item.status] || 'info'">
              {{ statusLabel[item.status] || item.status }}
            </el-tag>
          </div>
          <div class="card-meta">
            <span>课程：{{ item.course_name || '—' }}</span>
            <span>版本：v{{ item.version }}</span>
            <span>截止时间：未设置</span>
          </div>
          <div class="card-score">
            <span class="score">{{ item.final_score ?? '—' }}</span>
            <span class="score-label">当前参考 AI 分</span>
            <span class="remain">剩余重交：{{ Math.max(0, 3 - item.version) }} 次</span>
          </div>
          <div class="card-actions">
            <el-button size="small" type="primary" @click="viewResult(item.id)">查看结果</el-button>
            <el-button size="small" @click="viewProcess(item.id)">过程留痕</el-button>
          </div>
        </el-card>
      </div>
    </StateBlock>

    <el-card v-if="items.length" class="trend-card" shadow="never">
      <template #header>最新提交 AI 分趋势（参考分）</template>
      <StateBlock :loading="trendLoading" :empty="trendPoints.length === 0" empty-text="暂无趋势数据">
        <EChart :option="trendOption" height="240px" />
      </StateBlock>
    </el-card>
  </div>
</template>

<style scoped>
.mb {
  margin-bottom: 16px;
}

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
  flex-wrap: wrap;
  gap: 8px;
}

.cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 16px;
}

.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.title {
  font-weight: 600;
  color: #1e293b;
}

.card-meta {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  color: #64748b;
  font-size: 13px;
  margin: 10px 0;
}

.card-score {
  display: flex;
  align-items: baseline;
  gap: 8px;
  flex-wrap: wrap;
}

.score {
  font-size: 30px;
  font-weight: 700;
  color: #2563eb;
}

.score-label,
.remain {
  color: #64748b;
  font-size: 13px;
}

.card-actions {
  margin-top: 12px;
  display: flex;
  gap: 8px;
}

.trend-card {
  margin-top: 16px;
}
</style>