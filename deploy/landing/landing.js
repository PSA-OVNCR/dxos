// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
//
// Trang chủ công khai "/". Hai việc, không thư viện ngoài, không mã nội tuyến (CSP script-src 'self', connect-src 'self'):
// 1. Ô tra cứu: chuẩn hóa mã niêm phong (26 ký tự base32: A–Z, 2–7) rồi mở cổng đối soát ở /apps/verify/#<mã>, vì cổng
//    đọc mã từ phần "#" của URL. Không có JavaScript thì form vẫn mở được cổng đối soát (GET /apps/verify/).
// 2. Sổ cái: đọc đầu cây (STH) mới nhất từ API xác minh công khai cùng origin, gán giá trị bằng textContent.
"use strict";

(function () {
  var SEAL_ID = /^[A-Z2-7]{26}$/;

  // ---- Giao diện màu: Văn phòng (mặc định), Hồng, Trắng đen, Tối ----
  // Cùng khóa sessionStorage với các ứng dụng (sdk/js/src/vue/theme.ts) nên lựa chọn dùng chung trên cùng origin.
  var THEME_KEY = "dxos-theme";
  var THEMES = ["xanh", "hong", "den", "toi"];

  function readTheme() {
    try {
      var v = window.sessionStorage.getItem(THEME_KEY);
      if (THEMES.indexOf(v) >= 0) return v;
    } catch (e) { /* sessionStorage bị chặn: dùng mặc định */ }
    return "xanh";
  }

  function applyTheme(id, remember) {
    if (THEMES.indexOf(id) < 0) id = "xanh";
    document.documentElement.setAttribute("data-theme", id);
    if (remember) {
      try { window.sessionStorage.setItem(THEME_KEY, id); } catch (e) { /* chỉ đổi trong phiên */ }
    }
    var radios = document.querySelectorAll('#giao-dien input[name="theme"]');
    for (var i = 0; i < radios.length; i++) radios[i].checked = radios[i].value === id;
  }

  applyTheme(readTheme(), false);
  var picker = document.getElementById("giao-dien");
  if (picker) {
    picker.addEventListener("change", function (ev) {
      if (ev.target && ev.target.name === "theme") applyTheme(ev.target.value, true);
    });
  }

  // ---- Ô tra cứu mã niêm phong ----
  var form = document.getElementById("tim-ma");
  var input = document.getElementById("ma-niem-phong");
  var error = document.getElementById("tim-ma-loi");

  function sealFrom(text) {
    var raw = String(text || "").trim();
    var hash = raw.indexOf("#");
    if (hash >= 0) raw = raw.slice(hash + 1);          // dán cả liên kết đối soát cũng được
    return raw.replace(/[\s-]/g, "").toUpperCase();
  }

  if (form && input && error) {
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var id = sealFrom(input.value);
      if (id === "") {
        error.textContent = "Nhập mã niêm phong trước khi tra cứu.";
        input.focus();
        return;
      }
      if (!SEAL_ID.test(id)) {
        error.textContent = "Mã niêm phong không đúng dạng: cần 26 ký tự gồm chữ A–Z và số 2–7.";
        input.setAttribute("aria-invalid", "true");
        input.focus();
        return;
      }
      error.textContent = "";
      input.removeAttribute("aria-invalid");
      window.location.assign("/apps/verify/#" + id);
    });
    input.addEventListener("input", function () {
      if (error.textContent) {
        error.textContent = "";
        input.removeAttribute("aria-invalid");
      }
    });
  }

  // ---- Sổ cái công khai ----
  var box = document.getElementById("so-cai");
  if (!box || !window.fetch) return;

  function field(name) { return box.querySelector('[data-field="' + name + '"]'); }

  function show(state, badge, msg) {
    box.setAttribute("data-state", state);
    field("badge").textContent = badge;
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
      show("error", "Lỗi dữ liệu", "Máy chủ trả về dữ liệu sổ cái không đúng định dạng.");
      return;
    }
    field("size").textContent = size.toLocaleString("vi-VN");
    var rootEl = field("root");
    rootEl.textContent = shortHash(root.toLowerCase());
    rootEl.setAttribute("title", root.toLowerCase());
    field("ts").textContent = formatTime(String(sth.ts || ""));
    field("key").textContent = "sth-key, phiên bản " + String(sth.key_version);
    show("ok", "Đã ký số");
  }

  show("loading", "Đang đọc", "Đang đọc sổ cái…");
  fetch("/verify/v1/sth/latest", { headers: { Accept: "application/json" }, credentials: "omit" })
    .then(function (res) {
      if (res.status === 404) {
        show("empty", "Chưa có đầu cây",
          "Sổ cái chưa có đầu cây nào được ký. Đầu cây được ký mỗi lần sổ cái được neo công khai.");
        return null;
      }
      if (!res.ok) throw new Error("HTTP " + res.status);
      return res.json();
    })
    .then(function (sth) { if (sth) fill(sth); })
    .catch(function () {
      show("error", "Không đọc được", "Không đọc được sổ cái lúc này. Tải lại trang sau ít phút.");
    });
})();
