<script setup lang="ts">
import { onMounted, ref } from 'vue'

import StateBlock from '@/components/StateBlock.vue'
import { listPolicies } from '@/api/admin'
import { getHealth, type HealthInfo } from '@/api/system'

const loading = ref(false)
const error = ref('')
const health = ref<HealthInfo | null>(null)
const policyCount = ref(0)

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const resp = await getHealth()
    health.value = resp.data
    const policies = await listPolicies()
    policyCount.value = policies.data.length
  } catch (err) {
    error.value = (err as Error).message || '加载系统配置失败'
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="toolbar"><h2>系统配置</h2></div>
    <StateBlock :loading="loading" :error="error" :empty="!health">
      <el-card shadow="never" class="mb">
        <template #header>运行状态</template>
        <el-descriptions :column="2" border>
          <el-descriptions-item label="服务状态">{{ health?.status }}</el-descriptions-item>
          <el-descriptions-item label="版本">{{ health?.version }}</el-descriptions-item>
          <el-descriptions-item label="LLM 模式">
            <el-tag :type="health?.llm_mode === 'mock' ? 'warning' : 'success'">
              {{ health?.llm_mode }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="策略条数">{{ policyCount }}</el-descriptions-item>
        </el-descriptions>
      </el-card>

      <el-alert
        type="info"
        :closable="false"
        show-icon
        title="敏感配置（密钥、模型地址、数据库连接）来自环境变量，不在界面展示。"
      />
      <p class="muted">LLM 为 mock 时表示降级检测，结果不得作为处分依据。</p>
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

.muted {
  color: #94a3b8;
  font-size: 13px;
}
</style>