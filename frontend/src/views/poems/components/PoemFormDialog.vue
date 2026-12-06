<template>
  <el-dialog
    :model-value="modelValue"
    :title="isEdit ? '编辑诗词' : '新增诗词'"
    width="640px"
    :close-on-click-modal="false"
    @update:model-value="close"
    @closed="resetForm"
  >
    <el-form ref="formRef" :model="form" :rules="rules" label-width="90px">
      <el-form-item label="标题" prop="title">
        <el-input v-model="form.title" maxlength="200" show-word-limit placeholder="如：静夜思" />
      </el-form-item>

      <el-form-item label="诗人" prop="poet">
        <el-select v-model="form.poet" placeholder="选择诗人（可留空）" filterable clearable>
          <el-option
            v-for="poet in poets"
            :key="poet.id"
            :label="`${poet.name}（${poet.dynasty}）`"
            :value="poet.id"
          />
        </el-select>
      </el-form-item>

      <el-form-item label="朝代" prop="dynasty">
        <el-select v-model="form.dynasty" placeholder="选择朝代" clearable>
          <el-option v-for="item in dynasties" :key="item" :label="item" :value="item" />
        </el-select>
      </el-form-item>

      <el-form-item label="正文" prop="content">
        <el-input
          v-model="form.content"
          type="textarea"
          :rows="5"
          placeholder="按原诗分行书写，首行会显示在列表卡片上"
        />
      </el-form-item>

      <el-form-item label="译文" prop="translation">
        <el-input v-model="form.translation" type="textarea" :rows="3" placeholder="现代汉语译文（选填）" />
      </el-form-item>

      <el-form-item label="赏析" prop="appreciation">
        <el-input v-model="form.appreciation" type="textarea" :rows="3" placeholder="简短赏析（选填）" />
      </el-form-item>

      <el-form-item label="标签" prop="tags">
        <el-select
          v-model="form.tags"
          multiple
          filterable
          allow-create
          default-first-option
          placeholder="如：思乡、五言绝句"
        >
          <el-option v-for="tag in tagOptions" :key="tag" :label="tag" :value="tag" />
        </el-select>
      </el-form-item>
    </el-form>

    <template #footer>
      <el-button @click="close(false)">取消</el-button>
      <el-button type="primary" :loading="saving" @click="submitForm">
        {{ isEdit ? '保存修改' : '创建' }}
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup>
/**
 * M2 诗词库 —— 新增 / 编辑诗词弹窗（接口 #5 / #6）
 * 负责人：yefan123123
 *
 * 修复 A2：正文数据由父组件在打开前查好（openEdit 里 await fetchPoemDetail），
 * 详情查不到就不打开这个弹窗，不会再出现「表单里正文是空的、一保存把正文覆盖成空」。
 */
import { computed, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { createPoem, updatePoem, DYNASTY_OPTIONS } from '@/api/poems'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  /** 'create' | 'edit' */
  mode: { type: String, default: 'create' },
  /** 编辑时的完整诗词（含 content / translation / appreciation） */
  initial: { type: Object, default: null },
  poets: { type: Array, default: () => [] },
  tagOptions: { type: Array, default: () => [] },
})

const emit = defineEmits(['update:modelValue', 'saved'])

const formRef = ref(null)
const saving = ref(false)
const dynasties = DYNASTY_OPTIONS

const isEdit = computed(() => props.mode === 'edit')

const form = reactive({
  id: null,
  title: '',
  poet: null,
  dynasty: '',
  content: '',
  translation: '',
  appreciation: '',
  tags: [],
})

const rules = {
  title: [{ required: true, message: '请输入诗词标题', trigger: 'blur' }],
  content: [{ required: true, message: '请输入诗词正文', trigger: 'blur' }],
}

/** 把传入的诗词铺到表单里 */
function fillForm(source) {
  const data = source || {}
  form.id = data.id ?? null
  form.title = data.title ?? ''
  form.poet = data.poet ?? null
  form.dynasty = data.dynasty ?? ''
  form.content = data.content ?? ''
  form.translation = data.translation ?? ''
  form.appreciation = data.appreciation ?? ''
  form.tags = Array.isArray(data.tags) ? [...data.tags] : []
}

function resetForm() {
  fillForm(null)
  formRef.value?.clearValidate?.()
}

// 每次打开时按 mode / initial 重新铺表单
watch(
  () => [props.modelValue, props.mode, props.initial],
  () => {
    if (props.modelValue) fillForm(props.initial)
  },
  { immediate: true },
)

function close(visible = false) {
  emit('update:modelValue', visible === true)
}

async function submitForm() {
  if (!formRef.value) return
  try {
    await formRef.value.validate()
  } catch {
    return
  }

  const payload = {
    title: form.title,
    poet: form.poet || null,
    dynasty: form.dynasty || '',
    content: form.content,
    translation: form.translation,
    appreciation: form.appreciation,
    tags: form.tags,
  }

  saving.value = true
  try {
    if (isEdit.value && form.id != null) {
      await updatePoem(form.id, payload)
      ElMessage.success('诗词已更新')
    } else {
      await createPoem(payload)
      ElMessage.success('诗词已创建')
    }
    close(false)
    emit('saved')
  } catch {
    // 失败提示由 request.js 拦截器统一弹出，这里只结束 loading
  } finally {
    saving.value = false
  }
}
</script>

<style scoped lang="scss">
:deep(.el-select) {
  width: 100%;
}
</style>
