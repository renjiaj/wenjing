import request from './request'
import type {
  ApiResponse,
  Detection,
  EvidencePack,
  ProcessTimelineItem,
  Question,
  Submission,
} from './types'

export interface SubmissionDetail {
  submission: Submission
  detection: Detection | null
  evidence_summary: EvidencePack | null
  versions: Array<{ version: number; status: string }>
}

export function uploadSubmission(assignmentId: string, file: File) {
  const form = new FormData()
  form.append('assignment_id', assignmentId)
  form.append('file', file)
  return request.post<unknown, ApiResponse<{ submission: Submission; detection?: Detection }>>(
    '/submissions',
    form,
  )
}

export function resubmitSubmission(submissionId: string, file: File) {
  const form = new FormData()
  form.append('file', file)
  return request.post<unknown, ApiResponse<{ submission: Submission }>>(
    `/submissions/${submissionId}/resubmit`,
    form,
  )
}

export function getSubmission(id: string) {
  return request.get<unknown, ApiResponse<SubmissionDetail>>(`/submissions/${id}`)
}

export function getTrend(id: string) {
  return request.get<
    unknown,
    ApiResponse<{ submission_id: string; points: Array<{ version: number; final_score: number | null; status: string }> }>
  >(`/submissions/${id}/trend`)
}

export function generateQuestions(id: string) {
  return request.post<unknown, ApiResponse<Question[]>>(`/submissions/${id}/questions/generate`)
}

export function getEvidence(id: string) {
  return request.get<unknown, ApiResponse<EvidencePack>>(`/submissions/${id}/evidence`)
}

export function exportEvidence(id: string, format: 'json' | 'md') {
  return request.get<unknown, ApiResponse<{ format: string; snapshot?: unknown; markdown?: string }>>(
    `/submissions/${id}/evidence/export`,
    { params: { format } },
  )
}

export function getProcess(id: string) {
  return request.get<
    unknown,
    ApiResponse<{ submission_id: string; timeline: ProcessTimelineItem[]; summary: Record<string, unknown> }>
  >(`/submissions/${id}/process`)
}