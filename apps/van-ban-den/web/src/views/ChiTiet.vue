<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
<script setup lang="ts">
// Một văn bản đến: văn thư kiểm tra xác thực (liên kết đối soát của nơi gửi), sửa các trường (đề xuất của trợ lý AI hiện
// kèm cảnh báo), ghi đơn vị nhận và hạn giải quyết, rà dữ liệu cá nhân, rồi trình.
// Khi văn thư lưu, ghi chú của trợ lý được xóa: từ đó nội dung là của người. Mọi quyết định thật do lõi.
import { formatVn, type AttachmentItem, type DxRecord } from 'dxos-sdk-js'
import { LineagePanel, PiiFileStatus, PiiPanel, ProblemMessage, RecordForm, SealPanel, useSession } from 'dxos-sdk-js/vue'
import { computed, onMounted, ref } from 'vue'
import XacThucDen from '../components/XacThucDen.vue'
import { AI_NOTE, APP, COL, ordered } from '../session'

const props = defineProps<{ id: string }>()
const { client, view } = useSession()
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
const isDraft = computed(() => !!record.value && !record.value.wf_state && record.value.seal_state === 'NONE')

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
  act(() => client.patch(APP, COL, props.id, { ...data, [AI_NOTE]: '' }), 'Đã lưu. Đề xuất của trợ lý AI đã được người xác nhận.')
const submit = (): Promise<void> => act(() => client.start(APP, COL, props.id), 'Đã trình lãnh đạo.')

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
    <RecordForm v-if="isDraft" :key="record.version" :view="editable" :model-value="record.data" mode="edit" @submit="save" />
    <div v-if="isDraft" class="dx-actions">
      <button type="button" :disabled="!!aiNote" @click="submit">Trình lãnh đạo</button>
      <span v-if="aiNote" class="dx-meta">Lưu (xác nhận) các trường trước khi trình.</span>
    </div>
    <PiiPanel :app="APP" :col="COL" :record="record" :collection="col" :files="files" @changed="act(async () => {})" />
    <section aria-labelledby="vbd-files-h">
      <h2 id="vbd-files-h">Tệp văn bản</h2>
      <p v-if="files.length === 0">Chưa có tệp nào.</p>
      <ul v-else class="dx-files">
        <li v-for="(f, i) in files" :key="f.upload_id">
          <p>Tệp {{ i + 1 }} · {{ f.status === 'CLEAN' ? 'Sạch' : f.status }}</p>
          <PiiFileStatus :item="f" :can-reveal="false" />
        </li>
      </ul>
    </section>
    <XacThucDen :record="record" :files="files" />
    <SealPanel v-if="record.seal_state !== 'NONE'" :app="APP" :col="COL" :record="record" @changed="act(async () => {})" />
    <LineagePanel :app="APP" :col="COL" :record="record" />
  </template>
</template>
