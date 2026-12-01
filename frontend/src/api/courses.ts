import request from './request'
import type { ApiResponse, Course } from './types'

export function listCourses() {
  return request.get<unknown, ApiResponse<Course[]>>('/courses')
}

export function createCourse(payload: { name: string; code?: string; description?: string }) {
  return request.post<unknown, ApiResponse<Course>>('/courses', payload)
}

export function updateCourse(id: string, payload: Partial<Course>) {
  return request.put<unknown, ApiResponse<Course>>(`/courses/${id}`, payload)
}

export function deleteCourse(id: string) {
  return request.delete<unknown, ApiResponse<null>>(`/courses/${id}`)
}