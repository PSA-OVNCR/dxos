<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
<script setup lang="ts">
// Khung ứng dụng Tầng 2: đầu trang (tên, vai trò, thoát ứng dụng), tải manifest một lần, màn hình lỗi đăng nhập.
// "Thoát ứng dụng" mở hộp xác nhận: thoát nghĩa là đăng xuất; muốn sang ứng dụng khác mà giữ đăng nhập thì về trang chủ.
// Liên kết điều hướng (slot "nav") và nội dung (slot mặc định, thường là <RouterView/>) do ứng dụng cấp, nên SDK không
// phụ thuộc vue-router. Ẩn/hiện theo vai trò chỉ là tiện dụng; mọi quyết định do lõi, mọi lỗi của lõi hiện bằng ProblemMessage.
import { computed, nextTick, onMounted, ref, useId } from 'vue'
import { rememberExit } from './exit'
import ProblemMessage from './ProblemMessage.vue'
import ThemeSwitcher from './ThemeSwitcher.vue'
import { useSession } from './session'

// `home`: trang chủ để chọn ứng dụng khác (mặc định "/"); null khi host không có trang chủ (trang quản trị).
const props = withDefaults(defineProps<{ fallbackName: string; roleLabels?: Record<string, string>; home?: string | null }>(), { home: '/' })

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

const exiting = ref(false)
const exitButton = ref<HTMLButtonElement | null>(null)
const exitDialog = ref<HTMLElement | null>(null)
const exitTitleId = useId()
const exitTextId = useId()
const mainEl = ref<HTMLElement | null>(null)

/** "Bỏ qua tới nội dung": là nút (không phải liên kết "#...") vì ứng dụng dùng hash router. */
function skipToMain(): void {
  mainEl.value?.focus()
}

/** Giữ focus trong hộp thoát khi bấm Tab / Shift+Tab (hộp là modal). */
function trapTab(ev: KeyboardEvent): void {
  const items = [...(exitDialog.value?.querySelectorAll<HTMLElement>('button, a[href]') ?? [])]
  const first = items[0]
  const last = items.at(-1)
  if (!first || !last) return
  const active = document.activeElement
  if (ev.shiftKey && (active === first || !exitDialog.value?.contains(active))) {
    ev.preventDefault()
    last.focus()
  } else if (!ev.shiftKey && (active === last || !exitDialog.value?.contains(active))) {
    ev.preventDefault()
    first.focus()
  }
}

async function askExit(): Promise<void> {
  exiting.value = true
  await nextTick()
  exitDialog.value?.querySelector<HTMLElement>('button')?.focus()
}

async function stay(): Promise<void> {
  exiting.value = false
  await nextTick()
  exitButton.value?.focus()
}

async function logout(): Promise<void> {
  guard.succeeded() // đăng xuất chủ động không phải là vòng lặp đăng nhập
  if (props.home) rememberExit(props.home) // sau khi đăng xuất, `boot` đưa về trang chủ thay vì trang đăng nhập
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
    <button type="button" class="dx-skip" @click="skipToMain">Bỏ qua tới nội dung</button>
    <header class="dx-header">
      <div class="dx-header-top">
        <!-- Logo đưa về màn hình đầu của CHÍNH ứng dụng này ("#/", mọi ứng dụng dùng hash router). Rời ứng dụng chỉ qua nút
             "Thoát ứng dụng", nơi có hộp hỏi lại. -->
        <a class="dx-brand" href="#/" title="Về màn hình đầu của ứng dụng">
          <svg class="dx-logo" viewBox="0 0 48 48" aria-hidden="true" focusable="false">
            <rect class="dx-logo-bg" width="48" height="48" rx="11" />
            <circle class="dx-logo-ring" cx="24" cy="24" r="13.5" />
            <path class="dx-logo-check" d="M17.5 24.4l4.6 4.5 8.6-9.4" />
          </svg>
          <span class="dx-brand-text">
            <span class="dx-brand-org">DX-OS Trust Core</span>
            <span class="dx-brand-name">{{ view?.app.name ?? fallbackName }}</span>
          </span>
        </a>
        <ThemeSwitcher />
        <div class="dx-who">
          <span class="dx-avatar" aria-hidden="true">{{ initial }}</span>
          <span class="dx-who-text">
            <span class="dx-who-name">{{ who }}</span>
            <span v-if="roleText" class="dx-roles">{{ roleText }}</span>
          </span>
          <button ref="exitButton" type="button" class="dx-secondary dx-logout" @click="askExit">Thoát ứng dụng</button>
        </div>
      </div>
      <nav aria-label="Điều hướng chính" class="dx-nav">
        <div class="dx-nav-in">
          <slot name="nav" />
        </div>
      </nav>
    </header>

    <div v-if="exiting" class="dx-exit-backdrop dx-no-print">
      <div
        ref="exitDialog" class="dx-dialog dx-exit" role="alertdialog" aria-modal="true"
        :aria-labelledby="exitTitleId" :aria-describedby="exitTextId" @keydown.esc="stay" @keydown.tab="trapTab"
      >
        <h2 :id="exitTitleId">Thoát ứng dụng?</h2>
        <p :id="exitTextId">
          Thoát nghĩa là đăng xuất: bạn sẽ phải đăng nhập lại khi mở bất kỳ ứng dụng nào.
          <template v-if="home">Muốn sang ứng dụng khác mà vẫn giữ đăng nhập, hãy chọn "Về trang chủ".</template>
        </p>
        <div class="dx-actions">
          <button type="button" @click="logout">Đăng xuất</button>
          <a v-if="home" class="dx-button dx-secondary" :href="home">Về trang chủ, vẫn đăng nhập</a>
          <button type="button" class="dx-secondary" @click="stay">Ở lại</button>
        </div>
      </div>
    </div>

    <main ref="mainEl" class="dx-main" tabindex="-1">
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
