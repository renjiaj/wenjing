import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import type { Assignment } from '@/api/types'
import { listAssignments } from '@/api/assignments'

export const useAssignmentStore = defineStore('assignment', () => {
  const items = ref<Assignment[]>([])
  const loading = ref(false)
  const error = ref('')
  const currentId = ref('')

  const current = computed(() => items.value.find((item) => item.id === currentId.value) ?? null)

  async function load(courseId?: string): Promise<void> {
    loading.value = true
    error.value = ''
    try {
      const resp = await listAssignments(courseId ? { course_id: courseId } : undefined)
      items.value = resp.data
    } catch (err) {
      error.value = (err as Error).message || '加载作业失败'
    } finally {
      loading.value = false
    }
  }

  function select(id: string): void {
    currentId.value = id
  }

  return { items, loading, error, currentId, current, load, select }
})