import request from './request'
import type { ApiResponse, RiskTrendItem } from './types'

export interface StatsOverview {
  total_submissions: number
  article_passed: number
  article_rejected: number
  completed: number
  manual_review: number
  pass_rate: number
  avg_final_score: number
  rejection_distribution: Record<string, number>
}

export function getOverview() {
  return request.get<unknown, ApiResponse<StatsOverview>>('/stats/overview')
}

export function getRiskTrends() {
  return request.get<
    unknown,
    ApiResponse<{ group_by: string; distribution: RiskTrendItem[]; note: string }>
  >('/stats/risk-trends')
}