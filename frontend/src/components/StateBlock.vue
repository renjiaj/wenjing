<script setup lang="ts">
defineProps<{
  loading?: boolean
  error?: string
  empty?: boolean
  emptyText?: string
}>()
</script>

<template>
  <div v-if="loading" class="state-block">
    <el-skeleton :rows="4" animated />
  </div>
  <div v-else-if="error" class="state-block">
    <el-alert :title="error" type="error" :closable="false" show-icon />
  </div>
  <div v-else-if="empty" class="state-block">
    <el-empty :description="emptyText || '暂无数据'" />
  </div>
  <slot v-else />
</template>

<style scoped>
.state-block {
  padding: 16px 0;
}
</style>