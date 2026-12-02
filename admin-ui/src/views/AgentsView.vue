<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
<script setup lang="ts">
// Giám sát tác tử AI (GET /admin/v1/agents; docs/tac-tu-ai.md, mục "Giám sát"). Chỉ xem: mỗi tác tử đã soạn bao
// nhiêu hồ sơ, bao nhiêu hồ sơ đã có người nhận lại (F10), văn thư phải sửa trường nào bao nhiêu lần, bản mô hình
// nào đã dùng, và lõi đã từ chối tác tử bao nhiêu lần (F9). Không có giá trị trường, không có danh tính người.
import { formatVn } from 'dxos-sdk-js'
import { ProblemMessage } from 'dxos-sdk-js/vue'
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useAdminApi, type AgentRow } from '../api'
import { short } from '../status'

const api = useAdminApi()
const items = ref<AgentRow[] | null>(null)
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
    const r = await api.agents()
    if (mine === run && alive) items.value = r.items
  } catch (e) {
    if (mine !== run || !alive) return
    items.value = null
    error.value = e
  } finally {
    if (mine === run) loading.value = false
  }
}
onMounted(() => { void load() })

/** "2/11 lần (18%)": tỷ lệ văn thư phải sửa một trường do tác tử ghi. */
function rate(f: { kept: number; changed: number }): string {
  const n = f.kept + f.changed
  return n === 0 ? '—' : `${f.changed}/${n} lần (${Math.round((100 * f.changed) / n)}%)`
}

/** "gemma4:e4b, bản dc35e8d9c606" (12 ký tự đầu của digest như `ollama list`). */
function modelText(m: string): string {
  const at = m.indexOf('@sha256:')
  return at < 0 ? `${m} (không rõ bản)` : `${m.slice(0, at)}, bản ${m.slice(at + 8, at + 20)}`
}
</script>

<template>
  <section data-agents>
    <div class="dx-toolbar">
      <h1>Tác tử AI</h1>
      <p class="dx-meta">
        Giờ hiển thị: Việt Nam (UTC+7)
        <button type="button" class="dx-secondary" :disabled="loading" @click="load">Tải lại</button>
      </p>
    </div>
    <p class="dx-meta">
      Mỗi tác tử AI là một danh tính bị lõi giới hạn: không trình, không duyệt, không xem bản rõ dữ liệu cá nhân (F9), và
      hồ sơ nó soạn chỉ trình được sau khi một người lưu lại (F10). Bảng dưới đây chỉ có số đếm và tên trường.
    </p>

    <ProblemMessage :error="error" />
    <p v-if="loading && !items && !error" role="status">Đang tải…</p>

    <template v-if="items">
      <p v-if="items.length === 0" class="dx-meta">Chưa có tác tử AI nào gọi API.</p>
      <article v-for="a in items" :key="a.actor_ref" class="dx-card" :data-agent="a.actor_ref">
        <h2>{{ a.label }} <code :title="a.actor_ref">{{ short(a.actor_ref) }}</code></h2>
        <dl class="dx-kv">
          <dt>Lần đầu gọi API</dt><dd>{{ formatVn(a.first_seen) }}</dd>
          <dt>Việc gần nhất trong sổ cái</dt><dd>{{ a.last_seen ? formatVn(a.last_seen) : '—' }}</dd>
          <dt>Hồ sơ đã soạn</dt><dd data-k="drafts">{{ a.drafts }}</dd>
          <dt>Đã có người nhận lại</dt><dd data-k="confirmed">{{ a.confirmed }}</dd>
          <dt>Chờ người nhận lại</dt><dd data-k="pending">{{ a.pending }}</dd>
          <dt>Lần bị lõi từ chối</dt><dd data-k="denied">{{ a.denied }}</dd>
        </dl>
        <h3>Văn thư phải sửa</h3>
        <table class="dx-table">
          <thead><tr><th>Trường</th><th>Giữ nguyên</th><th>Phải sửa</th></tr></thead>
          <tbody>
            <tr v-for="f in a.fields" :key="f.field" :data-field="f.field">
              <td><code>{{ f.field }}</code></td><td>{{ f.kept }}</td><td>{{ rate(f) }}</td>
            </tr>
            <tr v-if="a.fields.length === 0"><td colspan="3" class="dx-meta">Chưa có hồ sơ nào được người nhận lại.</td></tr>
          </tbody>
        </table>
        <h3>Bản mô hình</h3>
        <ul>
          <li v-for="m in a.models" :key="m.model" :data-model="m.model">
            <span :title="m.model">{{ modelText(m.model) }}</span>: {{ m.drafts }} hồ sơ, gần nhất {{ formatVn(m.last_used) }}
          </li>
          <li v-if="a.models.length === 0" class="dx-meta">Tác tử không khai bản mô hình.</li>
        </ul>
        <p v-if="a.models.length > 1" class="dx-meta" data-models-changed>
          Tác tử đã dùng hơn một bản mô hình: kết quả đo chất lượng của bản này không tự áp sang bản kia.
        </p>
      </article>
    </template>
  </section>
</template>
