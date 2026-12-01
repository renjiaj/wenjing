import request from './request'
import type { ApiResponse, TokenResponse, UserInfo } from './types'

export function login(username: string, password: string) {
  return request.post<unknown, ApiResponse<TokenResponse>>('/auth/login', { username, password })
}

export function register(payload: {
  username: string
  password: string
  display_name?: string
  email?: string
}) {
  return request.post<unknown, ApiResponse<UserInfo>>('/auth/register', payload)
}

export function fetchMe() {
  return request.get<unknown, ApiResponse<UserInfo>>('/auth/me')
}

export function logout(refreshToken: string) {
  return request.post<unknown, ApiResponse<null>>('/auth/logout', { refresh_token: refreshToken })
}