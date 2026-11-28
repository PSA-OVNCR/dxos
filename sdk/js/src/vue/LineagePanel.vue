<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
<script setup lang="ts">
// Dòng đời (phả hệ) của một bản ghi, đọc từ sổ cái của lõi: tạo, tệp và kiểm dịch, duyệt, niêm phong.
// Mỗi dòng kèm số thứ tự lá và mức bằng chứng: mới ghi sổ, đã ký vào đầu cây, đã neo ra repo công khai.
// Chỉ đọc; nạp khi người dùng mở khối (tránh thêm một lời gọi cho mọi lần mở bản ghi).
import { onBeforeUnmount, ref, watch } from 'vue'
import { formatVn } from '../format'
import type { DxRecord, Lineage, LineageItem } from '../types'
import { lineageLabel, proofLabel } from './lineageText'
import ProblemMessage from './ProblemMessage.vue'
import { useSession } from './session'

const props = defineProps<{ app: string; col: string; record: DxRecord }>()
const { client } = useSession()

const open = ref(false)
const data = ref<Lineage | null>(null)
const error = ref<unknown>(null)
const loading = ref(false)

let run = 0
let alive = true
onBeforeUnmount(() => { alive = false })

async function load(): Promise<void> {
  const mine = ++run
  loading.value = true
  error.value = null
  try {
    const d = await client.lineage(props.app, props.col, props.record.id)
    if (mine === run && alive) data.value = d
  } catch (e) {
    if (mine === run && alive) error.value = e
  } finally {
    if (mine === run && alive) loading.value = false
  }
}

function onToggle(ev: Event): void {
  open.value = (ev.target as HTMLDetailsElement).open
  if (open.value) void load()
}

// Bản ghi đổi phiên bản (vừa duyệt, vừa niêm phong) trong lúc khối đang mở: đọc lại.
watch(() => [props.record.id, props.record.version, props.record.seal_state], () => {
  if (open.value) void load()
})

function actor(item: LineageItem): string {
  if (item.agent) return `trợ lý AI "${item.agent}"`
  return item.actor_ref ? `người thực hiện #${item.actor_ref.slice(0, 8)}` : 'hệ thống'
}
</script>

<template>
  <details class="dx-lineage" @toggle="onToggle">
    <summary>Dòng đời của bản ghi (từ sổ cái)</summary>
    <p v-if="loading" role="status">Đang đọc sổ cái…</p>
    <ProblemMessage v-if="error" :error="error" />
    <template v-if="data">
      <p class="dx-meta">
        Mỗi dòng là một mục của sổ cái chỉ-thêm. "Đã neo công khai" nghĩa là mục đã nằm trong một đầu cây được ký và đẩy
        ra repo công khai ngoài máy chủ, nên người vận hành không sửa lại được mà không bị phát hiện.
      </p>
      <ol class="dx-lineage-list">
        <li v-for="item in data.items" :key="item.idx" :data-type="item.type" :data-agent="item.agent ? '' : undefined">
          <p><strong>{{ lineageLabel(item.type) }}</strong></p>
          <p class="dx-meta">
            {{ formatVn(item.ts) }} · {{ actor(item) }} · mục sổ cái số {{ item.idx }} ·
            <span class="dx-status" :data-proof="item.anchored ? 'anchored' : item.signed ? 'signed' : 'logged'">{{ proofLabel(item) }}</span>
          </p>
        </li>
      </ol>
      <p v-if="data.items.length === 0" class="dx-meta">Chưa có mục nào.</p>
      <p v-if="data.truncated" class="dx-meta">Chỉ hiện {{ data.items.length }} mục đầu.</p>
    </template>
  </details>
</template>
