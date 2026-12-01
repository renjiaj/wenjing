<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'

import EvidencePanel from '@/components/EvidencePanel.vue'
import ProcessTimeline from '@/components/ProcessTimeline.vue'
import StateBlock from '@/components/StateBlock.vue'
import { createReview, decideReview, getReviewQueue } from '@/api/reviews'
import { exportEvidence, getEvidence, getProcess, getSubmission } from '@/api/submissions'
import type {
  EvidencePack,
  ProcessTimelineItem,
  ReviewQueueItem,
  Submission,
} from '@/api/types'

const TIERS = [
  { key: 'HIGH_CONFIDENCE_SUSPICIOUS', label: '高置信可疑（快速复核）' },
  { key: 'NEEDS_MANUAL_REVIEW', label: '需人工复核' },
  { key: 'INSUFFICIENT_EVIDENCE', label: '证据不足（平台弃权）' },
]

const columns = reactive<Record<string, ReviewQueueItem[]>>({
  HIGH_CONFIDENCE_SUSPICIOUS: [],
  NEEDS_MANUAL_REVIEW: [],
  INSUFFICIENT_EVIDENCE: [],
})

const loading = ref(false)
const error = ref('')
const drawer = ref(false)
const activeTab = ref('evidence')
const selected = ref<ReviewQueueItem | null>(null)
const detailLoading = ref(false)
const submission = ref<Submission | null>(null)
const evidence = ref<EvidencePack | null>(null)
const processItems = ref<ProcessTimelineItem[]>([])
const reviewId = ref('')
const decision = ref('CONFIRM')
const comment = ref('')
const snapshotMarkdown = ref('')

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    for (const tier of TIERS) {
      const resp = await getReviewQueue({ route_tier: tier.key, sort: 'final_score' })
      columns[tier.key] = resp.data
    }
  } catch (err) {
    error.value = (err as Error).message || '加载复核队列失败'
  } finally {
    loading.value = false
  }
}

async function open(item: ReviewQueueItem): Promise<void> {
  selected.value = item
  drawer.value = true
  activeTab.value = 'evidence'
  reviewId.value = ''
  decision.value = 'CONFIRM'
  comment.value = ''
  snapshotMarkdown.value = ''
  detailLoading.value = true
  try {
    const detail = await getSubmission(item.submission_id)
    submission.value = detail.data.submission
    const ev = await getEvidence(item.submission_id)
    evidence.value = ev.data
    const proc = await getProcess(item.submission_id)
    processItems.value = proc.data.timeline
  } finally {
    detailLoading.value = false
  }
}

async function decide(): Promise<void> {
  if (!selected.value) return
  if (!reviewId.value) {
    const created = await createReview(selected.value.submission_id)
    reviewId.value = created.data.review_id
  }
  await decideReview(reviewId.value, decision.value, comment.value)
  ElMessage.success('复核结论已留痕')
  drawer.value = false
  await load()
}

async function loadSnapshot(): Promise<void> {
  if (!selected.value) return
  const resp = await exportEvidence(selected.value.submission_id, 'md')
  snapshotMarkdown.value = resp.data.markdown || ''
}

onMounted(load)
</script>

<template>
  <div>
    <el-alert
      type="info"
      :closable="false"
      show-icon
      title="三档复核路由仅为线索，不自动处分；证据不足时平台弃权、不打扰教师。"
      class="mb"
    />

    <StateBlock :loading="loading" :error="error" :empty="false">
      <div class="board">
        <el-card v-for="tier in TIERS" :key="tier.key" shadow="never" class="column">
          <template #header>
            <div class="col-head">
              <span>{{ tier.label }}</span>
              <el-tag size="small">{{ columns[tier.key].length }}</el-tag>
            </div>
          </template>
          <el-empty v-if="columns[tier.key].length === 0" description="暂无" />
          <div
            v-for="item in columns[tier.key]"
            :key="item.submission_id"
            class="queue-item"
            @click="open(item)"
          >
            <div class="qi-head">
              <span class="qi-id">{{ item.submission_id.slice(0, 8) }}</span>
              <el-tag size="small" type="warning">参考分 {{ item.final_score }}</el-tag>
            </div>
            <div class="qi-meta">置信度 {{ Math.round(item.confidence * 100) }}% · {{ item.status }}</div>
          </div>
        </el-card>
      </div>
    </StateBlock>

    <el-drawer v-model="drawer" title="结构化证据与复核" size="60%" direction="rtl">
      <StateBlock :loading="detailLoading">
        <el-tabs v-model="activeTab">
          <el-tab-pane label="证据包" name="evidence">
            <EvidencePanel v-if="evidence" :evidence="evidence" @export="loadSnapshot" />
            <el-empty v-else description="暂无证据" />
          </el-tab-pane>
          <el-tab-pane label="过程摘要" name="process">
            <ProcessTimeline v-if="processItems.length" :items="processItems" />
            <el-empty v-else description="暂无过程留痕" />
          </el-tab-pane>
          <el-tab-pane label="结论留痕" name="decision">
            <el-radio-group v-model="decision">
              <el-radio value="CONFIRM">确认（继续人工流程）</el-radio>
              <el-radio value="EXCLUDE">排除（独立完成）</el-radio>
              <el-radio value="INTERVIEW">面谈核实</el-radio>
              <el-radio value="ABSTAIN">弃权</el-radio>
            </el-radio-group>
            <el-input v-model="comment" type="textarea" :rows="3" placeholder="批注（加密保存）" class="mt8" />
            <el-button type="primary" class="mt8" @click="decide">提交结论</el-button>
            <p class="muted">提交对象：{{ submission?.id }} · 复核结论不会自动修改阈值。</p>
          </el-tab-pane>
          <el-tab-pane label="申诉快照" name="snapshot">
            <el-button @click="loadSnapshot">加载只读证据快照</el-button>
            <pre v-if="snapshotMarkdown" class="snapshot">{{ snapshotMarkdown }}</pre>
          </el-tab-pane>
        </el-tabs>
      </StateBlock>
    </el-drawer>
  </div>
</template>

<style scoped>
.mb {
  margin-bottom: 16px;
}

.board {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
}

.col-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.queue-item {
  padding: 10px;
  border: 1px solid #e5e7eb;
  border-radius: 6px;
  margin-bottom: 10px;
  cursor: pointer;
}

.queue-item:hover {
  background: #f8fafc;
}

.qi-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.qi-id {
  font-family: monospace;
  color: #1e293b;
}

.qi-meta {
  margin-top: 6px;
  color: #94a3b8;
  font-size: 12px;
}

.mt8 {
  margin-top: 8px;
}

.muted {
  color: #94a3b8;
  font-size: 13px;
}

.snapshot {
  margin-top: 12px;
  background: #0f172a;
  color: #e2e8f0;
  padding: 12px;
  border-radius: 6px;
  font-size: 12px;
  max-height: 420px;
  overflow: auto;
}

@media (max-width: 900px) {
  .board {
    grid-template-columns: 1fr;
  }
}
</style>