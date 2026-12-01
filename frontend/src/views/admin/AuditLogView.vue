<script setup lang="ts">
import { onMounted, ref } from 'vue'

import StateBlock from '@/components/StateBlock.vue'
import { listAuditLogs, verifyAuditChain } from '@/api/admin'
import type { AuditLogItem } from '@/api/types'

const loading = ref(false)
const error = ref('')
const logs = ref<AuditLogItem[]>([])
const verifying = ref(false)
const verifyResult = ref<{ valid: boolean; count: number; broken_at: number | null } | null>(null)

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const resp = await listAuditLogs(100)
    logs.value = resp.data
  } catch (err) {
    error.value = (err as Error).message || '加载审计日志失败'
  } finally {
    loading.value = false
  }
}

async function verify(): Promise<void> {
  verifying.value = true
  try {
    const resp = await verifyAuditChain()
    verifyResult.value = resp.data
  } finally {
    verifying.value = false
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="toolbar">
      <h2>审计日志</h2>
      <el-button type="primary" :loading="verifying" @click="verify">校验哈希链</el-button>
    </div>

    <el-alert
      v-if="verifyResult"
      :type="verifyResult.valid ? 'success' : 'error'"
      :closable="false"
      show-icon
      class="mb"
      :title="`哈希链${verifyResult.valid ? '完整' : '被篡改'} · 共 ${verifyResult.count} 条 · 断链位置：${verifyResult.broken_at ?? '无'}`"
    />

    <StateBlock :loading="loading" :error="error" :empty="logs.length === 0" empty-text="暂无审计日志">
      <el-table :data="logs" border size="small">
        <el-table-column prop="id" label="ID" width="70" />
        <el-table-column prop="actor" label="操作者" width="150" />
        <el-table-column prop="action" label="动作" width="180" />
        <el-table-column prop="target" label="对象" />
        <el-table-column prop="curr_hash" label="当前哈希" width="150">
          <template #default="{ row }">{{ row.curr_hash.slice(0, 16) }}</template>
        </el-table-column>
        <el-table-column prop="timestamp" label="时间" width="200" />
      </el-table>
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
</style>