<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
<script setup lang="ts">
// Xác thực văn bản điện tử đến (Nghị định 30/2020/NĐ-CP, Điều 21 khoản 2 điểm a): tệp văn thư nhận được có đúng
// là tệp nơi gửi đã niêm phong không. Tự kiểm khi hồ sơ có liên kết đối soát của chính máy chủ này; liên kết của
// hệ thống khác thì đưa đường dẫn để văn thư mở trang đối soát của nơi gửi (src/doiSoat.ts).
import { formatVn, type AttachmentItem, type DxRecord } from 'dxos-sdk-js'
import { useSession } from 'dxos-sdk-js/vue'
import { computed, ref, watch } from 'vue'
import { checkIncoming, LINK_FIELD, parseSealRef, type Outcome } from '../doiSoat'

const props = defineProps<{ record: DxRecord; files: AttachmentItem[] }>()
const { client } = useSession()
const link = computed(() => {
  const v = props.record.data[LINK_FIELD]
  return typeof v === 'string' ? v.trim() : ''
})
const sealRef = computed(() => (link.value ? parseSealRef(link.value) : null))
const outcome = ref<Outcome | null>(null)
const busy = ref(false)

const TEXT: Record<Outcome['kind'], { tone: 'ok' | 'bad' | 'wait'; title: string; note: string }> = {
  match: { tone: 'ok', title: 'Khớp: tệp nhận được đúng là tệp nơi gửi đã niêm phong, nguyên vẹn.', note: '' },
  mismatch: {
    tone: 'bad', title: 'Không khớp: tệp nhận được không phải tệp đã niêm phong (có thể đã bị sửa hoặc nhầm tệp).',
    note: 'Không trình. Báo người có trách nhiệm và thông báo cho nơi gửi (Nghị định 30/2020, Điều 21 khoản 2 điểm b).',
  },
  revoked: {
    tone: 'bad', title: 'Niêm phong này đã bị nơi gửi thu hồi.',
    note: 'Không dùng làm căn cứ. Hỏi lại nơi gửi trước khi trình.',
  },
  'not-found': { tone: 'bad', title: 'Không tìm thấy niêm phong này trên cổng đối soát.', note: 'Kiểm lại liên kết với nơi gửi.' },
  invalid: { tone: 'bad', title: 'Cổng đối soát báo chữ ký hoặc sổ cái của niêm phong này không đạt.', note: 'Không trình; báo quản trị viên.' },
  pending: { tone: 'wait', title: 'Niêm phong đang được hoàn tất.', note: 'Thử lại sau ít phút.' },
  unavailable: { tone: 'wait', title: 'Chưa kiểm được.', note: 'Cổng đối soát chưa trả lời; thử lại sau.' },
  'no-file': { tone: 'wait', title: 'Chưa có tệp sạch để kiểm.', note: 'Tệp phải qua quét mã độc (Sạch) trước.' },
}
const shown = computed(() => (outcome.value ? TEXT[outcome.value.kind] : null))
const sealFacts = computed(() => (outcome.value && 'issuer' in outcome.value ? outcome.value : null))

async function check(): Promise<void> {
  const r = sealRef.value
  if (!r?.local) return
  busy.value = true
  try {
    outcome.value = await checkIncoming(client, r, props.files)
  } catch {
    outcome.value = { kind: 'unavailable' }
  } finally {
    busy.value = false
  }
}

// Kiểm lại mỗi khi liên kết hoặc danh sách tệp đổi (văn thư dán liên kết rồi lưu, hoặc tệp vừa quét xong).
watch(() => [link.value, props.files.map((f) => `${f.upload_id}:${f.status}`).join()], () => {
  outcome.value = null
  void check()
}, { immediate: true })
</script>

<template>
  <section aria-labelledby="vbd-xt-h">
    <h2 id="vbd-xt-h">Xác thực văn bản đến</h2>
    <p v-if="!link" class="dx-meta">
      Hồ sơ chưa có liên kết đối soát. Nếu nơi gửi niêm phong văn bản bằng DX-OS, dán liên kết đối soát (hoặc mã niêm phong)
      của văn bản vào ô "Liên kết đối soát của nơi gửi" rồi lưu: ứng dụng sẽ kiểm tệp nhận được có đúng là tệp đã niêm phong.
    </p>
    <p v-else-if="!sealRef" class="dx-problem" role="alert">
      Liên kết đối soát không đúng dạng (cần <code>https://&lt;máy chủ&gt;/apps/verify/#&lt;mã&gt;</code> hoặc mã niêm phong 26 ký tự).
    </p>
    <div v-else-if="!sealRef.local" class="dx-incoming" data-tone="wait">
      <p><strong>Niêm phong do hệ thống khác cấp ({{ sealRef.host }}).</strong></p>
      <p class="dx-meta">Ứng dụng chỉ tự kiểm niêm phong của máy chủ này. Mở trang đối soát của nơi gửi và chọn tệp văn bản nhận được để kiểm.</p>
      <p><a :href="sealRef.url" target="_blank" rel="noopener noreferrer">Mở trang đối soát của {{ sealRef.host }}</a></p>
    </div>
    <template v-else>
      <p v-if="busy" role="status">Đang kiểm với cổng đối soát…</p>
      <div v-else-if="shown" class="dx-incoming" :data-tone="shown.tone" role="status">
        <p><strong>{{ shown.title }}</strong></p>
        <p v-if="shown.note">{{ shown.note }}</p>
        <dl v-if="sealFacts">
          <dt>Nơi niêm phong</dt><dd>{{ sealFacts.issuer }}</dd>
          <dt>Thời điểm</dt><dd>{{ sealFacts.issuedAt ? formatVn(sealFacts.issuedAt) : '—' }}</dd>
          <template v-for="[label, value] in sealFacts.fields" :key="label">
            <dt>{{ label }}</dt><dd>{{ value }}</dd>
          </template>
        </dl>
        <p class="dx-meta">
          Kiểm nhanh qua cổng đối soát của máy chủ.
          <a :href="sealRef.url" target="_blank" rel="noopener noreferrer">Trang đối soát</a> tự kiểm cả chữ ký trên trình duyệt.
        </p>
      </div>
      <button v-if="!busy" type="button" class="dx-no-print" @click="check">Kiểm lại</button>
    </template>
  </section>
</template>
