<script setup>
import { ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { login as apiLogin } from '../../api/auth'
import { useAuthStore } from '../../stores/auth'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()

const username = ref('')
const password = ref('')
const loading = ref(false)

async function onSubmit() {
  if (!username.value || !password.value) {
    ElMessage.warning('请输入用户名和密码')
    return
  }
  loading.value = true
  try {
    const data = await apiLogin(username.value, password.value)
    auth.setAuth(data.access_token, data.user)
    ElMessage.success(`欢迎，${data.user.display_name || data.user.username}`)
    const redirect = route.query.redirect || '/admin/dashboard'
    router.push(redirect)
  } catch (err) {
    ElMessage.error('用户名或密码错误')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-shell">
    <div class="login-card">
      <p class="brand-eyebrow">PetCare-Agent</p>
      <h1>管理员登录</h1>
      <el-form @submit.prevent="onSubmit" label-position="top">
        <el-form-item label="用户名">
          <el-input v-model="username" placeholder="admin / doctor1 / reception1" autocomplete="username" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="password" type="password" show-password placeholder="petcare123" autocomplete="current-password" @keyup.enter="onSubmit" />
        </el-form-item>
        <el-button type="primary" :loading="loading" @click="onSubmit" style="width: 100%;">登录</el-button>
      </el-form>
      <router-link to="/" class="back-link">← 返回用户端</router-link>
    </div>
  </div>
</template>

<style scoped>
.login-shell {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #f4f7f9;
}
.login-card {
  width: 360px;
  background: #fff;
  border-radius: 10px;
  padding: 32px 28px;
  box-shadow: 0 4px 24px rgb(31 41 51 / 8%);
}
.brand-eyebrow { color: #52606d; font-size: 12px; margin: 0 0 4px; }
h1 { color: #16677a; font-size: 22px; margin: 0 0 20px; }
.back-link {
  display: block;
  margin-top: 16px;
  text-align: center;
  color: #52606d;
  text-decoration: none;
  font-size: 13px;
}
.back-link:hover { color: #16677a; }
</style>
