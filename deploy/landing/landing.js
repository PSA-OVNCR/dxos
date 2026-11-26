// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
//
// Trang chủ công khai "/": đọc đầu cây (STH) mới nhất từ API xác minh công khai (cùng origin, không token) và điền
// vào biên nhận sổ cái. Không thư viện ngoài, không mã nội tuyến (CSP script-src 'self', connect-src 'self').
// Mọi giá trị từ API gán bằng textContent. Không có JavaScript thì trang vẫn đủ nội dung và liên kết.
"use strict";

(function () {
  var box = document.getElementById("so-cai");
  if (!box || !window.fetch) return;

  function field(name) { return box.querySelector('[data-field="' + name + '"]'); }

  function show(state, msg) {
    box.setAttribute("data-state", state);
    if (msg !== undefined) field("msg").textContent = msg;
  }

  function shortHash(hex) {
    return hex.length > 20 ? hex.slice(0, 8) + "…" + hex.slice(-8) : hex;
  }

  function formatTime(ts) {
    var d = new Date(ts);
    if (isNaN(d.getTime())) return ts;
    try {
      return new Intl.DateTimeFormat("vi-VN", {
        timeZone: "Asia/Ho_Chi_Minh", hour: "2-digit", minute: "2-digit",
        day: "2-digit", month: "2-digit", year: "numeric"
      }).format(d);
    } catch (e) {
      return ts;
    }
  }

  function fill(sth) {
    var size = Number(sth.tree_size);
    var root = String(sth.root_hash || "");
    if (!Number.isInteger(size) || size < 0 || !/^[0-9a-f]+$/i.test(root)) {
      show("error", "Máy chủ trả về dữ liệu sổ cái không đúng định dạng.");
      return;
    }
    field("size").textContent = size.toLocaleString("vi-VN");
    var rootEl = field("root");
    rootEl.textContent = shortHash(root.toLowerCase());
    rootEl.setAttribute("title", root.toLowerCase());
    field("ts").textContent = formatTime(String(sth.ts || ""));
    field("key").textContent = "sth-key, phiên bản " + String(sth.key_version);
    show("ok");
  }

  show("loading", "Đang đọc sổ cái…");
  fetch("/verify/v1/sth/latest", { headers: { Accept: "application/json" }, credentials: "omit" })
    .then(function (res) {
      if (res.status === 404) {
        show("empty", "Sổ cái chưa có đầu cây nào được ký. Đầu cây được ký mỗi lần sổ cái được neo công khai.");
        return null;
      }
      if (!res.ok) throw new Error("HTTP " + res.status);
      return res.json();
    })
    .then(function (sth) { if (sth) fill(sth); })
    .catch(function () {
      show("error", "Không đọc được sổ cái lúc này. Tải lại trang sau ít phút.");
    });
})();
