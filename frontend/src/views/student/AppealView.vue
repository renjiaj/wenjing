<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

import StateBlock from '@/components/StateBlock.vue'
import { createAppeal, getAppealEvidence } from '@/api/appeals'

const route = useRoute()
const router = useRouter()
const submissionId = computed(() => String(route.params.id || ''))

const form = reactive({ reason: '' })
const loading = ref(false)
const appealId = ref('')
const status = ref('')
const snapshot = ref<Record<string, unknown> | null>(null)
const immutable = ref(true)
const error = ref('')

async function submit(): Promise<void> {
  if (!form.reason.trim()) {
    ElMessage.warning('请填写申诉理由')
    return
  }
  loading.value = true
  error.value = ''
  try {
    const resp = await createAppeal(submissionId.value, form.reason)
    appealId.value = resp.data.appeal_id
    status.value = resp.data.status
    ElMessage.success('申诉已提交（证据快照已固化）')
    await loadSnapshot()
  } catch (err) {
    error.value = (err as Error).message || '提交申诉失败'
  } finally {
    loading.value = false
  }
}

async function loadSnapshot(): Promise<void> {
  if (!appealId.value) return
  const resp = await getAppealEvidence(appealId.value)
  snapshot.value = resp.data.snapshot
  immutable.value = resp.data.immutable
}

</script>

<template>
  <div>
    <div class="toolbar">
      <h2>申诉</h2>
      <el-button text @click="router.back()">返回</el-button>
    </div>

    <el-card shadow="never" class="mb">
      <template #header>填写申诉理由</template>
      <el-input v-model="form.reason" type="textarea" :rows="4" placeholder="请说明申诉理由（加密保存）" />
      <el-button type="primary" :loading="loading" class="mt8" @click="submit">提交申诉</el-button>
      <p v-if="appealId" class="muted">申诉单号：{{ appealId }} · 状态：{{ status }}</p>
    </el-card>

    <StateBlock :loading="loading" :error="error" :empty="!snapshot" empty-text="提交申诉后展示只读证据快照">
      <el-card v-if="snapshot" shadow="never">
        <template #header>
          <div class="snap-head">
            <span>证据快照（只读，不可编辑）</span>
            <el-tag :type="immutable ? 'success' : 'danger'">{{ immutable ? '不可变' : '可变' }}</el-tag>
          </div>
        </template>
        <pre class="snapshot">{{ JSON.stringify(snapshot, null, 2) }}</pre>
      </el-card>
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
  margin-bottom: 16px;
}

.mt8 {
  margin-top: 8px;
}

.muted {
  color: #94a3b8;
  font-size: 13px;
}

.snap-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.snapshot {
  max-height: 460px;
  overflow: auto;
  background: #0f172a;
  color: #e2e8f0;
  padding: 16px;
  border-radius: 6px;
  font-size: 12px;
}
</style>