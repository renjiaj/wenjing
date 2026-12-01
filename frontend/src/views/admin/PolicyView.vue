<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'

import StateBlock from '@/components/StateBlock.vue'
import { listPolicies, upsertPolicy } from '@/api/admin'
import { useUserStore } from '@/stores/user'
import type { PolicyItem } from '@/api/types'

const userStore = useUserStore()
const loading = ref(false)
const error = ref('')
const saving = ref(false)
const policies = ref<PolicyItem[]>([])

type Scope = 'GLOBAL' | 'COURSE' | 'ASSIGNMENT'

const form = reactive<{
  scope: Scope
  scope_id: string
  high_threshold: number
  manual_low: number
  manual_high: number
  max_resubmit: number
  max_answer_attempts: number
}>({
  scope: 'ASSIGNMENT',
  scope_id: '',
  high_threshold: 60,
  manual_low: 40,
  manual_high: 75,
  max_resubmit: 3,
  max_answer_attempts: 3,
})

const scopeOptions = computed<Scope[]>(() =>
  userStore.role === 'admin'
    ? ['GLOBAL', 'COURSE', 'ASSIGNMENT']
    : ['COURSE', 'ASSIGNMENT'],
)

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const resp = await listPolicies()
    policies.value = resp.data
  } catch (err) {
    error.value = (err as Error).message || '加载政策失败'
  } finally {
    loading.value = false
  }
}

async function save(): Promise<void> {
  const scopeId = form.scope === 'GLOBAL' ? null : form.scope_id
  if (form.scope !== 'GLOBAL' && !scopeId) {
    ElMessage.warning('请填写 scope_id（课程/作业 ID）')
    return
  }
  try {
    await ElMessageBox.confirm(
      '政策变更将影响后续检测路由，属敏感操作，需二次确认。确认后写入 routing_policies 并记录审计。',
      '确认变更政策',
      { type: 'warning', confirmButtonText: '确认变更', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  saving.value = true
  try {
    await upsertPolicy({
      scope: form.scope,
      scope_id: scopeId,
      high_threshold: form.high_threshold,
      manual_low: form.manual_low,
      manual_high: form.manual_high,
      max_resubmit: form.max_resubmit,
      max_answer_attempts: form.max_answer_attempts,
    })
    ElMessage.success('政策已更新并写入审计')
    await load()
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="toolbar"><h2>政策与阈值配置</h2></div>
    <el-alert
      type="warning"
      :closable="false"
      show-icon
      title="政策变更需二次确认并写审计；优先级 assignment > course > global。"
      class="mb"
    />

    <div class="grid">
      <el-card shadow="never">
        <template #header>新增/更新策略</template>
        <el-form label-width="120px">
          <el-form-item label="作用域">
            <el-select v-model="form.scope" style="width: 100%">
              <el-option v-for="s in scopeOptions" :key="s" :label="s" :value="s" />
            </el-select>
          </el-form-item>
          <el-form-item v-if="form.scope !== 'GLOBAL'" label="scope_id">
            <el-input v-model="form.scope_id" placeholder="课程或作业 ID" />
          </el-form-item>
          <el-form-item label="高置信阈值"><el-input-number v-model="form.high_threshold" :min="0" :max="200" /></el-form-item>
          <el-form-item label="人工下限"><el-input-number v-model="form.manual_low" :min="0" :max="200" /></el-form-item>
          <el-form-item label="人工上限"><el-input-number v-model="form.manual_high" :min="0" :max="200" /></el-form-item>
          <el-form-item label="最大重提交"><el-input-number v-model="form.max_resubmit" :min="1" :max="20" /></el-form-item>
          <el-form-item label="最大答题次数"><el-input-number v-model="form.max_answer_attempts" :min="1" :max="20" /></el-form-item>
        </el-form>
        <el-button type="primary" :loading="saving" @click="save">保存（二次确认）</el-button>
      </el-card>

      <el-card shadow="never">
        <template #header>现有策略</template>
        <StateBlock :loading="loading" :error="error" :empty="policies.length === 0" empty-text="暂无策略">
          <el-table :data="policies" size="small" border>
            <el-table-column prop="scope" label="作用域" width="110" />
            <el-table-column prop="scope_id" label="对象" />
            <el-table-column prop="high_threshold" label="高阈值" width="90" />
            <el-table-column prop="manual_low" label="人工下限" width="90" />
            <el-table-column prop="manual_high" label="人工上限" width="90" />
          </el-table>
        </StateBlock>
      </el-card>
    </div>
  </div>
</template>

<style scoped>
.toolbar {
  margin-bottom: 12px;
}

.mb {
  margin-bottom: 16px;
}

.grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

@media (max-width: 900px) {
  .grid {
    grid-template-columns: 1fr;
  }
}
</style>