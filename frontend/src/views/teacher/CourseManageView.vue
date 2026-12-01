<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'

import StateBlock from '@/components/StateBlock.vue'
import { createCourse, listCourses } from '@/api/courses'
import { createAssignment, deleteAssignment, listAssignments } from '@/api/assignments'
import type { Assignment, Course } from '@/api/types'

const loading = ref(false)
const error = ref('')
const courses = ref<Course[]>([])
const assignments = ref<Assignment[]>([])
const selectedCourse = ref('')

const courseDialog = ref(false)
const courseForm = reactive({ name: '', code: '', description: '' })
const assignmentDialog = ref(false)
const assignmentForm = reactive({ title: '', description: '' })

async function loadCourses(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const resp = await listCourses()
    courses.value = resp.data
    if (resp.data.length && !selectedCourse.value) {
      selectedCourse.value = resp.data[0].id
    }
    if (selectedCourse.value) {
      await loadAssignments(selectedCourse.value)
    }
  } catch (err) {
    error.value = (err as Error).message || '加载课程失败'
  } finally {
    loading.value = false
  }
}

async function loadAssignments(courseId: string): Promise<void> {
  const resp = await listAssignments({ course_id: courseId })
  assignments.value = resp.data
}

async function onCourseChange(): Promise<void> {
  if (selectedCourse.value) {
    await loadAssignments(selectedCourse.value)
  }
}

async function submitCourse(): Promise<void> {
  if (!courseForm.name.trim()) {
    ElMessage.warning('请输入课程名称')
    return
  }
  await createCourse({ name: courseForm.name, code: courseForm.code, description: courseForm.description })
  ElMessage.success('课程已创建')
  courseDialog.value = false
  courseForm.name = ''
  courseForm.code = ''
  courseForm.description = ''
  await loadCourses()
}

async function submitAssignment(): Promise<void> {
  if (!selectedCourse.value) {
    ElMessage.warning('请先选择课程')
    return
  }
  if (!assignmentForm.title.trim()) {
    ElMessage.warning('请输入作业标题')
    return
  }
  await createAssignment({
    course_id: selectedCourse.value,
    title: assignmentForm.title,
    description: assignmentForm.description,
  })
  ElMessage.success('作业已创建')
  assignmentDialog.value = false
  assignmentForm.title = ''
  assignmentForm.description = ''
  await loadAssignments(selectedCourse.value)
}

async function removeAssignment(item: Assignment): Promise<void> {
  await deleteAssignment(item.id)
  ElMessage.success('作业已删除')
  if (selectedCourse.value) {
    await loadAssignments(selectedCourse.value)
  }
}

onMounted(loadCourses)
</script>

<template>
  <div>
    <div class="toolbar">
      <h2>课程与作业管理</h2>
      <div>
        <el-button type="primary" @click="courseDialog = true">新建课程</el-button>
        <el-button @click="assignmentDialog = true">新建作业</el-button>
      </div>
    </div>

    <StateBlock :loading="loading" :error="error" :empty="courses.length === 0" empty-text="暂无课程">
      <el-card shadow="never" class="mb">
        <template #header>我的课程</template>
        <el-select v-model="selectedCourse" style="width: 320px" @change="onCourseChange">
          <el-option v-for="c in courses" :key="c.id" :label="`${c.name}（${c.code || '无代码'}）`" :value="c.id" />
        </el-select>
      </el-card>

      <el-card shadow="never">
        <template #header>作业列表</template>
        <el-table :data="assignments" border>
          <el-table-column prop="title" label="作业标题" />
          <el-table-column prop="description" label="说明" />
          <el-table-column prop="is_active" label="启用" width="90" />
          <el-table-column label="操作" width="120">
            <template #default="{ row }">
              <el-button size="small" type="danger" @click="removeAssignment(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-card>
    </StateBlock>

    <el-dialog v-model="courseDialog" title="新建课程" width="420px">
      <el-form label-width="80px">
        <el-form-item label="名称"><el-input v-model="courseForm.name" /></el-form-item>
        <el-form-item label="代码"><el-input v-model="courseForm.code" /></el-form-item>
        <el-form-item label="说明"><el-input v-model="courseForm.description" type="textarea" :rows="2" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="courseDialog = false">取消</el-button>
        <el-button type="primary" @click="submitCourse">创建</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="assignmentDialog" title="新建作业" width="420px">
      <el-form label-width="80px">
        <el-form-item label="标题"><el-input v-model="assignmentForm.title" /></el-form-item>
        <el-form-item label="说明"><el-input v-model="assignmentForm.description" type="textarea" :rows="2" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="assignmentDialog = false">取消</el-button>
        <el-button type="primary" @click="submitAssignment">创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
  flex-wrap: wrap;
  gap: 8px;
}

.mb {
  margin-bottom: 16px;
}
</style>