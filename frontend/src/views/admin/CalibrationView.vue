<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'

import StateBlock from '@/components/StateBlock.vue'
import { getCalibration } from '@/api/admin'

interface CalibrationData {
  current_high_threshold: number
  reject_rate: number
  manual_rate: number
  suggestions: string[]
  applied: boolean
  note: string
}

const loading = ref(false)
const error = ref('')
const data = ref<CalibrationData | null>(null)

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const resp = await getCalibration()
    data.value = resp.data
  } catch (err) {
    error.value = (err as Error).message || '加载校准建议失败'
  } finally {
    loading.value = false
  }
}

function confirmReadonly(): void {
  ElMessage.info('校准建议为只读，不会自动修改阈值；如需应用请到“政策配置”页二次确认后写入。')
}

onMounted(load)
</script>

<template>
  <div>
    <div class="toolbar"><h2>阈值校准建议</h2></div>
    <el-alert
      type="warning"
      :closable="false"
      show-icon
      title="只读建议，不自动修改阈值；需管理员确认后写入 routing_policies 并写审计。"
      class="mb"
    />

    <StateBlock :loading="loading" :error="error" :empty="!data">
      <div class="kpi">
        <el-card shadow="never"><div class="v">{{ data?.current_high_threshold }}</div><div class="l">当前高阈值</div></el-card>
        <el-card shadow="never"><div class="v">{{ Math.round((data?.reject_rate ?? 0) * 100) }}%</div><div class="l">打回率</div></el-card>
        <el-card shadow="never"><div class="v">{{ Math.round((data?.manual_rate ?? 0) * 100) }}%</div><div class="l">人工复核率</div></el-card>
        <el-card shadow="never"><div class="v">{{ data?.applied ? '已应用' : '未应用' }}</div><div class="l">应用状态</div></el-card>
      </div>

      <el-card shadow="never">
        <template #header>校准建议</template>
        <ul class="tips">
          <li v-for="(item, idx) in data?.suggestions || []" :key="idx">{{ item }}</li>
        </ul>
        <p class="muted">{{ data?.note }}</p>
        <el-button type="primary" @click="confirmReadonly">确认已读（只读）</el-button>
      </el-card>
    </StateBlock>
  </div>
</template>

<style scoped>
.toolbar {
  margin-bottom: 12px;
}

.mb {
  margin-bottom: 16px;
}

.kpi {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 16px;
}

.v {
  font-size: 26px;
  font-weight: 700;
  color: #2563eb;
}

.l {
  color: #64748b;
  font-size: 13px;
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

@media (max-width: 900px) {
  .kpi {
    grid-template-columns: repeat(2, 1fr);
  }
}
</style>