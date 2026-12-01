import request from './request'
import type { ApiResponse } from './types'

export function createProcessEvent(payload: {
  submission_id: string
  event_type: string
  payload: string
  client_meta?: Record<string, unknown>
}) {
  return request.post<unknown, ApiResponse<{ event_id: string; event_type: string }>>(
    '/process/events',
    payload,
  )
}

export function createAiUsageLog(payload: {
  submission_id: string
  prompt: string
  response: string
  verification?: string
  tool_name?: string
}) {
  return request.post<unknown, ApiResponse<{ log_id: string }>>('/ai-usage-logs', payload)
}

export function createArtifact(payload: {
  submission_id: string
  artifact_type: string
  filename?: string
  content: string
}) {
  return request.post<unknown, ApiResponse<{ artifact_id: string }>>('/process/artifacts', payload)
}