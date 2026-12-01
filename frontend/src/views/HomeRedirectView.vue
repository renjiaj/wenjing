<script setup lang="ts">
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'

import { useUserStore } from '@/stores/user'

const router = useRouter()
const userStore = useUserStore()

const homeMap: Record<string, string> = {
  student: '/student/dashboard',
  teacher: '/teacher/review',
  admin: '/admin/users',
}

onMounted(async () => {
  if (!userStore.user) {
    try {
      await userStore.fetchMe()
    } catch {
      router.replace('/login')
      return
    }
  }
  const target = homeMap[userStore.role] || '/login'
  router.replace(target)
})
</script>

<template>
  <el-skeleton :rows="5" animated />
</template>