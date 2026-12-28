(function () {
  var d = document.documentElement;
  var tabs = [].slice.call(document.querySelectorAll('[role=tab]'));

  function setLang(l) {
    d.dataset.lang = l;
    tabs.forEach(function (t) {
      var on = t.dataset.l === l;
      t.setAttribute('aria-selected', on);
      t.tabIndex = on ? 0 : -1;
    });
  }
  function save() { try { localStorage.setItem('lang', d.dataset.lang); } catch (e) {} }
  /* switch language, keeping the same variant in view */
  function pick(l) {
    var at = [].find.call(document.querySelectorAll('#p-' + d.dataset.lang + ' .song'),
      function (s) { var r = s.getBoundingClientRect(); return r.top < 80 && r.bottom > 80; });
    setLang(l); save();
    var to = at && document.getElementById(at.id.replace(/^\w+/, l));
    if (to) to.scrollIntoView();
  }
  var box = document.querySelector('.search');
  if (box) box.addEventListener('input', function () {
    function norm(s) { return s.toLowerCase().replace(/[1il|\u04cf]/g, '\u04cf').replace(/ё/g, 'е'); }
    var q = norm(box.value.trim()), list = document.querySelector('[data-filter]');
    [].forEach.call(list.children, function (c) {
      c.hidden = list.tagName === 'OL' ? !q || norm(c.textContent).indexOf(q) < 0 : norm(c.textContent).indexOf(q) < 0;
    });
    var book = document.querySelector('.toc.book'); if (book) book.hidden = !!q;
  });
  if (tabs.length) {
    setLang(d.dataset.lang || 'ce');
    tabs.forEach(function (t, i) {
      t.addEventListener('click', function () { pick(t.dataset.l); });
      t.addEventListener('keydown', function (e) {
        var j = e.key === 'ArrowRight' ? i + 1 : e.key === 'ArrowLeft' ? i - 1 : null;
        if (j === null) return;
        j = (j + tabs.length) % tabs.length;
        tabs[j].focus(); pick(tabs[j].dataset.l); e.preventDefault();
      });
    });
  }

  /* tap a highlighted Chechen word -> small gloss */
  var gl = document.getElementById('gl');
  if (!gl) return;
  var G = JSON.parse(gl.textContent), pop = document.createElement('div'), cur = null;
  pop.id = 'pop'; pop.hidden = true; pop.setAttribute('role', 'dialog'); pop.setAttribute('aria-label', 'Перевод слова'); pop.tabIndex = -1;
  document.body.appendChild(pop);

  function close() { pop.hidden = true; if (cur) { cur.classList.remove('open'); cur.setAttribute('aria-expanded', 'false'); } cur = null; }
  function open(w) {
    if (cur === w) return close();
    close();
    var e = G[w.dataset.g]; if (!e) return;
    pop.textContent = '';
    var hw = document.createElement('div'); hw.className = 'hw'; hw.lang = 'ce';
    hw.textContent = e.hw.join(', ');
    var gr = [];
    if (e.pl) gr.push('мн. ' + e.pl);
    if (e.cls) gr.push('кл. ' + e.cls);
    var ru = document.createElement('div'); ru.lang = 'ru'; ru.textContent = e.ru;
    var en = document.createElement('div'); en.lang = 'en'; en.className = 'en'; en.textContent = e.en;
    pop.appendChild(hw);
    if (gr.length) { var g = document.createElement('div'); g.className = 'gr'; g.textContent = gr.join('; '); pop.appendChild(g); }
    pop.appendChild(ru); pop.appendChild(en);
    pop.hidden = false; w.classList.add('open'); w.setAttribute('aria-expanded', 'true'); cur = w;
    var r = w.getBoundingClientRect(), x = r.left + window.scrollX, y = r.bottom + window.scrollY + 6;
    var maxX = window.scrollX + d.clientWidth - pop.offsetWidth - 8;
    pop.style.left = Math.max(window.scrollX + 8, Math.min(x, maxX)) + 'px';
    pop.style.top = y + 'px';
    pop.focus({ preventScroll: true });
  }
  document.addEventListener('click', function (e) {
    var w = e.target.closest && e.target.closest('.w');
    if (w) open(w); else if (!pop.contains(e.target)) close();
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && cur) { var back = cur; close(); back.focus(); }
    if ((e.key === 'Enter' || e.key === ' ') && e.target.classList && e.target.classList.contains('w')) {
      e.preventDefault(); open(e.target);
    }
  });
})();
