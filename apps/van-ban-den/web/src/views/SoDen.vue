<!--
SPDX-FileCopyrightText: 2026 PSA_OVNCR
SPDX-License-Identifier: Apache-2.0
-->
<script setup lang="ts">
// Sổ đăng ký văn bản đến. Nghị định 30/2020/NĐ-CP, Điều 22 khoản 3 điểm b: văn bản đến đăng ký vào Hệ thống phải
// được in ra giấy đầy đủ các trường thông tin theo mẫu sổ, ký nhận và đóng sổ. Chỉ hiển thị; in bằng hộp thoại in
// của trình duyệt (CSS @media print của SDK ẩn thanh điều hướng).
import { ProblemMessage, useSession } from 'dxos-sdk-js/vue'
import { computed, onMounted, ref, useId } from 'vue'
import { COL, APP } from '../session'
import { REGISTER_FIELDS, registerRows } from '../status'
import type { DxRecord } from 'dxos-sdk-js'

const { client, view } = useSession()
const records = ref<DxRecord[]>([])
const error = ref<unknown>(null)
const loading = ref(true)
const year = ref('')
const yearId = useId()

const label = (name: string): string => view.value?.collections[COL]?.fields[name]?.label ?? name
const rows = computed(() => registerRows(records.value))
const years = computed(() => [...new Set(rows.value.map((r) => r.nam).filter((n): n is number => n !== null))].sort((a, b) => b - a))
const shown = computed(() => (year.value === '' ? rows.value : rows.value.filter((r) => String(r.nam) === year.value)))

onMounted(async () => {
  try {
    records.value = await client.listAll(APP, COL)
  } catch (e) {
    error.value = e
  }
  loading.value = false
})

function print(): void {
  window.print()
}
</script>

<template>
  <div class="dx-toolbar">
    <h1>Sổ đăng ký văn bản đến</h1>
    <button type="button" class="dx-no-print" @click="print">In sổ</button>
  </div>
  <p class="dx-meta">
    Số đến do lõi cấp liên tiếp trong năm ngay khi hồ sơ được tạo (Nghị định 30/2020, Điều 22 khoản 2). Bản in để văn thư ký nhận và đóng sổ.
  </p>
  <ProblemMessage :error="error" />
  <p v-if="loading" role="status">Đang tải…</p>
  <template v-else-if="!error">
    <p v-if="rows.length === 0">Chưa có văn bản đến nào.</p>
    <template v-else>
      <div class="dx-field dx-no-print dx-register-filter">
        <label :for="yearId">Năm</label>
        <select :id="yearId" v-model="year" name="nam">
          <option value="">Tất cả các năm</option>
          <option v-for="y in years" :key="y" :value="String(y)">{{ y }}</option>
        </select>
      </div>
      <div class="dx-scroll">
        <table class="dx-table dx-register">
          <thead>
            <tr>
              <th scope="col">{{ label('so_den') }}</th>
              <th scope="col">Ngày đến</th>
              <th v-for="f in REGISTER_FIELDS" :key="f" scope="col">{{ label(f) }}</th>
              <th scope="col">Trạng thái</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in shown" :key="`${r.nam}-${r.so_den}`">
              <td>{{ r.so_den }}</td>
              <td>{{ r.ngay_den }}</td>
              <td v-for="(c, i) in r.cells" :key="i">{{ c }}</td>
              <td>{{ r.trang_thai }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </template>
</template>
