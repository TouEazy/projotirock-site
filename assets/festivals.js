// Page Festivals : carte + liste filtrable (statut, mois, département, recherche).
(function () {
  var norm = function (s) { return String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase(); };
  var $ = function (id) { return document.getElementById(id); };
  var MOIS = ['janvier','février','mars','avril','mai','juin','juillet','août','septembre','octobre','novembre','décembre'];
  var fmt = function (iso) { var p = iso.split('-'); return +p[2] + ' ' + MOIS[+p[1] - 1] + ' ' + p[0]; };
  var FR = [[42.3, -4.8], [51.1, 8.2]];
  var map = L.map('map', {scrollWheelZoom: false, minZoom: 4, maxZoom: 11, zoomSnap: 0.25, attributionControl: false});
  map.fitBounds(FR);
  // Molette = défiler la page ; Ctrl + molette (ou pincer sur pavé tactile) = zoomer la carte.
  map.getContainer().addEventListener('wheel', function (e) {
    if (!e.ctrlKey && !e.metaKey) return;
    e.preventDefault();
    map.setZoomAround(map.mouseEventToContainerPoint(e), map.getZoom() + (e.deltaY < 0 ? 0.5 : -0.5));
  }, {passive: false});

  var ALL = [], base, st = {s: 'Actif', m: null, dep: null, q: '', n: 60};
  var dots = L.layerGroup();

  function rows() {
    var q = norm(st.q);
    return ALL.filter(function (f) {
      return (!st.s || f.s === st.s) && (!st.m || f.m === st.m) && (!st.dep || f.d === st.dep) &&
             (!q || norm(f.n + ' ' + (f.v || '') + ' ' + (f.st || '')).indexOf(q) > -1);
    }).sort(function (a, b) {
      // les prochaines éditions connues d'abord, puis par mois habituel, puis par nom
      if (!!a.p !== !!b.p) return a.p ? -1 : 1;
      if (a.p && b.p) return a.p < b.p ? -1 : 1;
      var cur = new Date().getMonth(), rel = function (m) { var i = MOIS.indexOf(m); return i < 0 ? 99 : (i - cur + 12) % 12; };
      var ma = rel(a.m), mb = rel(b.m);
      if (ma !== mb) return ma - mb;
      return norm(a.n) < norm(b.n) ? -1 : 1;
    });
  }
  function draw() {
    var r = rows(), c = base.color, esc = base.esc;
    base.refresh();
    dots.clearLayers();
    r.forEach(function (f) {
      if (f.la == null) return;
      L.circleMarker([f.la, f.lo], {radius: 7, color: c('bg'), weight: 1.5, fillColor: f.s === 'Actif' ? c('red') : c('mute'), fillOpacity: .9})
        .bindTooltip(esc(f.n) + (f.v ? ' · ' + esc(f.v) : ''), {className: 'cityTip', direction: 'top'})
        .bindPopup(card(f, true)).addTo(dots);
    });
    var title = st.dep ? (base.names[st.dep] || st.dep) + ' (' + st.dep + ')' : (st.m ? 'En ' + st.m : (st.s ? 'Festivals actifs' : 'Tous les festivals'));
    $('selT').textContent = title + ' · ' + r.length;
    $('reset').hidden = !(st.m || st.dep || st.q || st.s !== 'Actif');
    $('list').innerHTML = r.length ? r.slice(0, st.n).map(function (f) { return '<li class="fest">' + card(f) + '</li>'; }).join('')
                                   : '<li class="muted">Aucun festival ne correspond.</li>';
    $('more').hidden = r.length <= st.n;
    $('more').textContent = 'Afficher plus (' + (r.length - st.n) + ')';
    [].forEach.call(document.querySelectorAll('#stat .chip'), function (b) { b.setAttribute('aria-pressed', b.dataset.s === st.s); });
    [].forEach.call(document.querySelectorAll('#months .chip'), function (b) { b.setAttribute('aria-pressed', b.dataset.m === st.m); });
  }
  function card(f, popup) {
    var esc = base.esc;
    var when = f.p ? '<b class="next">Prochaine édition : ' + esc(fmt(f.p)) + '</b>' : (f.m ? 'Habituellement en ' + esc(f.m) : '');
    var name = f.u ? '<a href="' + esc(f.u) + '" rel="noopener">' + esc(f.n) + ' ↗</a>' : esc(f.n);
    return '<div class="fcard"><span class="fn">' + name + '</span>' +
      '<span class="fm">' + esc(f.v || '') + (f.d ? ' (' + esc(f.d) + ')' : '') + (f.st ? ' · ' + esc(f.st) : '') + '</span>' +
      '<span class="fm">' + when + (f.s !== 'Actif' ? ' <i class="tagv">' + esc(f.s) + '</i>' : '') + '</span>' +
      (popup && f.y ? '<span class="fm">Vu en ' + esc(f.y) + '</span>' : '') + '</div>';
  }

  $('stat').addEventListener('click', function (e) { var b = e.target.closest('[data-s]'); if (!b) return; st.s = b.dataset.s; st.n = 60; draw(); });
  $('months').addEventListener('click', function (e) { var b = e.target.closest('[data-m]'); if (!b) return; st.m = st.m === b.dataset.m ? null : b.dataset.m; st.n = 60; draw(); });
  var t; $('q').addEventListener('input', function (e) { clearTimeout(t); t = setTimeout(function () { st.q = e.target.value; st.n = 60; draw(); }, 150); });
  $('reset').addEventListener('click', function () { st = {s: 'Actif', m: null, dep: null, q: '', n: 60}; $('q').value = ''; draw(); map.fitBounds(FR); });
  $('more').addEventListener('click', function () { st.n += 60; draw(); });

  Promise.all([fetch('/assets/fond-carte.json').then(function (r) { return r.json(); }), fetch('/assets/festivals.json').then(function (r) { return r.json(); })])
    .then(function (res) {
      base = window.projoBase(map, res[0], function (c) { st.dep = st.dep === c ? null : c; st.n = 60; draw(); }, function (c) { return st.dep === c; });
      dots.addTo(map);
      ALL = res[1]; draw();
    })
    .catch(function () { $('list').innerHTML = '<li class="muted">Impossible de charger les festivals.</li>'; });
})();
