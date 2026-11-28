<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
<script setup lang="ts">
// Khung ứng dụng Tầng 2: đầu trang (tên, vai trò, đăng xuất), tải manifest một lần, màn hình lỗi đăng nhập.
// Liên kết điều hướng (slot "nav") và nội dung (slot mặc định, thường là <RouterView/>) do ứng dụng cấp, nên SDK không
// phụ thuộc vue-router. Ẩn/hiện theo vai trò chỉ là tiện dụng; mọi quyết định do lõi, mọi lỗi của lõi hiện bằng ProblemMessage.
import { computed, onMounted } from 'vue'
import ProblemMessage from './ProblemMessage.vue'
import ThemeSwitcher from './ThemeSwitcher.vue'
import { useSession } from './session'

const props = defineProps<{ fallbackName: string; roleLabels?: Record<string, string> }>()

const session = useSession()
const { auth, guard, roles, view, viewError } = session

const who = computed(() => auth.profile()?.name ?? '')
const roleText = computed(() => roles.value.map((r) => props.roleLabels?.[r] ?? r).join(', '))
// Chữ cái đầu của tên gọi (từ cuối của họ tên tiếng Việt), chỉ để trang trí; tên đầy đủ vẫn hiện bên cạnh.
const initial = computed(() => {
  const last = who.value.trim().split(/\s+/).filter(Boolean).at(-1)
  const first = last ? Array.from(last)[0] : undefined
  return first ? first.toLocaleUpperCase('vi') : '?'
})

onMounted(() => { if (!guard.redirecting.value && !guard.rejected.value) void session.load() })

async function logout(): Promise<void> {
  guard.succeeded() // đăng xuất chủ động không phải là vòng lặp đăng nhập
  await auth.logout()
}
</script>

<template>
  <section v-if="guard.rejected.value" class="dx-fatal" role="alert">
    <h1>Phiên đăng nhập không được máy chủ chấp nhận</h1>
    <p>Bạn đã đăng nhập nhưng máy chủ vẫn từ chối phiên này. Hãy kiểm tra đồng hồ của máy rồi đăng nhập lại; nếu vẫn lỗi, hãy báo quản trị viên.</p>
    <button type="button" @click="guard.retry()">Đăng nhập lại</button>
  </section>

  <p v-else-if="guard.redirecting.value" role="status" class="dx-fatal">Đang chuyển sang trang đăng nhập…</p>

  <template v-else>
    <header class="dx-header">
      <div class="dx-header-top">
        <p class="dx-brand">
          <svg class="dx-logo" viewBox="0 0 48 48" aria-hidden="true" focusable="false">
            <rect class="dx-logo-bg" width="48" height="48" rx="11" />
            <circle class="dx-logo-ring" cx="24" cy="24" r="13.5" />
            <path class="dx-logo-check" d="M17.5 24.4l4.6 4.5 8.6-9.4" />
          </svg>
          <span class="dx-brand-text">
            <span class="dx-brand-org">DX-OS Trust Core</span>
            <span class="dx-brand-name">{{ view?.app.name ?? fallbackName }}</span>
          </span>
        </p>
        <ThemeSwitcher />
        <div class="dx-who">
          <span class="dx-avatar" aria-hidden="true">{{ initial }}</span>
          <span class="dx-who-text">
            <span class="dx-who-name">{{ who }}</span>
            <span v-if="roleText" class="dx-roles">{{ roleText }}</span>
          </span>
          <button type="button" class="dx-secondary dx-logout" @click="logout">Đăng xuất</button>
        </div>
      </div>
      <nav aria-label="Điều hướng chính" class="dx-nav">
        <div class="dx-nav-in">
          <slot name="nav" />
        </div>
      </nav>
    </header>

    <main class="dx-main">
      <template v-if="view">
        <slot />
      </template>
      <template v-else-if="viewError">
        <ProblemMessage :error="viewError" />
        <button type="button" @click="session.load()">Tải lại</button>
      </template>
      <p v-else role="status">Đang tải…</p>
    </main>
  </template>
</template>
