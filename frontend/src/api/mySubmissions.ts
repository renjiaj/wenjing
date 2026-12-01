import request from './request'
import type { ApiResponse } from './types'

export interface MySubmissionItem {
  id: string
  assignment_id: string
  assignment_title: string
  course_name: string
  version: number
  status: string
  word_count: number
  final_score: number | null
  route_tier: string | null
  risk_level: string | null
  created_at: string | null
}

export function listMySubmissions() {
  return request.get<unknown, ApiResponse<MySubmissionItem[]>>('/submissions')
}