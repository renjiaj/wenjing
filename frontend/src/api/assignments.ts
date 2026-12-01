import request from './request'
import type { ApiResponse, Assignment } from './types'

export function listAssignments(params?: { course_id?: string }) {
  return request.get<unknown, ApiResponse<Assignment[]>>('/assignments', { params })
}

export function createAssignment(payload: {
  course_id: string
  title: string
  description?: string
}) {
  return request.post<unknown, ApiResponse<Assignment>>('/assignments', payload)
}

export function updateAssignment(id: string, payload: Partial<Assignment>) {
  return request.put<unknown, ApiResponse<Assignment>>(`/assignments/${id}`, payload)
}

export function deleteAssignment(id: string) {
  return request.delete<unknown, ApiResponse<null>>(`/assignments/${id}`)
}

export function getDesignSuggestions(id: string) {
  return request.get<
    unknown,
    ApiResponse<{ assignment_title: string; tips: string[]; note: string }>
  >(`/assignments/${id}/design-suggestions`)
}

export function generateTemplates(id: string) {
  return request.post<unknown, ApiResponse<{ markdown: string; note: string }>>(
    `/assignments/${id}/templates`,
  )
}