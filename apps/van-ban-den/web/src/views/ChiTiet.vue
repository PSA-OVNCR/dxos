<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
<script setup lang="ts">
// Một văn bản đến: văn thư kiểm tra xác thực (liên kết đối soát của nơi gửi), sửa các trường (đề xuất của trợ lý AI hiện
// kèm cảnh báo), ghi đơn vị nhận và hạn giải quyết, rà dữ liệu cá nhân, rồi trình. Khi không sửa được thì các trường
// hiện ở dạng chỉ đọc. Còn trống trường mà bước chỉ đạo đòi thì chưa trình được (lõi kiểm cả khi lãnh đạo trả lại).
// Khi văn thư lưu, ghi chú của trợ lý được xóa: từ đó nội dung là của người. Mọi quyết định thật do lõi.
import { formatVn, formatVnDate, hasRole, missingRequired, pdfFileName, saveBlob, type AttachmentItem, type DxRecord, type ObjectVariant } from 'dxos-sdk-js'
import { LineagePanel, PiiFileStatus, PiiPanel, ProblemMessage, RecordForm, SealPanel, useSession } from 'dxos-sdk-js/vue'
import { computed, onMounted, ref } from 'vue'
import XacThucDen from '../components/XacThucDen.vue'
import { AI_NOTE, APP, COL, ordered } from '../session'

const props = defineProps<{ id: string }>()
const { client, roles, view } = useSession()
const col = computed(() => view.value!.collections[COL]!)
const editable = computed(() => {
  const fields = Object.fromEntries(ordered(Object.entries(col.value.fields)).filter(([name]) => name !== AI_NOTE))
  return { ...col.value, fields }
})
const record = ref<DxRecord | null>(null)
const files = ref<AttachmentItem[]>([])
const error = ref<unknown>(null)
const notice = ref('')
const aiNote = computed(() => {
  const v = record.value?.data[AI_NOTE]
  return typeof v === 'string' ? v : ''
})
/**
 * Người được sửa theo manifest, khi hồ sơ không nằm trong quy trình và chưa niêm phong: nháp, hoặc lãnh đạo vừa trả lại
 * (`ended:rejected`) để văn thư bổ sung rồi trình lại. Chỉ để ẩn/hiện; lõi vẫn kiểm.
 */
const canEdit = computed(() => {
  const r = record.value
  if (!r || r.wf_state === 'running' || r.seal_state !== 'NONE') return false
  return col.value.access.update.some((who) => (who === 'owner' ? r.is_owner : roles.value.includes(who.slice('role:'.length))))
})
/** Nhãn các trường bước chỉ đạo đòi mà còn trống: trình lúc này thì lãnh đạo không đồng ý, cũng không trả lại được. */
const missing = computed(() => (record.value && view.value
  ? missingRequired(view.value, COL, record.value.data).map((f) => col.value.fields[f]?.label ?? f)
  : []))
/** Không thuộc `reveal_roles` thì máy chủ chắc chắn từ chối bản gốc của tệp có dữ liệu cá nhân: không bày nút đó. */
const canReveal = computed(() => hasRole(roles.value, view.value?.policies.pii.reveal_roles))
const downloading = ref(false)
const downloadError = ref<unknown>(null)

function show(type: string, v: unknown): string {
  if (v === undefined || v === null || v === '') return '—'
  return (type === 'date' ? formatVnDate(String(v)) : null) ?? String(v)
}

async function load(): Promise<void> {
  record.value = await client.get(APP, COL, props.id)
  files.value = await client.attachments(APP, COL, props.id)
}

async function act(job: () => Promise<unknown>, done = ''): Promise<void> {
  error.value = null
  notice.value = ''
  try {
    await job()
    await load()
    notice.value = done
  } catch (e) {
    error.value = e
  }
}

const save = (data: Record<string, unknown>): Promise<void> =>
  act(() => client.patch(APP, COL, props.id, { ...data, [AI_NOTE]: '' }),
    aiNote.value ? 'Đã lưu. Đề xuất của trợ lý AI đã được người xác nhận.' : 'Đã lưu.')
const submit = (): Promise<void> => act(() => client.start(APP, COL, props.id), 'Đã trình lãnh đạo.')

/** Tải bản gốc hoặc bản che của một tệp; một lần gọi, lỗi của máy chủ hiện ngay trên danh sách tệp. */
async function download(f: AttachmentItem, index: number, variant: ObjectVariant): Promise<void> {
  if (downloading.value || !f.sha256) return
  downloading.value = true
  downloadError.value = null
  try {
    const blob = await client.downloadObject(f.sha256, variant)
    saveBlob(blob, pdfFileName(record.value?.data.so_den, props.id, files.value.length > 1 ? index + 1 : undefined, variant))
  } catch (e) {
    downloadError.value = e
  } finally {
    downloading.value = false
  }
}

onMounted(() => act(async () => {}))
</script>

<template>
  <ProblemMessage :error="error" />
  <p v-if="notice" role="status">{{ notice }}</p>
  <template v-if="record">
    <h1>Văn bản đến {{ record.data.so_den ?? '' }}</h1>
    <div v-if="aiNote" class="dx-ai-note" role="note">
      <p><strong>Đề xuất của trợ lý AI, chưa được người xác nhận.</strong></p>
      <p class="dx-meta">{{ aiNote }}</p>
    </div>
    <p class="dx-meta">Cập nhật {{ formatVn(record.updated_at) }}</p>
    <RecordForm v-if="canEdit" :key="record.version" :view="editable" :model-value="record.data" mode="edit" @submit="save" />
    <dl v-else class="dx-fields">
      <template v-for="(f, name) in editable.fields" :key="name">
        <dt>{{ f.label ?? name }}</dt>
        <dd>{{ show(f.type, record.data[name]) }}</dd>
      </template>
    </dl>
    <div v-if="canEdit" class="dx-actions">
      <button type="button" :disabled="!!aiNote || missing.length > 0" @click="submit">Trình lãnh đạo</button>
      <span v-if="aiNote" class="dx-meta">Lưu (xác nhận) các trường trước khi trình.</span>
      <span v-else-if="missing.length" class="dx-meta" data-missing>Điền {{ missing.join(', ') }} trước khi trình.</span>
    </div>
    <PiiPanel :app="APP" :col="COL" :record="record" :collection="col" :files="files" @changed="act(async () => {})" />
    <section aria-labelledby="vbd-files-h">
      <h2 id="vbd-files-h">Tệp văn bản</h2>
      <ProblemMessage :error="downloadError" />
      <p v-if="files.length === 0">Chưa có tệp nào.</p>
      <ul v-else class="dx-files">
        <li v-for="(f, i) in files" :key="f.upload_id">
          <p>Tệp {{ i + 1 }} · {{ f.status === 'CLEAN' ? 'Sạch' : f.status }}</p>
          <PiiFileStatus :item="f" :busy="downloading" :can-reveal="canReveal" @download="(v) => download(f, i, v)" />
        </li>
      </ul>
    </section>
    <XacThucDen :record="record" :files="files" />
    <SealPanel v-if="record.seal_state !== 'NONE'" :app="APP" :col="COL" :record="record" @changed="act(async () => {})" />
    <LineagePanel :app="APP" :col="COL" :record="record" />
  </template>
</template>
