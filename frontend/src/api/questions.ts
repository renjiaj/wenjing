import request from './request'
import type { ApiResponse } from './types'

export interface AnswerResult {
  answer_id: string
  question_id: string
  status: string
  attempt_no: number
  ai_score: number
  relevance: number
  copy_ratio: number
  reasons: string[]
  submission_status: string
}

export function submitAnswer(questionId: string, content: string) {
  return request.post<unknown, ApiResponse<AnswerResult>>(`/questions/${questionId}/answers`, {
    content,
  })
}