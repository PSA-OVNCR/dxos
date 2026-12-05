// SPDX-FileCopyrightText: 2026 PSA_OVNCR
// SPDX-License-Identifier: Apache-2.0
// Trang hướng dẫn: lọc theo vai trò, tìm kiếm, mục lục, phóng to ảnh, đổi giao diện. Tắt JS thì trang vẫn đọc được đầy đủ.
(function () {
  'use strict'
  var root = document.documentElement
  var $ = function (s, e) { return (e || document).querySelector(s) }
  var $$ = function (s, e) { return Array.prototype.slice.call((e || document).querySelectorAll(s)) }
  root.classList.add('js')

  // Giao diện: dùng chung khóa "dxos-theme" với các ứng dụng khi đặt cùng máy chủ
  var KEY = 'dxos-theme'
  var saved = null
  try { saved = sessionStorage.getItem(KEY) } catch (e) { /* trình duyệt chặn lưu trữ */ }
  if (saved) root.setAttribute('data-theme', saved === 'toi' ? 'toi' : 'light')
  var themeBtn = $('#doi-mau')
  function isDark() {
    var t = root.getAttribute('data-theme')
    return t ? t === 'toi' || t === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches
  }
  function nameTheme() { themeBtn.textContent = isDark() ? 'Giao diện sáng' : 'Giao diện tối' }
  themeBtn.hidden = false
  themeBtn.addEventListener('click', function () {
    var dark = !isDark()
    root.setAttribute('data-theme', dark ? 'toi' : 'light')
    try { sessionStorage.setItem(KEY, dark ? 'toi' : 'xanh') } catch (e) { /* bỏ qua */ }
    nameTheme()
  })
  new MutationObserver(nameTheme).observe(root, { attributes: true, attributeFilter: ['data-theme'] })
  nameTheme()

  // Lọc và tìm
  var sel = $('#vai-tro'), box = $('#tim'), empty = $('#khong-co'), menu = $('.muc')
  var tasks = $$('.viec'), links = {}
  $$('.muc li a').forEach(function (a) { links[a.hash.slice(1)] = a })
  function plain(s) { return s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/g, 'd').replace(/\s+/g, ' ') }
  var text = tasks.map(function (t) { return plain(t.textContent) })

  function apply() {
    var r = sel.value, q = plain(box.value).trim(), n = 0
    tasks.forEach(function (t, i) {
      var who = t.getAttribute('data-r').split(' ')
      var byRole = !r || who[0] === '*' || who.indexOf(r) >= 0
      var hit = text[i].indexOf(q) >= 0
      t.hidden = !byRole
      links[t.id].parentNode.hidden = !byRole || !hit
      if (byRole && hit) n++
    })
    $$('.bai > section').forEach(function (s) { s.hidden = !$$('.viec', s).some(function (t) { return !t.hidden }) })
    $$('.muc-nhom').forEach(function (g) { g.hidden = !$$('li', g).some(function (l) { return !l.hidden }) })
    empty.hidden = n > 0
    $$('.vai a').forEach(function (a) {
      if (r && a.getAttribute('data-r') === r) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current')
    })
  }
  sel.addEventListener('change', apply)
  box.addEventListener('input', apply)
  box.addEventListener('keydown', function (e) {
    if (e.key !== 'Enter') return
    var first = $$('.muc li a').filter(function (a) { return !a.parentNode.hidden })[0]
    if (first) first.click()
  })
  $$('.vai a').forEach(function (a) {
    a.addEventListener('click', function () { sel.value = a.getAttribute('data-r'); box.value = ''; apply() })
  })

  // Liên kết tới mục đang bị lọc ẩn: bỏ lọc rồi mới cuộn tới
  function reveal(id) {
    var el = id && document.getElementById(id)
    if (el && el.closest('[hidden]') && el.closest('.bai')) { sel.value = ''; apply(); el.scrollIntoView() }
  }
  document.addEventListener('click', function (e) {
    var a = e.target.closest('a[href^="#"]')
    if (a) reveal(a.hash.slice(1))
  })
  window.addEventListener('hashchange', function () { reveal(location.hash.slice(1)) })

  // Mục lục trên màn hình nhỏ
  var btn = $('.muc-nut')
  function openMenu(on) { menu.classList.toggle('mo-ra', on); btn.setAttribute('aria-expanded', String(on)); $('span', btn).textContent = on ? 'Đóng' : 'Mở'; if (on) menu.scrollIntoView({ behavior: 'auto' }) }
  btn.addEventListener('click', function () { openMenu(!menu.classList.contains('mo-ra')) })
  $('.muc-trong').addEventListener('click', function (e) { if (e.target.closest('a')) openMenu(false) })
  menu.addEventListener('keydown', function (e) { if (e.key === 'Escape') { openMenu(false); btn.focus() } })

  // Đánh dấu mục đang đọc
  var current = null, ticking = false
  function spy() {
    ticking = false
    var on = null
    for (var i = 0; i < tasks.length; i++) {
      if (tasks[i].hidden || !tasks[i].offsetParent) continue
      if (tasks[i].getBoundingClientRect().top <= 140) on = tasks[i]; else break
    }
    var a = on && links[on.id]
    if (a === current) return
    if (current) current.removeAttribute('aria-current')
    current = a
    if (!a) return
    a.setAttribute('aria-current', 'true')
    if (menu.scrollHeight > menu.clientHeight) {
      var top = a.getBoundingClientRect().top - menu.getBoundingClientRect().top
      if (top < 60 || top > menu.clientHeight - 60) menu.scrollTop += top - menu.clientHeight / 2
    }
  }
  window.addEventListener('scroll', function () { if (!ticking) { ticking = true; requestAnimationFrame(spy) } }, { passive: true })

  // Sao chép mẫu; trình duyệt không cho thì bôi đen sẵn để người dùng tự chép
  $$('.mau').forEach(function (m) {
    var b = $('button', m), pre = $('pre', m)
    b.hidden = false
    b.addEventListener('click', function () {
      function pick() {
        var g = document.createRange(); g.selectNodeContents(pre)
        var s = getSelection(); s.removeAllRanges(); s.addRange(g)
        b.textContent = 'Đã bôi đen, bấm Ctrl+C'
      }
      try { navigator.clipboard.writeText(pre.textContent).then(function () { b.textContent = 'Đã sao chép' }, pick) } catch (e) { pick() }
    })
  })

  // Phóng to ảnh
  var dlg = $('.to'), stage = $('.to-anh'), title = $('.to-dau p')
  if (dlg && dlg.showModal) {
    document.addEventListener('click', function (e) {
      var a = e.target.closest('figure .anh')
      if (!a || e.ctrlKey || e.metaKey || e.shiftKey) return
      e.preventDefault()
      var c = document.createElement('div')
      c.className = a.className
      c.innerHTML = a.innerHTML
      var img = $('img', c), w = Number(img.getAttribute('width')), h = Number(img.getAttribute('height'))
      // Vừa khung khi đủ chỗ; màn hình nhỏ thì giữ cỡ thật để đọc được chữ và kéo để xem
      var z = Math.min(1.5, Math.max(1, (window.innerWidth - 64) / w))
      img.loading = 'eager'
      img.style.width = Math.round(w * z) + 'px'
      img.style.height = Math.round(h * z) + 'px'
      stage.replaceChildren(c)
      title.textContent = $('figcaption', a.parentNode).textContent
      dlg.showModal()
      var m = $('i', c)
      // Ảnh rộng hơn màn hình: mở ngay tại ô đánh dấu đầu tiên
      stage.scrollTo(m ? m.offsetLeft - 40 : 0, m ? m.offsetTop - 120 : 0)
    })
    $('button', dlg).addEventListener('click', function () { dlg.close() })
    stage.addEventListener('click', function (e) { if (e.target === stage) dlg.close() })
  }

  apply()
  reveal(location.hash.slice(1))
  spy()
})()
