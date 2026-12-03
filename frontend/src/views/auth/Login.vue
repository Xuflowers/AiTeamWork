<!--
  登录页 · M1
  接口：POST /api/v1/auth/login → { token, user }
  风格：素雅古风 §6.2（居中卡片）
-->
<template>
  <div class="auth-page">
    <el-card class="auth-card" shadow="never">
      <div class="auth-brand">
        <div class="auth-logo">古诗词平台</div>
        <div class="auth-slogan">「与古人对话 · 以诗会友」</div>
      </div>

      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        @submit.prevent="onSubmit"
      >
        <el-form-item label="用户名" prop="username">
          <el-input
            v-model="form.username"
            placeholder="请输入用户名"
            autocomplete="username"
          />
        </el-form-item>
        <el-form-item label="密码" prop="password">
          <el-input
            v-model="form.password"
            type="password"
            placeholder="请输入密码"
            show-password
            autocomplete="current-password"
          />
        </el-form-item>
        <el-form-item>
          <el-button
            type="primary"
            class="auth-submit"
            :loading="submitting"
            @click="onSubmit"
          >
            {{ submitting ? '登录中…' : '登录' }}
          </el-button>
        </el-form-item>
      </el-form>

      <div class="auth-links">
        还没有账号？<router-link to="/auth/register">立即注册</router-link>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useUserStore } from '@/stores/user'

const router = useRouter()
const route = useRoute()
const userStore = useUserStore()

const formRef = ref()
const submitting = ref(false)

const form = reactive({ username: '', password: '' })

const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

async function onSubmit() {
  if (submitting.value) return
  await formRef.value.validate()
  submitting.value = true
  try {
    await userStore.login({ username: form.username, password: form.password })
    ElMessage.success('登录成功')
    const redirect = route.query.redirect
    if (redirect && typeof redirect === 'string') {
      router.push(redirect)
    } else if (userStore.isAdmin) {
      router.push('/admin')
    } else {
      router.push('/poems')
    }
  } catch (err) {
    // 错误提示已由 request.js 拦截器统一弹出
  } finally {
    submitting.value = false
  }
}
</script>

<style lang="scss" scoped>
.auth-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--el-bg-color-page, #fffaf3);
  padding: 24px;
}

.auth-card {
  width: 100%;
  max-width: 400px;
  border-radius: 10px;
}

.auth-brand {
  text-align: center;
  margin-bottom: 24px;
}

.auth-logo {
  font-family: "STSong", "SimSun", serif;
  font-size: 24px;
  font-weight: 700;
  color: var(--el-color-primary, #8b4513);
  letter-spacing: 2px;
}

.auth-slogan {
  font-family: "STKaiti", "KaiTi", serif;
  font-size: 13px;
  color: var(--el-text-color-secondary, #8b7b64);
  margin-top: 8px;
}

.auth-submit {
  width: 100%;
}

.auth-links {
  text-align: center;
  font-size: 13px;
  color: var(--el-text-color-regular, #6b5a44);
  margin-top: 8px;

  a {
    color: var(--el-color-primary, #8b4513);
  }
}
</style>
