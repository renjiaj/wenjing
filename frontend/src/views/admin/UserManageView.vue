<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'

import StateBlock from '@/components/StateBlock.vue'
import { listUsers, setUserStatus } from '@/api/admin'
import type { UserInfo } from '@/api/types'

const loading = ref(false)
const error = ref('')
const users = ref<UserInfo[]>([])

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const resp = await listUsers()
    users.value = resp.data
  } catch (err) {
    error.value = (err as Error).message || '加载用户失败'
  } finally {
    loading.value = false
  }
}

async function toggle(item: UserInfo): Promise<void> {
  await setUserStatus(item.id, !item.is_active)
  ElMessage.success('用户状态已更新（已写审计）')
  await load()
}

onMounted(load)
</script>

<template>
  <div>
    <div class="toolbar"><h2>用户管理</h2></div>
    <StateBlock :loading="loading" :error="error" :empty="users.length === 0" empty-text="暂无用户">
      <el-table :data="users" border>
        <el-table-column prop="username" label="用户名" width="180" />
        <el-table-column prop="display_name" label="显示名" />
        <el-table-column prop="role" label="角色" width="110" />
        <el-table-column prop="email" label="邮箱" />
        <el-table-column label="启用" width="120">
          <template #default="{ row }">
            <el-switch :model-value="row.is_active" @change="toggle(row)" />
          </template>
        </el-table-column>
        <el-table-column label="首次改密" width="110">
          <template #default="{ row }">{{ row.must_change_password ? '是' : '否' }}</template>
        </el-table-column>
      </el-table>
    </StateBlock>
  </div>
</template>

<style scoped>
.toolbar {
  margin-bottom: 12px;
}
</style>