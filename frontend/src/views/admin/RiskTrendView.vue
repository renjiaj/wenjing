<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { EChartsOption } from 'echarts'

import EChart from '@/components/EChart.vue'
import StateBlock from '@/components/StateBlock.vue'
import { getRiskTrends } from '@/api/stats'
import type { RiskTrendItem } from '@/api/types'

const loading = ref(false)
const error = ref('')
const trends = ref<RiskTrendItem[]>([])
const note = ref('')

const option = computed<EChartsOption>(() => {
  const courses = Array.from(new Set(trends.value.map((t) => t.course_name)))
  const levels = Array.from(new Set(trends.value.map((t) => t.risk_level)))
  return {
    tooltip: { trigger: 'axis' },
    legend: { data: levels },
    grid: { left: 48, right: 20, top: 40, bottom: 40 },
    xAxis: { type: 'category', data: courses, axisLabel: { interval: 0, rotate: 20 } },
    yAxis: { type: 'value' },
    series: levels.map((level) => ({
      name: level,
      type: 'bar',
      stack: 'risk',
      data: courses.map(
        (course) =>
          trends.value.find((t) => t.course_name === course && t.risk_level === level)?.count ?? 0,
      ),
    })),
  }
})

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const resp = await getRiskTrends()
    trends.value = resp.data.distribution
    note.value = resp.data.note
  } catch (err) {
    error.value = (err as Error).message || '加载风险趋势失败'
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="toolbar"><h2>风险趋势</h2></div>
    <StateBlock :loading="loading" :error="error" :empty="trends.length === 0" empty-text="暂无聚合数据">
      <el-card shadow="never">
        <template #header>按课程 / 风险等级聚合分布</template>
        <EChart :option="option" height="360px" />
        <p class="muted">{{ note }}</p>
      </el-card>
    </StateBlock>
  </div>
</template>

<style scoped>
.toolbar {
  margin-bottom: 12px;
}

.muted {
  color: #94a3b8;
  font-size: 13px;
}
</style>