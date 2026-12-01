import axios, { type AxiosRequestConfig } from 'axios'
import { ElMessage } from 'element-plus'

// 统一 axios 实例：baseURL=/api/v1，自动带 access token，401 自动 refresh 并重放一次
const request = axios.create({
  baseURL: '/api/v1',
  timeout: 20000,
})

request.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

async function refreshAccessToken(): Promise<string> {
  const refreshToken = localStorage.getItem('refresh_token')
  if (!refreshToken) {
    throw new Error('缺少刷新令牌')
  }
  const resp = await axios.post('/api/v1/auth/refresh', { refresh_token: refreshToken })
  const data = resp.data.data
  localStorage.setItem('access_token', data.access_token)
  localStorage.setItem('refresh_token', data.refresh_token)
  return data.access_token
}

function redirectToLogin(): void {
  localStorage.removeItem('access_token')
  localStorage.removeItem('refresh_token')
  if (!window.location.pathname.startsWith('/login')) {
    window.location.href = '/login'
  }
}

request.interceptors.response.use(
  (resp) => {
    const body = resp.data
    if (body && typeof body.code === 'number' && body.code !== 0) {
      ElMessage.error(body.message || '请求失败')
      return Promise.reject(new Error(body.message || '请求失败'))
    }
    return body
  },
  async (error) => {
    const config = error.config as (AxiosRequestConfig & { _retry?: boolean }) | undefined
    const status = error.response?.status
    if (status === 401 && config && !config._retry) {
      config._retry = true
      try {
        const token = await refreshAccessToken()
        config.headers = config.headers || {}
        ;(config.headers as Record<string, string>).Authorization = `Bearer ${token}`
        return request(config)
      } catch (refreshError) {
        ElMessage.error('登录已过期，请重新登录')
        redirectToLogin()
        return Promise.reject(refreshError)
      }
    }
    if (status === 401) {
      redirectToLogin()
    }
    const message = error.response?.data?.message || error.message || '请求失败'
    ElMessage.error(message)
    return Promise.reject(error)
  },
)

export default request