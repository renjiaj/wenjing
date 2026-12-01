<script setup lang="ts">
// 通用占位页组件逻辑
</script>

<template>
  <div class="placeholder-page">
    <el-result icon="info" title="治理与政策" sub-title="治理与政策配置将在后续阶段实现，本页为占位路由">
      <template #extra>
        <router-link to="/login">
          <el-button type="primary">返回登录</el-button>
        </router-link>
      </template>
    </el-result>
  </div>
</template>

<style scoped>
.placeholder-page {
  padding: 48px 16px;
}
</style>