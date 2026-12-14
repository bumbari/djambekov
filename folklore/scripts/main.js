(function () {
  var d = document.documentElement;
  var tabs = [].slice.call(document.querySelectorAll('[role=tab]'));

  function setLang(l, store) {
    d.dataset.lang = l;
    tabs.forEach(function (t) {
      var on = t.dataset.l === l;
      t.setAttribute('aria-selected', on);
      t.tabIndex = on ? 0 : -1;
    });
    if (store) { try { localStorage.setItem('lang', l); } catch (e) {} }
  }
  if (tabs.length) {
    setLang(d.dataset.lang || 'ce', false);
    tabs.forEach(function (t, i) {
      t.addEventListener('click', function () { setLang(t.dataset.l, true); });
      t.addEventListener('keydown', function (e) {
        var j = e.key === 'ArrowRight' ? i + 1 : e.key === 'ArrowLeft' ? i - 1 : null;
        if (j === null) return;
        j = (j + tabs.length) % tabs.length;
        tabs[j].focus(); setLang(tabs[j].dataset.l, true); e.preventDefault();
      });
    });
  }

  /* tap a highlighted Chechen word -> small gloss */
  var gl = document.getElementById('gl');
  if (!gl) return;
  var G = JSON.parse(gl.textContent), pop = document.createElement('div'), cur = null;
  pop.id = 'pop'; pop.hidden = true; pop.setAttribute('role', 'dialog');
  document.body.appendChild(pop);

  function close() { pop.hidden = true; if (cur) cur.classList.remove('open'); cur = null; }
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
    pop.hidden = false; w.classList.add('open'); cur = w;
    var r = w.getBoundingClientRect(), x = r.left + window.scrollX, y = r.bottom + window.scrollY + 6;
    var maxX = window.scrollX + d.clientWidth - pop.offsetWidth - 8;
    pop.style.left = Math.max(window.scrollX + 8, Math.min(x, maxX)) + 'px';
    pop.style.top = y + 'px';
  }
  document.addEventListener('click', function (e) {
    var w = e.target.closest && e.target.closest('.w');
    if (w) open(w); else if (!pop.contains(e.target)) close();
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') close();
    if ((e.key === 'Enter' || e.key === ' ') && e.target.classList && e.target.classList.contains('w')) {
      e.preventDefault(); open(e.target);
    }
  });
})();
