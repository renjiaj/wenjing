import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'

import { useUserStore } from '@/stores/user'

const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/LoginView.vue'),
    meta: { public: true, title: '登录' },
  },
  {
    path: '/',
    component: () => import('@/components/AppLayout.vue'),
    meta: { requiresAuth: true },
    children: [
      { path: '', name: 'home', component: () => import('@/views/HomeRedirectView.vue') },
      {
        path: 'student/dashboard',
        name: 'student-dashboard',
        component: () => import('@/views/student/DashboardView.vue'),
        meta: { roles: ['student'], title: '学生工作台' },
      },
      {
        path: 'student/submit',
        name: 'student-submit',
        component: () => import('@/views/student/SubmitView.vue'),
        meta: { roles: ['student'], title: '提交作业' },
      },
      {
        path: 'student/result/:id',
        name: 'student-result',
        component: () => import('@/views/student/ResultView.vue'),
        meta: { roles: ['student', 'teacher', 'admin'], title: '检测结果' },
      },
      {
        path: 'student/answer/:id',
        name: 'student-answer',
        component: () => import('@/views/student/AnswerView.vue'),
        meta: { roles: ['student'], title: '理解题作答' },
      },
      {
        path: 'student/process/:id',
        name: 'student-process',
        component: () => import('@/views/student/ProcessTraceView.vue'),
        meta: { roles: ['student', 'teacher', 'admin'], title: '过程留痕' },
      },
      {
        path: 'student/appeal/:id',
        name: 'student-appeal',
        component: () => import('@/views/student/AppealView.vue'),
        meta: { roles: ['student'], title: '申诉' },
      },
      {
        path: 'teacher/review',
        name: 'teacher-review',
        component: () => import('@/views/teacher/ReviewQueueView.vue'),
        meta: { roles: ['teacher', 'admin'], title: '复核队列' },
      },
      {
        path: 'teacher/stats',
        name: 'teacher-stats',
        component: () => import('@/views/teacher/ClassStatsView.vue'),
        meta: { roles: ['teacher', 'admin'], title: '班级统计' },
      },
      {
        path: 'teacher/courses',
        name: 'teacher-courses',
        component: () => import('@/views/teacher/CourseManageView.vue'),
        meta: { roles: ['teacher', 'admin'], title: '课程管理' },
      },
      {
        path: 'teacher/design',
        name: 'teacher-design',
        component: () => import('@/views/teacher/DesignAssistantView.vue'),
        meta: { roles: ['teacher', 'admin'], title: '作业设计助手' },
      },
      {
        path: 'teacher/policy',
        name: 'teacher-policy',
        component: () => import('@/views/admin/PolicyView.vue'),
        meta: { roles: ['teacher', 'admin'], title: '阈值配置' },
      },
      {
        path: 'admin/users',
        name: 'admin-users',
        component: () => import('@/views/admin/UserManageView.vue'),
        meta: { roles: ['admin'], title: '用户管理' },
      },
      {
        path: 'admin/audit',
        name: 'admin-audit',
        component: () => import('@/views/admin/AuditLogView.vue'),
        meta: { roles: ['admin'], title: '审计日志' },
      },
      {
        path: 'admin/policy',
        name: 'admin-policy',
        component: () => import('@/views/admin/PolicyView.vue'),
        meta: { roles: ['admin'], title: '政策配置' },
      },
      {
        path: 'admin/risk',
        name: 'admin-risk',
        component: () => import('@/views/admin/RiskTrendView.vue'),
        meta: { roles: ['admin'], title: '风险趋势' },
      },
      {
        path: 'admin/explain/:id',
        name: 'admin-explain',
        component: () => import('@/views/admin/ExplainabilityView.vue'),
        meta: { roles: ['admin'], title: '可解释报告' },
      },
      {
        path: 'admin/calibration',
        name: 'admin-calibration',
        component: () => import('@/views/admin/CalibrationView.vue'),
        meta: { roles: ['admin'], title: '校准建议' },
      },
      {
        path: 'admin/system',
        name: 'admin-system',
        component: () => import('@/views/admin/SystemConfigView.vue'),
        meta: { roles: ['admin'], title: '系统配置' },
      },
    ],
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'notfound',
    component: () => import('@/views/NotFoundView.vue'),
    meta: { public: true, title: '页面不存在' },
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach(async (to) => {
  if (to.meta.public) {
    return true
  }
  const token = localStorage.getItem('access_token')
  if (!token) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  const store = useUserStore()
  if (!store.user) {
    try {
      await store.fetchMe()
    } catch {
      store.clear()
      return { name: 'login', query: { redirect: to.fullPath } }
    }
  }
  const roles = to.meta.roles as string[] | undefined
  if (roles && store.user && !roles.includes(store.user.role)) {
    return { name: 'home' }
  }
  return true
})

export default router