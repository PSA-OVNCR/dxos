<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
<script setup lang="ts">
// Khung ứng dụng là AppShell của SDK. Ẩn "Chỉ đạo" theo vai trò chỉ là tiện dụng: lõi vẫn kiểm mọi lời gọi.
import { hasRole } from 'dxos-sdk-js'
import { AppShell, useSession } from 'dxos-sdk-js/vue'
import { computed } from 'vue'
import { RouterLink, RouterView } from 'vue-router'

const { roles, view } = useSession()
const canLead = computed(() => hasRole(roles.value, Object.values(view.value?.workflow?.tasks ?? {}).map((t) => t.role)))
</script>

<template>
  <AppShell fallback-name="Tiếp nhận văn bản đến">
    <template #nav>
      <RouterLink to="/">Văn bản đến</RouterLink>
      <RouterLink v-if="canLead" to="/chi-dao">Chỉ đạo</RouterLink>
      <RouterLink to="/so-den">Sổ văn bản đến</RouterLink>
    </template>
    <RouterView />
  </AppShell>
</template>
