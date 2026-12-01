<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import type { EChartsOption } from 'echarts'

import EChart from '@/components/EChart.vue'
import EvidencePanel from '@/components/EvidencePanel.vue'
import StateBlock from '@/components/StateBlock.vue'
import { exportEvidence, getEvidence, getSubmission, getTrend, resubmitSubmission } from '@/api/submissions'
import type { Detection, EvidencePack, FeatureAttribution, Submission } from '@/api/types'

interface ResultDetection extends Detection {
  suggestions?: string[]
  paragraphs?: Array<Record<string, unknown>>
  features?: FeatureAttribution[]
}

interface TrendPoint {
  version: number
  final_score: number | null
  status: string
}

const route = useRoute()
const router = useRouter()
const submissionId = computed(() => String(route.params.id || ''))

const loading = ref(false)
const error = ref('')
const submitting = ref(false)
const submission = ref<Submission | null>(null)
const detection = ref<ResultDetection | null>(null)
const evidence = ref<EvidencePack | null>(null)
const trend = ref<TrendPoint[]>([])

const riskLabel = computed(() => (detection.value ? detection.value.risk_level : '—'))

function riskColor(score: number): string {
  if (score >= 60) return '#dc2626'
  if (score >= 30) return '#f59e0b'
  return '#16a34a'
}

const gaugeOption = computed<EChartsOption>(() => {
  const score = detection.value?.final_score ?? 0
  return {
    series: [
      {
        type: 'gauge',
        min: 0,
        max: 100,
        progress: { show: true, width: 12 },
        axisLine: { lineStyle: { width: 12 } },
        detail: { valueAnimation: true, formatter: '{value}', fontSize: 28 },
        data: [{ value: score, itemStyle: { color: riskColor(score) } }],
      },
    ],
  }
})

const radarOption = computed<EChartsOption>(() => {
  const features = evidence.value?.feature_attribution || detection.value?.features || []
  return {
    radar: {
      indicator: features.map((f) => ({ name: f.key, max: 100 })),
      radius: '65%',
    },
    series: [
      {
        type: 'radar',
        data: [{ value: features.map((f) => f.score), name: '六维特征' }],
        areaStyle: { opacity: 0.25 },
        itemStyle: { color: '#2563eb' },
      },
    ],
  }
})

const paragraphList = computed<Array<Record<string, unknown>>>(
  () => (detection.value?.paragraphs as Array<Record<string, unknown>>) || [],
)

const heatmapOption = computed<EChartsOption>(() => {
  const data = paragraphList.value.map((p, idx) => [
    idx,
    0,
    typeof p.ai_probability === 'number' ? p.ai_probability : 0,
  ])
  return {
    tooltip: { formatter: (params: unknown) => {
      const p = params as { data: [number, number, number] }
      return `段落 ${p.data[0]}：AI 概率 ${(p.data[2] * 100).toFixed(0)}%`
    } },
    grid: { left: 40, right: 20, top: 20, bottom: 40 },
    xAxis: { type: 'category', data: paragraphList.value.map((_, idx) => `段${idx + 1}`) },
    yAxis: { type: 'category', data: ['AI 概率'] },
    visualMap: { min: 0, max: 1, calculable: true, orient: 'horizontal', left: 'center', bottom: 0, inRange: { color: ['#86efac', '#fde68a', '#fca5a5'] } },
    series: [{ type: 'heatmap', data }],
  }
})

const trendOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'axis' },
  grid: { left: 40, right: 20, top: 30, bottom: 30 },
  xAxis: { type: 'category', data: trend.value.map((p) => `v${p.version}`) },
  yAxis: { type: 'value', max: 100 },
  series: [{ type: 'line', smooth: true, data: trend.value.map((p) => p.final_score ?? 0), itemStyle: { color: '#2563eb' } }],
}))

const suggestions = computed(() => detection.value?.suggestions || [])
const suspicious = computed(() => evidence.value?.suspicious_sentences_text || [])

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const detail = await getSubmission(submissionId.value)
    submission.value = detail.data.submission
    detection.value = detail.data.detection as ResultDetection | null
    evidence.value = detail.data.evidence_summary
    const trendResp = await getTrend(submissionId.value)
    trend.value = trendResp.data.points
    const ev = await getEvidence(submissionId.value)
    evidence.value = ev.data
  } catch (err) {
    error.value = (err as Error).message || '加载结果失败'
  } finally {
    loading.value = false
  }
}

function goAnswer(): void {
  router.push(`/student/answer/${submissionId.value}`)
}

function goProcess(): void {
  router.push(`/student/process/${submissionId.value}`)
}

function goAppeal(): void {
  router.push(`/student/appeal/${submissionId.value}`)
}

async function handleExport(): Promise<void> {
  const resp = await exportEvidence(submissionId.value, 'md')
  const markdown = resp.data.markdown || ''
  const blob = new Blob([markdown], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `evidence-${submissionId.value}.md`
  link.click()
  URL.revokeObjectURL(url)
}

async function handleResubmit(file: File): Promise<void> {
  submitting.value = true
  try {
    const resp = await resubmitSubmission(submissionId.value, file)
    ElMessage.success('重提交成功')
    router.push(`/student/result/${resp.data.submission.id}`)
  } finally {
    submitting.value = false
  }
}

function onResubmitChange(uploadFile: { raw?: File }): void {
  if (uploadFile.raw) {
    handleResubmit(uploadFile.raw)
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="toolbar">
      <h2>检测结果</h2>
      <div class="actions">
        <el-button @click="goProcess">过程留痕</el-button>
        <el-button @click="goAppeal">申诉</el-button>
      </div>
    </div>

    <StateBlock :loading="loading" :error="error" :empty="!detection" empty-text="暂无检测结果">
      <el-alert
        v-if="detection?.degraded"
        type="warning"
        :closable="false"
        show-icon
        title="降级检测，不得作为处分依据"
        description="当前为 Mock/降级检测，证据不足时平台弃权。"
        class="mb"
      />
      <el-alert
        v-else-if="detection && detection.confidence < 0.6"
        type="warning"
        :closable="false"
        show-icon
        title="低置信提示：多信号一致性不足，需人工复核"
        class="mb"
      />

      <div class="top-grid">
        <el-card shadow="never">
          <template #header>总分仪表盘（参考分）</template>
          <EChart :option="gaugeOption" height="240px" />
          <p class="center">风险分级：<strong>{{ riskLabel }}</strong> · 非事实认定</p>
        </el-card>
        <el-card shadow="never">
          <template #header>六维特征雷达</template>
          <EChart :option="radarOption" height="240px" />
        </el-card>
      </div>

      <el-card shadow="never" class="mt">
        <template #header>段落热力图（点击下方表格查看 reason）</template>
        <EChart :option="heatmapOption" height="200px" />
        <el-table :data="paragraphList" size="small" border>
          <el-table-column type="expand">
            <template #default="{ row }">
              <div class="reason">reason：{{ row.reason || '无' }}</div>
            </template>
          </el-table-column>
          <el-table-column prop="index" label="段落" width="70" />
          <el-table-column prop="char_count" label="字数" width="80" />
          <el-table-column prop="sentence_count" label="句数" width="80" />
          <el-table-column label="AI 概率（参考）" width="140">
            <template #default="{ row }">
              {{ typeof row.ai_probability === 'number' ? Math.round(row.ai_probability * 100) + '%' : '—' }}
            </template>
          </el-table-column>
          <el-table-column label="字符区间">
            <template #default="{ row }">{{ row.char_range?.[0] }} - {{ row.char_range?.[1] }}</template>
          </el-table-column>
        </el-table>
      </el-card>

      <el-card shadow="never" class="mt">
        <template #header>可疑句高亮（仅文本插值，未使用 innerHTML）</template>
        <div v-if="suspicious.length" class="quotes">
          <p v-for="(text, idx) in suspicious" :key="idx" class="quote">{{ text }}</p>
        </div>
        <div v-else class="muted">暂无经授权可见的可疑句文本（学生仅见脱敏摘要）。</div>
      </el-card>

      <el-card shadow="never" class="mt">
        <template #header>修改建议</template>
        <ul v-if="suggestions.length" class="suggestions">
          <li v-for="(item, idx) in suggestions" :key="idx">{{ item }}</li>
        </ul>
        <div v-else class="muted">暂无修改建议</div>
      </el-card>

      <el-card shadow="never" class="mt">
        <template #header>历史版本趋势（参考分）</template>
        <EChart :option="trendOption" height="220px" />
      </el-card>

      <div class="mt">
        <h3>证据包</h3>
        <EvidencePanel v-if="evidence" :evidence="evidence" @export="handleExport" />
      </div>

      <div class="bottom-actions mt">
        <el-button v-if="submission && ['ARTICLE_REJECTED', 'SUBMITTED'].includes(submission.status)" type="primary" @click="goAnswer">
          进入答题
        </el-button>
        <el-upload :auto-upload="false" :show-file-list="false" :on-change="onResubmitChange">
          <el-button :loading="submitting">重新提交（v{{ (submission?.version ?? 1) + 1 }}）</el-button>
        </el-upload>
        <span class="muted">剩余重交次数（按默认 3 次）：{{ Math.max(0, 3 - (submission?.version ?? 1)) }}</span>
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
  flex-wrap: wrap;
  gap: 8px;
}

.actions {
  display: flex;
  gap: 8px;
}

.mb {
  margin-bottom: 12px;
}

.mt {
  margin-top: 16px;
}

.top-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.center {
  text-align: center;
  color: #64748b;
}

.reason {
  padding: 8px 16px;
  color: #475569;
  background: #f8fafc;
}

.quotes {
  border-left: 3px solid #f59e0b;
  padding-left: 12px;
}

.quote {
  margin: 6px 0;
  color: #334155;
}

.suggestions {
  margin: 0;
  padding-left: 18px;
  color: #475569;
}

.muted {
  color: #94a3b8;
  font-size: 13px;
}

.bottom-actions {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

@media (max-width: 900px) {
  .top-grid {
    grid-template-columns: 1fr;
  }
}
</style>