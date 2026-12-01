import request from './request'
import type { ApiResponse, AuditLogItem, PolicyItem, UserInfo } from './types'

export function listUsers() {
  return request.get<unknown, ApiResponse<UserInfo[]>>('/admin/users')
}

export function setUserStatus(id: string, isActive: boolean) {
  return request.put<unknown, ApiResponse<{ id: string; is_active: boolean }>>(
    `/admin/users/${id}/status`,
    { is_active: isActive },
  )
}

export function listAuditLogs(limit = 50) {
  return request.get<unknown, ApiResponse<AuditLogItem[]>>('/admin/audit/logs', {
    params: { limit },
  })
}

export function verifyAuditChain() {
  return request.get<
    unknown,
    ApiResponse<{ valid: boolean; count: number; broken_at: number | null }>
  >('/admin/audit/verify')
}

export function listPolicies() {
  return request.get<unknown, ApiResponse<PolicyItem[]>>('/admin/policies')
}

export function upsertPolicy(payload: Partial<PolicyItem> & { scope: string; scope_id?: string | null }) {
  return request.put<unknown, ApiResponse<PolicyItem>>('/admin/policies', payload)
}

export function getExplainability(submissionId: string, format: 'json' | 'md' = 'json') {
  return request.get<
    unknown,
    ApiResponse<Record<string, unknown> & { markdown?: string }>
  >(`/admin/explainability/${submissionId}`, { params: { format } })
}

export function getCalibration() {
  return request.get<
    unknown,
    ApiResponse<{
      current_high_threshold: number
      reject_rate: number
      manual_rate: number
      suggestions: string[]
      applied: boolean
      note: string
    }>
  >('/admin/calibration')
}