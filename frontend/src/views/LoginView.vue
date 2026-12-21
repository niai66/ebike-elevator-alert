<script setup>
import { Lock, Right, User } from '@element-plus/icons-vue'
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
    <section class="login-identity">
      <div class="identity-glyph" aria-hidden="true">
        <span class="door-seam" />
        <span class="floor-panel">18</span>
      </div>
      <div class="identity-copy">
        <p class="identity-kicker">ELEVATOR SAFETY CONTROL</p>
        <h1>电瓶车进入电梯<br />识别与告警系统</h1>
        <p>
          连接视频源、确认轿厢 ROI 与告警记录，在同一监控工作区内完成检测和处置。
        </p>
      </div>
      <dl class="identity-status">
        <div>
          <dt>分析引擎</dt>
          <dd>YOLO + ByteTrack</dd>
        </div>
        <div>
          <dt>后端服务</dt>
          <dd>
            <span
              class="service-light"
              :class="{
                online: serviceOnline === true,
                offline: serviceOnline === false,
              }"
            />
            {{
              serviceOnline === true
                ? '在线'
                : serviceOnline === false
                  ? '离线'
                  : '检查中'
            }}
          </dd>
        </div>
      </dl>
    </section>

    <section class="login-panel">
      <div class="panel-intro">
        <p>管理控制台</p>
        <h2>登录系统</h2>
        <span>使用管理员为你创建的账号进入工作区。</span>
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
        @keyup.enter="submit"
      >
        <el-form-item label="用户名" prop="username">
          <el-input
            v-model="form.username"
            :prefix-icon="User"
            autocomplete="username"
            placeholder="输入用户名"
            size="large"
          />
        </el-form-item>
        <el-form-item label="密码" prop="password">
          <el-input
            v-model="form.password"
            :prefix-icon="Lock"
            type="password"
            autocomplete="current-password"
            placeholder="输入密码"
            show-password
            size="large"
          />
        </el-form-item>
        <el-button
          type="primary"
          size="large"
          class="login-button"
          :icon="Right"
          :loading="auth.loading"
          @click="submit"
        >
          进入监控中心
        </el-button>
      </el-form>

      <div class="login-footer">
        <span>内部安全管理系统</span>
        <span class="mono">v1.0</span>
      </div>
    </section>
  </main>
</template>

<style scoped>
.login-page {
  position: relative;
  display: grid;
  min-height: 100vh;
  grid-template-columns: minmax(0, 1.15fr) minmax(380px, 0.85fr);
  overflow: hidden;
  background: #0d171d;
}

.login-page::before {
  position: absolute;
  inset: 0;
  background:
    linear-gradient(
      90deg,
      transparent 0 32%,
      rgba(255, 255, 255, 0.035) 32.1% 32.2%,
      transparent 32.3%
    ),
    repeating-linear-gradient(
      0deg,
      transparent 0 119px,
      rgba(255, 255, 255, 0.028) 120px
    );
  content: '';
  pointer-events: none;
}

.login-identity {
  position: relative;
  display: flex;
  min-width: 0;
  flex-direction: column;
  justify-content: center;
  padding: 64px clamp(36px, 7vw, 112px);
  color: #f4f7f8;
}

.identity-glyph {
  position: relative;
  width: 94px;
  height: 126px;
  margin-bottom: 34px;
  border: 1px solid rgba(255, 255, 255, 0.22);
  border-radius: 4px 4px 14px 14px;
  background: #14242d;
  box-shadow: inset 0 0 0 9px #0f1c24;
}

.door-seam {
  position: absolute;
  top: 15px;
  right: 16px;
  bottom: 15px;
  left: 16px;
  border: 1px solid rgba(255, 255, 255, 0.12);
}

.door-seam::after {
  position: absolute;
  top: 0;
  bottom: 0;
  left: 50%;
  width: 1px;
  background: rgba(255, 255, 255, 0.18);
  content: '';
}

.floor-panel {
  position: absolute;
  z-index: 1;
  top: 7px;
  left: 50%;
  padding: 2px 5px;
  border: 1px solid rgba(231, 173, 61, 0.28);
  background: #101a21;
  color: #e7ad3d;
  font-family: var(--font-data);
  font-size: 10px;
  transform: translateX(-50%);
}

.identity-copy {
  max-width: 640px;
}

.identity-kicker {
  margin: 0 0 18px;
  color: #65b9af;
  font-family: var(--font-data);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.2em;
}

.identity-copy h1 {
  margin: 0;
  font-family: var(--font-display);
  font-size: clamp(42px, 5vw, 72px);
  font-weight: 650;
  line-height: 1.06;
  letter-spacing: 0;
}

.identity-copy > p:last-child {
  max-width: 530px;
  margin: 24px 0 0;
  color: #93a4ad;
  font-size: 15px;
  line-height: 1.8;
}

.identity-status {
  display: flex;
  gap: 42px;
  margin: 52px 0 0;
}

.identity-status div {
  min-width: 120px;
}

.identity-status dt {
  margin-bottom: 7px;
  color: #667a84;
  font-size: 11px;
}

.identity-status dd {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  color: #dce5e9;
  font-family: var(--font-data);
  font-size: 12px;
}

.service-light {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #6d7e86;
}

.service-light.online {
  background: #4ab5a4;
}

.service-light.offline {
  background: #d7794c;
}

.login-panel {
  position: relative;
  z-index: 1;
  display: flex;
  max-width: 540px;
  width: min(100%, 540px);
  justify-self: end;
  flex-direction: column;
  justify-content: center;
  padding: 56px clamp(34px, 6vw, 74px);
  background: #f4f6f4;
  box-shadow: -30px 0 80px rgba(0, 0, 0, 0.18);
}

.panel-intro p {
  margin: 0 0 8px;
  color: var(--teal-700);
  font-family: var(--font-data);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.13em;
}

.panel-intro h2 {
  margin: 0;
  color: var(--ink-900);
  font-family: var(--font-display);
  font-size: 32px;
  font-weight: 650;
}

.panel-intro span {
  display: block;
  margin-top: 11px;
  color: var(--ink-500);
  font-size: 13px;
  line-height: 1.6;
}

.login-alert {
  margin-top: 20px;
}

form {
  margin-top: 28px;
}

.login-button {
  width: 100%;
  margin-top: 8px;
}

.login-footer {
  display: flex;
  justify-content: space-between;
  margin-top: 42px;
  padding-top: 18px;
  border-top: 1px solid var(--line-200);
  color: var(--ink-500);
  font-size: 11px;
}

@media (max-width: 900px) {
  .login-page {
    grid-template-columns: 1fr;
    background: #f4f6f4;
  }

  .login-identity {
    min-height: 330px;
    padding: 42px 28px;
    background: #0d171d;
  }

  .identity-glyph {
    width: 64px;
    height: 84px;
    margin-bottom: 22px;
  }

  .identity-copy h1 {
    font-size: clamp(32px, 9vw, 46px);
  }

  .identity-copy > p:last-child {
    margin-top: 16px;
    font-size: 13px;
  }

  .identity-status {
    margin-top: 26px;
  }

  .login-panel {
    width: 100%;
    max-width: none;
    justify-self: stretch;
    padding: 34px 28px 48px;
    box-shadow: none;
  }
}

@media (max-width: 520px) {
  .identity-status {
    gap: 20px;
  }

  .login-panel {
    padding-inline: 20px;
  }
}
</style>

