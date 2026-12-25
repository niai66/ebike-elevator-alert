<script setup>
import { Lock, User } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { getHealth } from '../api/system'
import { useAuthStore } from '../stores/auth'
import { getErrorMessage } from '../utils/errors'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const formRef = ref(null)
const serviceOnline = ref(null)
const errorMessage = ref('')
const form = reactive({
  username: '',
  password: '',
})

const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

onMounted(async () => {
  try {
    await getHealth()
    serviceOnline.value = true
  } catch {
    serviceOnline.value = false
  }
})

async function submit() {
  errorMessage.value = ''
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  try {
    await auth.login(form)
    ElMessage.success('登录成功')
    const redirect =
      typeof route.query.redirect === 'string'
        ? route.query.redirect
        : '/dashboard'
    router.replace(redirect)
  } catch (error) {
    errorMessage.value = getErrorMessage(error, '登录失败')
  }
}
</script>

<template>
  <main class="login-page">
    <div class="shaft-outline" aria-hidden="true">
      <span class="shaft-floor">18</span>
      <span class="shaft-door left" />
      <span class="shaft-door right" />
    </div>

    <header class="login-topbar">
      <div class="brand-lockup">
        <span class="brand-mark" aria-hidden="true">
          <i />
          <i />
        </span>
        <div>
          <strong>电梯安全监控</strong>
          <span>物业运维工作台</span>
        </div>
      </div>
      <div class="service-state">
        <span
          class="service-dot"
          :class="{
            online: serviceOnline === true,
            offline: serviceOnline === false,
          }"
        />
        {{
          serviceOnline === true
            ? '服务在线'
            : serviceOnline === false
              ? '服务不可用'
              : '正在连接'
        }}
      </div>
    </header>

    <section class="login-stage">
      <div class="login-card">
        <div class="card-heading">
          <span>工作人员入口</span>
          <h1>登录监控中心</h1>
          <p>管理员与物业工作人员使用各自账号登录，系统按账号权限开放功能。</p>
        </div>

        <el-alert
          v-if="errorMessage"
          :title="errorMessage"
          type="error"
          show-icon
          :closable="false"
          class="login-alert"
        />

        <el-form
          ref="formRef"
          :model="form"
          :rules="rules"
          label-position="top"
          class="login-form"
          @keyup.enter="submit"
        >
          <el-form-item label="用户名" prop="username">
            <el-input
              v-model="form.username"
              :prefix-icon="User"
              autocomplete="username"
              placeholder="请输入用户名"
              size="large"
            />
          </el-form-item>
          <el-form-item label="密码" prop="password">
            <el-input
              v-model="form.password"
              :prefix-icon="Lock"
              type="password"
              autocomplete="current-password"
              placeholder="请输入密码"
              show-password
              size="large"
            />
          </el-form-item>
          <el-button
            type="primary"
            size="large"
            class="login-button"
            :loading="auth.loading"
            @click="submit"
          >
            登录
          </el-button>
        </el-form>

        <div class="login-note">
          <span>账号由系统管理员分配</span>
          <span>系统版本 1.0</span>
        </div>
      </div>
    </section>

    <footer class="login-footer">
      <span>电瓶车进入电梯识别与告警系统</span>
      <span>本地视频分析 · 事件确认 · 告警处置</span>
    </footer>
  </main>
</template>

<style scoped>
.login-page {
  position: relative;
  display: flex;
  min-height: 100vh;
  flex-direction: column;
  overflow: hidden;
  background:
    linear-gradient(90deg, rgba(18, 79, 128, 0.075), transparent 52%),
    var(--workspace-bg);
  color: var(--ink-900);
}

.login-page::before,
.login-page::after {
  position: absolute;
  background: rgba(18, 79, 128, 0.1);
  content: '';
  pointer-events: none;
}

.login-page::before {
  top: 0;
  bottom: 0;
  left: 50%;
  width: 1px;
}

.login-page::after {
  right: 0;
  bottom: 108px;
  left: 0;
  height: 1px;
}

.shaft-outline {
  position: absolute;
  top: 50%;
  left: 50%;
  width: min(74vw, 980px);
  height: min(72vh, 680px);
  border: 1px solid rgba(18, 79, 128, 0.13);
  transform: translate(-50%, -50%);
  pointer-events: none;
}

.shaft-door {
  position: absolute;
  top: 11%;
  bottom: 11%;
  width: 38%;
  border: 1px solid rgba(18, 79, 128, 0.095);
}

.shaft-door.left {
  left: 6%;
}

.shaft-door.right {
  right: 6%;
}

.shaft-floor {
  position: absolute;
  top: 18px;
  left: 50%;
  color: rgba(18, 79, 128, 0.24);
  font-family: var(--font-data);
  font-size: 22px;
  font-weight: 600;
  transform: translateX(-50%);
}

.login-topbar {
  position: relative;
  z-index: 1;
  display: flex;
  width: min(100% - 48px, 1240px);
  min-height: 72px;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  margin: 0 auto;
  border-bottom: 1px solid rgba(139, 168, 192, 0.42);
}

.brand-lockup,
.service-state {
  display: flex;
  align-items: center;
}

.brand-lockup {
  gap: 11px;
}

.brand-mark {
  position: relative;
  display: flex;
  width: 34px;
  height: 38px;
  gap: 3px;
  padding: 5px;
  border: 1px solid var(--blue-800);
  border-radius: 2px 2px 7px 7px;
}

.brand-mark i {
  flex: 1;
  border: 1px solid rgba(18, 79, 128, 0.48);
}

.brand-lockup div {
  display: flex;
  flex-direction: column;
}

.brand-lockup strong {
  font-family: var(--font-display);
  font-size: 15px;
  font-weight: 700;
}

.brand-lockup div span {
  margin-top: 1px;
  color: #6c7a82;
  font-size: 11px;
}

.service-state {
  gap: 8px;
  color: #53636c;
  font-size: 12px;
  font-weight: 600;
}

.service-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #89969d;
}

.service-dot.online {
  background: var(--green-700);
}

.service-dot.offline {
  background: #c24d2c;
}

.login-stage {
  position: relative;
  z-index: 1;
  display: grid;
  flex: 1;
  place-items: center;
  padding: 44px 24px;
}

.login-card {
  width: min(100%, 424px);
  padding: 34px 34px 26px;
  border: 1px solid #c6d6e3;
  border-radius: 8px;
  background: var(--panel);
  box-shadow: 0 20px 50px rgba(18, 57, 91, 0.1);
}

.card-heading > span {
  color: var(--blue-700);
  font-size: 12px;
  font-weight: 600;
}

.card-heading h1 {
  margin: 7px 0 0;
  color: var(--ink-900);
  font-family: var(--font-display);
  font-size: 28px;
  font-weight: 700;
  line-height: 1.2;
}

.card-heading p {
  margin: 8px 0 0;
  color: #66757d;
  font-size: 13px;
  line-height: 1.6;
}

.login-alert {
  margin-top: 18px;
}

.login-form {
  margin-top: 24px;
}

.login-form :deep(.el-form-item) {
  margin-bottom: 19px;
}

.login-form :deep(.el-form-item__label) {
  height: auto;
  margin-bottom: 7px;
  color: #34434b;
  font-size: 13px;
  font-weight: 600;
  line-height: 1.2;
}

.login-form :deep(.el-input__wrapper) {
  min-height: 44px;
  padding-inline: 13px;
  border-radius: 6px;
  background: var(--surface-50);
}

.login-form :deep(.el-input__inner) {
  font-size: 14px;
}

.login-button {
  width: 100%;
  min-height: 44px;
  margin-top: 4px;
  border-radius: 6px;
  font-size: 14px;
}

.login-note {
  display: flex;
  justify-content: space-between;
  margin-top: 24px;
  padding-top: 16px;
  border-top: 1px solid #e2e8eb;
  color: #7a888f;
  font-size: 11px;
}

.login-footer {
  position: relative;
  z-index: 1;
  display: flex;
  width: min(100% - 48px, 1240px);
  justify-content: space-between;
  gap: 16px;
  margin: 0 auto;
  padding: 0 0 22px;
  color: #718087;
  font-size: 11px;
}

@media (max-width: 640px) {
  .login-topbar,
  .login-footer {
    width: min(100% - 32px, 1240px);
  }

  .login-topbar {
    min-height: 64px;
  }

  .login-footer span:last-child {
    display: none;
  }

  .login-stage {
    padding: 28px 16px;
  }

  .login-card {
    padding: 28px 22px 22px;
  }
}
</style>
