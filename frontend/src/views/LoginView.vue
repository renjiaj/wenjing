<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

import { register } from '@/api/auth'
import { useUserStore } from '@/stores/user'

const tab = ref<'login' | 'register'>('login')
const loading = ref(false)
const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const loginForm = reactive({ username: '', password: '' })
const regForm = reactive({ username: '', password: '', display_name: '' })

const homeMap: Record<string, string> = {
  student: '/student/dashboard',
  teacher: '/teacher/review',
  admin: '/admin/users',
}

async function doLogin(): Promise<void> {
  if (!loginForm.username || !loginForm.password) {
    ElMessage.warning('请输入用户名和密码')
    return
  }
  loading.value = true
  try {
    const user = await userStore.login(loginForm.username, loginForm.password)
    const redirect = route.query.redirect as string | undefined
    router.replace(redirect || homeMap[user.role] || '/')
  } finally {
    loading.value = false
  }
}

async function doRegister(): Promise<void> {
  loading.value = true
  try {
    await register({
      username: regForm.username,
      password: regForm.password,
      display_name: regForm.display_name || undefined,
    })
    ElMessage.success('注册成功，请登录')
    loginForm.username = regForm.username
    loginForm.password = ''
    tab.value = 'login'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <div class="login-intro">
      <h1>文镜 WenJing</h1>
      <p>面向高校作业的 AI 写作合规检测与循环复核平台</p>
      <ul>
        <li>三档复核路由：高置信可疑 / 需人工复核 / 证据不足弃权</li>
        <li>分层证据包：片段定位、特征归因、相似来源线索</li>
        <li>检测结果为参考分，非事实认定，不直接用于惩罚</li>
      </ul>
    </div>

    <el-card class="login-card" shadow="always">
      <el-tabs v-model="tab">
        <el-tab-pane label="登录" name="login">
          <el-form label-width="72px" @submit.prevent="doLogin">
            <el-form-item label="用户名">
              <el-input v-model="loginForm.username" placeholder="请输入用户名" />
            </el-form-item>
            <el-form-item label="密码">
              <el-input
                v-model="loginForm.password"
                type="password"
                show-password
                placeholder="请输入密码"
              />
            </el-form-item>
            <el-button type="primary" :loading="loading" style="width: 100%" @click="doLogin">
              登录
            </el-button>
          </el-form>
        </el-tab-pane>
        <el-tab-pane label="注册" name="register">
          <el-form label-width="72px" @submit.prevent="doRegister">
            <el-form-item label="用户名">
              <el-input v-model="regForm.username" placeholder="至少 3 位" />
            </el-form-item>
            <el-form-item label="显示名">
              <el-input v-model="regForm.display_name" placeholder="可选" />
            </el-form-item>
            <el-form-item label="密码">
              <el-input
                v-model="regForm.password"
                type="password"
                show-password
                placeholder="至少 8 位，含字母与数字"
              />
            </el-form-item>
            <el-button type="primary" :loading="loading" style="width: 100%" @click="doRegister">
              注册
            </el-button>
          </el-form>
        </el-tab-pane>
      </el-tabs>
      <p class="login-tip">测试账号：teacher_demo / Student123!（学生）</p>
    </el-card>
  </div>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 48px;
  padding: 24px;
  background: linear-gradient(135deg, #eef2ff 0%, #f8fafc 100%);
  flex-wrap: wrap;
}

.login-intro {
  max-width: 420px;
}

.login-intro h1 {
  margin: 0;
  font-size: 28px;
  color: #1e3a8a;
}

.login-intro p {
  color: #475569;
}

.login-intro ul {
  color: #475569;
  font-size: 14px;
  line-height: 1.9;
}

.login-card {
  width: 420px;
}

.login-tip {
  margin: 12px 0 0;
  font-size: 12px;
  color: #94a3b8;
}

@media (max-width: 768px) {
  .login-card {
    width: 100%;
  }
  .login-intro {
    text-align: center;
  }
}
</style>