<!--
  登录页占位
  负责人：shangfendaji（M1）
  接口：POST /api/v1/auth/login → 后端返回 { token, user: { username, role, id } }
  SPEC 参考：docs/技术规范.md §4.2 #2
-->
<template>
  <div class="page-placeholder">
    <h2>M1 登录页</h2>
    <el-alert type="info" show-icon :closable="false">
      骨架占位 · M1 负责人 shangfendaji 在 feature/auth-login 分支实现
    </el-alert>
  </div>
</template>

<script setup></script>

<style scoped>
.page-placeholder { padding: 20px; }
</style>
