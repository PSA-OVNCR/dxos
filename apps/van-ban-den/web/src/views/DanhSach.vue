<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
<script setup lang="ts">
// Danh sách văn bản đến, sinh cột từ manifest (không chép tay trường; trường dữ liệu cá nhân không lên danh sách).
// Hồ sơ do trợ lý AI tạo còn đề xuất chưa được người xác nhận thì gắn nhãn "Đề xuất của trợ lý AI".
import { formatVn, formatVnDate, sealLabel, type DxRecord } from 'dxos-sdk-js'
import { ProblemMessage, useSession } from 'dxos-sdk-js/vue'
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { AI_NOTE, APP, COL } from '../session'

const { client, view } = useSession()
const col = computed(() => view.value!.collections[COL]!)
const columns = computed(() => Object.entries(col.value.fields).filter(([name, f]) => !f.pii && name !== AI_NOTE))
const rows = ref<DxRecord[]>([])
const error = ref<unknown>(null)
const ready = ref(false)
const WORKFLOW: Record<string, string> = { running: 'Chờ lãnh đạo chỉ đạo', 'ended:rejected': 'Bị trả lại' }

const status = (r: DxRecord): string => r.seal_state !== 'NONE' ? sealLabel(r.seal_state)
  : r.wf_state ? WORKFLOW[r.wf_state] ?? 'Đã dừng' : 'Nháp'
const cell = (type: string, v: unknown): string =>
  v == null || v === '' ? '—' : (type === 'date' ? formatVnDate(String(v)) : null) ?? String(v)
const fromAi = (r: DxRecord): boolean => typeof r.data[AI_NOTE] === 'string' && r.data[AI_NOTE] !== '' && !r.wf_state

onMounted(async () => {
  try {
    rows.value = await client.listAll(APP, COL)
  } catch (e) {
    error.value = e
  }
  ready.value = true
})
</script>

<template>
  <h1>Văn bản đến</h1>
  <p class="dx-meta">Văn bản đến do trợ lý AI tiếp nhận xuất hiện ở đây dưới dạng nháp. Văn thư mở từng hồ sơ, kiểm tra đề xuất rồi trình.</p>
  <ProblemMessage :error="error" />
  <p v-if="!ready" role="status">Đang tải…</p>
  <p v-else-if="rows.length === 0 && !error">Chưa có văn bản đến nào.</p>
  <table v-else-if="rows.length > 0" class="dx-table">
    <thead>
      <tr>
        <th v-for="[name, f] in columns" :key="name" scope="col">{{ f.label ?? name }}</th>
        <th scope="col">Trạng thái</th>
        <th scope="col">Cập nhật (giờ VN)</th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="r in rows" :key="r.id" :data-ai="fromAi(r) ? '' : undefined">
        <td v-for="([name, f], i) in columns" :key="name">
          <RouterLink v-if="i === 0" :to="`/ho-so/${r.id}`">{{ cell(f.type, r.data[name]) }}</RouterLink>
          <template v-else>{{ cell(f.type, r.data[name]) }}</template>
        </td>
        <td>
          <span class="dx-status">{{ status(r) }}</span>
          <span v-if="fromAi(r)" class="dx-status dx-ai">Đề xuất của trợ lý AI</span>
        </td>
        <td>{{ formatVn(r.updated_at) }}</td>
      </tr>
    </tbody>
  </table>
</template>
