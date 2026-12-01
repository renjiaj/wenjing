<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import StateBlock from '@/components/StateBlock.vue'
import { getExplainability } from '@/api/admin'

const route = useRoute()
const submissionId = computed(() => String(route.params.id || ''))

const loading = ref(false)
const error = ref('')
const format = ref<'json' | 'md'>('json')
const report = ref<Record<string, unknown> | null>(null)
const markdown = ref('')

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const resp = await getExplainability(submissionId.value, format.value)
    if (format.value === 'md') {
      markdown.value = (resp.data.markdown as string) || ''
    } else {
      report.value = resp.data
    }
  } catch (err) {
    error.value = (err as Error).message || '加载可解释报告失败'
  } finally {
    loading.value = false
  }
}

function switchFormat(value: 'json' | 'md'): void {
  format.value = value
  load()
}

onMounted(load)
</script>

<template>
  <div>
    <div class="toolbar">
      <h2>可解释报告</h2>
      <el-radio-group :model-value="format" @change="(v: string | number | boolean) => switchFormat(v as 'json' | 'md')">
        <el-radio-button value="json">JSON</el-radio-button>
        <el-radio-button value="md">Markdown</el-radio-button>
      </el-radio-group>
    </div>

    <el-alert
      type="info"
      :closable="false"
      show-icon
      title="面向教务/申诉委员会；结论、证据强度、局限、版本、阈值、弃权原因，不构成学术不端结论。"
      class="mb"
    />

    <StateBlock :loading="loading" :error="error" :empty="format === 'json' ? !report : !markdown">
      <el-card v-if="format === 'json' && report" shadow="never">
        <el-descriptions :column="1" border>
          <el-descriptions-item label="提交">{{ report.submission_id }}</el-descriptions-item>
          <el-descriptions-item label="状态">{{ report.status }}</el-descriptions-item>
          <el-descriptions-item label="结论">{{ report.conclusion }}</el-descriptions-item>
          <el-descriptions-item label="复核路由">{{ report.route_tier }}</el-descriptions-item>
          <el-descriptions-item label="证据强度">{{ report.evidence_strength }}</el-descriptions-item>
          <el-descriptions-item label="弃权">{{ report.abstain }}</el-descriptions-item>
          <el-descriptions-item label="弃权原因">{{ report.abstain_reason || '无' }}</el-descriptions-item>
          <el-descriptions-item label="是否降级">{{ report.degraded }}</el-descriptions-item>
        </el-descriptions>
        <h4>局限</h4>
        <ul>
          <li v-for="(item, idx) in (report.limitations as string[] || [])" :key="idx">{{ item }}</li>
        </ul>
        <p class="muted">{{ report.disclaimer }}</p>
      </el-card>
      <pre v-else-if="format === 'md'" class="markdown">{{ markdown }}</pre>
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
  margin-bottom: 12px;
}

h4 {
  margin: 16px 0 8px;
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