import request from './request'
import type { ApiResponse } from './types'

export interface HealthInfo {
  status: string
  version: string
  llm_mode: string
}

export function getHealth() {
  return request.get<unknown, ApiResponse<HealthInfo>>('/healthz')
}