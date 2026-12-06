<template>
  <el-dialog
    :model-value="modelValue"
    title="批量导入诗词"
    width="560px"
    :close-on-click-modal="false"
    @update:model-value="close"
    @closed="reset"
  >
    <el-alert
      type="info"
      :closable="false"
      show-icon
      title="支持 JSON 与 CSV 两种格式"
      description="必填列：title、content。选填列：poet_id 或 poet_name（二选一，都留空则作者未知）、dynasty（如「唐」「宋」，写「唐朝」也认）、translation、appreciation、tags（多个用 | 分隔）。标题与正文都相同的条目会被跳过。"
      class="import-alert"
    />

    <p class="import-hint">
      示例 CSV 表头：<code>title,content,poet_name,dynasty,translation,appreciation,tags</code>
    </p>
    <p class="import-hint">
      示例 CSV 行：<code>静夜思,床前明月光疑是地上霜,李白,唐,,,思乡|五言绝句</code>
    </p>

    <el-upload
      drag
      :auto-upload="false"
      :limit="1"
      accept=".json,.csv"
      :on-change="onFileChange"
      :on-remove="onRemove"
      :file-list="fileList"
      class="import-upload"
    >
      <div class="upload-slot">
        将 .json / .csv 文件拖到此处，或<em>点击选择</em>
      </div>
    </el-upload>

    <template #footer>
      <el-button @click="close(false)">取消</el-button>
      <el-button type="primary" :loading="importing" :disabled="!file" @click="runImport">
        开始导入
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup>
/**
 * M2 诗词库 —— 批量导入弹窗（接口 #23）
 * 负责人：yefan123123
 */
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { importPoemsByFile } from '@/api/poems'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  /** 导入开始前由父组件置 true */
  importing: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue', 'update:importing', 'imported'])

const file = ref(null)
const fileList = ref([])

function onFileChange(uploadFile) {
  file.value = uploadFile.raw || null
  fileList.value = [uploadFile]
}

function onRemove() {
  file.value = null
  fileList.value = []
}

function reset() {
  file.value = null
  fileList.value = []
}

function close(visible = false) {
  emit('update:modelValue', visible === true)
}

async function runImport() {
  if (!file.value) {
    ElMessage.warning('请先选择要导入的文件')
    return
  }

  emit('update:importing', true)
  try {
    const result = await importPoemsByFile(file.value)
    close(false)
    emit('imported', result)
  } catch {
    // 失败提示由 request.js 拦截器统一弹出
  } finally {
    emit('update:importing', false)
  }
}
</script>

<style scoped lang="scss">
.import-alert {
  margin-bottom: $spacing-base;
}

.import-hint {
  margin: 0 0 $spacing-md;
  font-size: 13px;
  line-height: 1.7;
  color: $text-secondary;
}

.import-hint code {
  font-family: $font-mono;
  font-size: 12px;
  padding: 1px 5px;
  border-radius: 3px;
  background: $sidebar-bg;
  color: $text-regular;
}

.upload-slot {
  line-height: 60px;
  font-family: $font-ui;
  font-size: 13px;
  color: $text-secondary;
}

.upload-slot em {
  color: $primary;
  font-style: normal;
}
</style>
