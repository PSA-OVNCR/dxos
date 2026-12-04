<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
<script setup lang="ts">
// Nút chọn giao diện màu (Văn phòng, Hồng, Trắng đen, Tối): một nhóm radio để dùng được bằng bàn phím và trình đọc màn hình.
import { ref } from 'vue'
import { applyTheme, readTheme, THEMES, type ThemeId } from './theme'

const current = ref<ThemeId>(applyTheme(readTheme()))

function choose(id: ThemeId): void {
  current.value = applyTheme(id, true)
}
</script>

<template>
  <fieldset class="dx-theme">
    <legend class="dx-theme-legend">Giao diện</legend>
    <label v-for="t in THEMES" :key="t.id" class="dx-theme-opt" :data-theme-opt="t.id">
      <input
        type="radio"
        name="dx-theme"
        :value="t.id"
        :checked="current === t.id"
        @change="choose(t.id)"
      >
      <span class="dx-theme-dot" aria-hidden="true" />
      <span>{{ t.label }}</span>
    </label>
  </fieldset>
</template>
