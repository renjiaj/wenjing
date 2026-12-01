<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useUserStore } from '@/stores/user'

interface MenuItem {
  index: string
  label: string
}

const userStore = useUserStore()
const router = useRouter()
const route = useRoute()
const drawer = ref(false)

const roleLabel = computed(() => {
  const map: Record<string, string> = { student: '学生', teacher: '教师', admin: '管理员' }
  return map[userStore.role] || '访客'
})

const menus = computed<MenuItem[]>(() => {
  if (userStore.role === 'student') {
    return [
      { index: '/student/dashboard', label: '工作台' },
      { index: '/student/submit', label: '提交作业' },
    ]
  }
  if (userStore.role === 'teacher') {
    return [
      { index: '/teacher/review', label: '复核队列' },
      { index: '/teacher/stats', label: '班级统计' },
      { index: '/teacher/courses', label: '课程作业' },
      { index: '/teacher/design', label: '设计助手' },
      { index: '/teacher/policy', label: '阈值配置' },
    ]
  }
  return [
    { index: '/admin/users', label: '用户管理' },
    { index: '/admin/policy', label: '政策配置' },
    { index: '/admin/risk', label: '风险趋势' },
    { index: '/admin/calibration', label: '校准建议' },
    { index: '/admin/audit', label: '审计日志' },
    { index: '/admin/system', label: '系统配置' },
  ]
})

const activeMenu = computed(() => route.path)

function go(index: string): void {
  drawer.value = false
  router.push(index)
}

async function handleLogout(): Promise<void> {
  await userStore.logout()
  router.replace('/login')
}
</script>

<template>
  <el-container class="app-shell">
    <el-aside class="sidebar" width="220px">
      <div class="brand">文镜 WenJing</div>
      <el-menu :default-active="activeMenu" class="side-menu" @select="go">
        <el-menu-item v-for="item in menus" :key="item.index" :index="item.index">
          {{ item.label }}
        </el-menu-item>
      </el-menu>
      <div class="disclaimer">检测结果为参考分，非事实认定</div>
    </el-aside>

    <el-container>
      <el-header class="app-header">
        <el-button class="menu-toggle" text @click="drawer = true">菜单</el-button>
        <span class="header-title">AI 写作合规检测与循环复核平台</span>
        <div class="spacer" />
        <el-tag type="info" effect="plain">{{ roleLabel }}</el-tag>
        <el-dropdown trigger="click">
          <span class="user-name">{{ userStore.displayName }}</span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item @click="handleLogout">退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </el-header>
      <el-main class="app-main">
        <router-view />
      </el-main>
    </el-container>

    <el-drawer v-model="drawer" direction="ltr" size="240px" title="导航菜单">
      <el-menu :default-active="activeMenu" @select="go">
        <el-menu-item v-for="item in menus" :key="item.index" :index="item.index">
          {{ item.label }}
        </el-menu-item>
      </el-menu>
    </el-drawer>
  </el-container>
</template>

<style scoped>
.app-shell {
  min-height: 100vh;
}

.sidebar {
  background: #1e293b;
  color: #e2e8f0;
  display: flex;
  flex-direction: column;
}

.brand {
  height: 60px;
  display: flex;
  align-items: center;
  padding: 0 20px;
  font-size: 18px;
  font-weight: 700;
  color: #f8fafc;
  border-bottom: 1px solid #334155;
}

.side-menu {
  flex: 1;
  border-right: none;
  background: transparent;
  --el-menu-bg-color: transparent;
  --el-menu-text-color: #cbd5e1;
  --el-menu-active-color: #93c5fd;
  --el-menu-hover-bg-color: #334155;
}

.disclaimer {
  padding: 12px 16px;
  font-size: 12px;
  color: #94a3b8;
  border-top: 1px solid #334155;
}

.app-header {
  display: flex;
  align-items: center;
  gap: 12px;
  background: #ffffff;
  border-bottom: 1px solid #e5e7eb;
}

.header-title {
  font-weight: 600;
  color: #1f2937;
}

.spacer {
  flex: 1;
}

.user-name {
  cursor: pointer;
  color: #2563eb;
}

.menu-toggle {
  display: none;
}

.app-main {
  background: #f5f7fa;
  padding: 20px;
}

@media (max-width: 768px) {
  .sidebar {
    display: none;
  }
  .menu-toggle {
    display: inline-flex;
  }
  .header-title {
    font-size: 14px;
  }
  .app-main {
    padding: 12px;
  }
}
</style>