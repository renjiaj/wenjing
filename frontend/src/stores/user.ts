import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { ElMessage } from 'element-plus'

import type { UserInfo } from '@/api/types'
import * as authApi from '@/api/auth'

export const useUserStore = defineStore('user', () => {
  const accessToken = ref(localStorage.getItem('access_token') || '')
  const refreshToken = ref(localStorage.getItem('refresh_token') || '')
  const user = ref<UserInfo | null>(null)

  const role = computed(() => user.value?.role ?? '')
  const isLoggedIn = computed(() => !!accessToken.value)
  const displayName = computed(() => user.value?.display_name || user.value?.username || '')

  function persistTokens(access: string, refresh: string): void {
    accessToken.value = access
    refreshToken.value = refresh
    localStorage.setItem('access_token', access)
    localStorage.setItem('refresh_token', refresh)
  }

  function clear(): void {
    accessToken.value = ''
    refreshToken.value = ''
    user.value = null
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
  }

  async function login(username: string, password: string): Promise<UserInfo> {
    const resp = await authApi.login(username, password)
    persistTokens(resp.data.access_token, resp.data.refresh_token)
    user.value = resp.data.user
    ElMessage.success('登录成功')
    return resp.data.user
  }

  async function fetchMe(): Promise<UserInfo> {
    const resp = await authApi.fetchMe()
    user.value = resp.data
    return resp.data
  }

  async function logout(): Promise<void> {
    try {
      if (refreshToken.value) {
        await authApi.logout(refreshToken.value)
      }
    } catch {
      // 登出接口失败也清理本地状态
    } finally {
      clear()
    }
  }

  return {
    accessToken,
    refreshToken,
    user,
    role,
    isLoggedIn,
    displayName,
    login,
    fetchMe,
    logout,
    clear,
    persistTokens,
  }
})