<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { EChartsOption } from 'echarts'

import EChart from '@/components/EChart.vue'
import StateBlock from '@/components/StateBlock.vue'
import { getOverview, getRiskTrends, type StatsOverview } from '@/api/stats'
import type { RiskTrendItem } from '@/api/types'

const loading = ref(false)
const error = ref('')
const overview = ref<StatsOverview | null>(null)
const trends = ref<RiskTrendItem[]>([])

const pieOption = computed<EChartsOption>(() => ({
  tooltip: { trigger: 'item' },
  series: [
    {
      type: 'pie',
      radius: ['40%', '68%'],
      data: Object.entries(overview.value?.rejection_distribution || {}).map(([name, value]) => ({
        name,
        value,
      })),
      label: { formatter: '{b}: {c}' },
    },
  ],
}))

const barOption = computed<EChartsOption>(() => {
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
    const ov = await getOverview()
    overview.value = ov.data
    const tr = await getRiskTrends()
    trends.value = tr.data.distribution
  } catch (err) {
    error.value = (err as Error).message || '加载统计失败'
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="toolbar"><h2>班级统计</h2></div>
    <StateBlock :loading="loading" :error="error" :empty="!overview">
      <div class="kpi">
        <el-card shadow="never"><div class="kpi-value">{{ overview?.total_submissions ?? 0 }}</div><div class="kpi-label">提交总数</div></el-card>
        <el-card shadow="never"><div class="kpi-value">{{ Math.round((overview?.pass_rate ?? 0) * 100) }}%</div><div class="kpi-label">通过率</div></el-card>
        <el-card shadow="never"><div class="kpi-value">{{ overview?.rejection_distribution?.ARTICLE_REJECTED ?? 0 }}</div><div class="kpi-label">打回次数</div></el-card>
        <el-card shadow="never"><div class="kpi-value">{{ overview?.avg_final_score ?? 0 }}</div><div class="kpi-label">平均参考分</div></el-card>
      </div>

      <div class="charts">
        <el-card shadow="never">
          <template #header>打回/复核分布</template>
          <EChart :option="pieOption" height="280px" />
        </el-card>
        <el-card shadow="never">
          <template #header>按课程/风险等级分布（聚合，不暴露个体）</template>
          <EChart :option="barOption" height="280px" />
        </el-card>
      </div>
    </StateBlock>
  </div>
</template>

<style scoped>
.toolbar {
  margin-bottom: 12px;
}

.kpi {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 16px;
}

.kpi-value {
  font-size: 28px;
  font-weight: 700;
  color: #2563eb;
}

.kpi-label {
  color: #64748b;
  font-size: 13px;
}

.charts {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

@media (max-width: 900px) {
  .kpi {
    grid-template-columns: repeat(2, 1fr);
  }
  .charts {
    grid-template-columns: 1fr;
  }
}
</style>