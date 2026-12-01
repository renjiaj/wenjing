import request from './request'
import type { ApiResponse } from './types'

export function createAppeal(submissionId: string, reason: string) {
  return request.post<unknown, ApiResponse<{ appeal_id: string; status: string }>>('/appeals', {
    submission_id: submissionId,
    reason,
  })
}

export function getAppealEvidence(appealId: string) {
  return request.get<
    unknown,
    ApiResponse<{ appeal_id: string; status: string; snapshot: Record<string, unknown>; immutable: boolean }>
  >(`/appeals/${appealId}/evidence`)
}