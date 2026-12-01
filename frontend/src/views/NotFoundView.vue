<script setup lang="ts">
// 404 页面
</script>

<template>
  <div class="notfound-page">
    <el-result icon="warning" title="404" sub-title="页面不存在或已被移除">
      <template #extra>
        <router-link to="/login">
          <el-button type="primary">返回登录</el-button>
        </router-link>
      </template>
    </el-result>
  </div>
</template>

<style scoped>
.notfound-page {
  padding: 64px 16px;
}
</style>