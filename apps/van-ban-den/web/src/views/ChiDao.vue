<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
<script setup lang="ts">
// Việc chờ lãnh đạo cho ý kiến chỉ đạo: đồng ý phân phối văn thư đề xuất (đơn vị nhận, hạn giải quyết) hoặc trả lại để
// sửa. Nút quyết định lấy từ manifest (các giá trị `decision` của cổng quy trình).
// Quyết định thật do lõi; trợ lý AI không bao giờ quyết được (F9, docs/tac-tu-ai.md).
import { formatVn, formatVnDate, type DxRecord, type TaskItem } from 'dxos-sdk-js'
import { ProblemMessage, useSession } from 'dxos-sdk-js/vue'
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { APP } from '../session'

const { client, view } = useSession()
const items = ref<{ task: TaskItem; record: DxRecord }[]>([])
const error = ref<unknown>(null)
const ready = ref(false)
const LABEL: Record<string, string> = { approve: 'Đồng ý vào sổ', reject: 'Trả lại' }
const val = (r: DxRecord, k: string): string => (typeof r.data[k] === 'string' && r.data[k] !== '' ? String(r.data[k]) : '—')
const day = (r: DxRecord, k: string): string => formatVnDate(typeof r.data[k] === 'string' ? r.data[k] : null) ?? '—'

function decisions(t: TaskItem): string[] {
  const allowed = view.value?.workflow?.decisions[t.task_key] ?? []
  return allowed.length > 0 ? allowed : ['approve', 'reject'] // [] = manifest không hạn chế
}

async function load(): Promise<void> {
  error.value = null
  try {
    const tasks = await client.tasks(APP)
    items.value = await Promise.all(tasks.map(async (task) => ({ task, record: await client.get(APP, task.collection, task.record_id) })))
  } catch (e) {
    error.value = e
  }
  ready.value = true
}

async function decide(task: TaskItem, decision: string): Promise<void> {
  try {
    await client.complete(APP, task, decision)
    await load()
  } catch (e) {
    error.value = e
  }
}

onMounted(load)
</script>

<template>
  <h1>Chỉ đạo</h1>
  <ProblemMessage :error="error" />
  <p v-if="!ready" role="status">Đang tải…</p>
  <p v-else-if="items.length === 0 && !error">Không có văn bản nào chờ chỉ đạo.</p>
  <ul class="dx-tasks">
    <li v-for="{ task, record } in items" :key="task.task_id">
      <RouterLink :to="`/ho-so/${record.id}`"><strong>{{ record.data.trich_yeu ?? record.data.so_ky_hieu }}</strong></RouterLink>
      <span class="dx-meta"> · giao lúc {{ formatVn(task.created) }}</span>
      <p class="dx-meta">
        {{ val(record, 'co_quan_ban_hanh') }} · {{ val(record, 'so_ky_hieu') }} · Giao: {{ val(record, 'don_vi_nhan') }} · Hạn: {{ day(record, 'han_giai_quyet') }}
      </p>
      <div class="dx-actions">
        <button v-for="d in decisions(task)" :key="d" type="button" @click="decide(task, d)">{{ LABEL[d] ?? d }}</button>
      </div>
    </li>
  </ul>
</template>
