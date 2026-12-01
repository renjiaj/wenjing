<script setup lang="ts">
import { computed } from 'vue'
import type { EChartsOption } from 'echarts'

import type { EvidencePack } from '@/api/types'
import EChart from './EChart.vue'

const props = defineProps<{ evidence: EvidencePack }>()
const emit = defineEmits<{ (e: 'export'): void }>()

const routeLabel = computed(() => {
  const map: Record<string, string> = {
    HIGH_CONFIDENCE_SUSPICIOUS: '高置信可疑（进入教师快速复核）',
    NEEDS_MANUAL_REVIEW: '需人工复核',
    INSUFFICIENT_EVIDENCE: '证据不足（平台弃权）',
    LOW_RISK_PASS: '低风险通过（内部状态，非确定非 AI）',
  }
  return map[props.evidence.route_tier] || props.evidence.route_tier
})

const routeTagType = computed(() => {
  if (props.evidence.route_tier === 'HIGH_CONFIDENCE_SUSPICIOUS') return 'danger'
  if (props.evidence.route_tier === 'NEEDS_MANUAL_REVIEW') return 'warning'
  if (props.evidence.route_tier === 'INSUFFICIENT_EVIDENCE') return 'info'
  return 'success'
})

const attributionOption = computed<EChartsOption>(() => {
  const items = props.evidence.feature_attribution || []
  return {
    tooltip: {},
    grid: { left: 120, right: 24, top: 16, bottom: 24 },
    xAxis: { type: 'value', max: 100, name: '得分' },
    yAxis: { type: 'category', data: items.map((i) => i.key) },
    series: [
      {
        type: 'bar',
        data: items.map((i) => i.score),
        itemStyle: { color: '#3b82f6' },
        label: { show: true, position: 'right' },
      },
    ],
  }
})
</script>

<template>
  <div class="evidence-panel">
    <div class="evidence-head">
      <el-tag :type="routeTagType" effect="dark">{{ routeLabel }}</el-tag>
      <span class="confidence">置信度：{{ Math.round(evidence.confidence * 100) }}%</span>
      <div class="spacer" />
      <el-button size="small" @click="emit('export')">导出申诉材料快照</el-button>
    </div>

    <el-alert
      v-if="evidence.abstain"
      type="warning"
      :closable="false"
      show-icon
      title="平台弃权：证据不足，不输出确定结论，不打扰教师"
      :description="evidence.abstain_reason || ''"
      class="mb"
    />

    <h4>特征归因</h4>
    <EChart :option="attributionOption" height="240px" />
    <el-table :data="evidence.feature_attribution" size="small" border>
      <el-table-column prop="key" label="特征" width="170" />
      <el-table-column prop="score" label="得分" width="90" />
      <el-table-column prop="weight" label="权重" width="80" />
      <el-table-column prop="contribution" label="贡献" width="90" />
      <el-table-column prop="explanation" label="说明" />
    </el-table>

    <h4>片段级定位</h4>
    <el-table :data="evidence.paragraph_evidence" size="small" border>
      <el-table-column prop="index" label="段落" width="70" />
      <el-table-column prop="char_count" label="字数" width="80" />
      <el-table-column prop="sentence_count" label="句数" width="80" />
      <el-table-column label="字符区间">
        <template #default="{ row }">{{ row.char_range[0] }} - {{ row.char_range[1] }}</template>
      </el-table-column>
    </el-table>

    <h4>可疑片段</h4>
    <div v-if="evidence.suspicious_sentences_text?.length" class="quote-list">
      <p v-for="(text, idx) in evidence.suspicious_sentences_text" :key="idx" class="quote-item">
        {{ text }}
      </p>
    </div>
    <div v-else class="muted">
      脱敏片段哈希：
      <span
        v-for="item in evidence.suspicious_sentences"
        :key="item.hash"
        class="hash-chip"
      >{{ item.hash }}</span>
      <span v-if="!evidence.suspicious_sentences.length">无</span>
    </div>

    <h4>相似来源线索</h4>
    <el-table v-if="evidence.similar_sources.length" :data="evidence.similar_sources" size="small" border>
      <el-table-column prop="source_type" label="来源类型" width="110" />
      <el-table-column prop="source_alias" label="脱敏来源" />
      <el-table-column prop="jaccard" label="Jaccard" width="100" />
      <el-table-column prop="cosine" label="余弦" width="90" />
      <el-table-column prop="overlap_count" label="重合数" width="90" />
    </el-table>
    <div v-else class="muted">暂未发现相似来源线索</div>

    <h4>元数据异常</h4>
    <el-table v-if="evidence.metadata_anomalies.length" :data="evidence.metadata_anomalies" size="small" border>
      <el-table-column prop="rule" label="规则" />
      <el-table-column prop="severity" label="程度" width="90" />
      <el-table-column prop="explanation" label="说明" />
    </el-table>
    <div v-else class="muted">暂无元数据异常</div>

    <h4>限制说明</h4>
    <ul class="limitations">
      <li v-for="(item, idx) in evidence.limitations" :key="idx">{{ item }}</li>
    </ul>
    <p class="muted">本证据包仅作复核线索，不构成学术不端结论，不直接用于惩罚。</p>
  </div>
</template>

<style scoped>
.evidence-panel {
  background: #fff;
  border-radius: 8px;
  padding: 16px;
}

.evidence-head {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}

.confidence {
  color: #475569;
}

.spacer {
  flex: 1;
}

.mb {
  margin-bottom: 12px;
}

h4 {
  margin: 18px 0 8px;
  color: #1e293b;
}

.muted {
  color: #94a3b8;
  font-size: 13px;
}

.quote-list {
  border-left: 3px solid #f59e0b;
  padding-left: 12px;
}

.quote-item {
  margin: 6px 0;
  color: #334155;
}

.hash-chip {
  display: inline-block;
  margin: 2px 4px;
  padding: 1px 6px;
  background: #f1f5f9;
  border-radius: 4px;
  font-family: monospace;
}

.limitations {
  margin: 0;
  padding-left: 18px;
  color: #475569;
  font-size: 13px;
}
</style>