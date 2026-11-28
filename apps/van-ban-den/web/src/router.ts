// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
import { createRouter, createWebHashHistory, type RouterHistory } from 'vue-router'
import ChiDao from './views/ChiDao.vue'
import ChiTiet from './views/ChiTiet.vue'
import DanhSach from './views/DanhSach.vue'
import SoDen from './views/SoDen.vue'

// Router băm (#/...). Chỉ gọi sau auth.init(): xem boot() trong SDK.
export const makeRouter = (history: RouterHistory = createWebHashHistory()) => createRouter({
  history,
  routes: [
    { path: '/', component: DanhSach },
    { path: '/ho-so/:id', component: ChiTiet, props: true },
    { path: '/chi-dao', component: ChiDao },
    { path: '/so-den', component: SoDen },
    { path: '/:rest(.*)*', redirect: '/' },
  ],
})
