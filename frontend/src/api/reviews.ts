import request from './request'
import type { ApiResponse, ReviewQueueItem } from './types'

export function getReviewQueue(params?: { route_tier?: string; sort?: string }) {
  return request.get<unknown, ApiResponse<ReviewQueueItem[]>>('/reviews/queue', { params })
}

export function createReview(submissionId: string) {
  return request.post<
    unknown,
    ApiResponse<{ review_id: string; submission_id: string; route_tier: string }>
  >('/reviews', { submission_id: submissionId })
}

export function decideReview(reviewId: string, decision: string, comment?: string) {
  return request.post<
    unknown,
    ApiResponse<{ review_id: string; decision: string; status: string; submission_status: string }>
  >(`/reviews/${reviewId}/decide`, { decision, comment })
}