// Page Lieux : carte + liste filtrable (type, département, recherche).
(function () {
  var norm = function (s) { return String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase(); };
  var $ = function (id) { return document.getElementById(id); };
  var FR = [[42.3, -4.8], [51.1, 8.2]];
  var map = L.map('map', {scrollWheelZoom: false, minZoom: 4, maxZoom: 13, zoomSnap: 0.25, attributionControl: false});
  map.fitBounds(FR);
  // Molette = défiler la page ; Ctrl + molette (ou pincer sur pavé tactile) = zoomer la carte.
  map.getContainer().addEventListener('wheel', function (e) {
    if (!e.ctrlKey && !e.metaKey) return;
    e.preventDefault();
    map.setZoomAround(map.mouseEventToContainerPoint(e), map.getZoom() + (e.deltaY < 0 ? 0.5 : -0.5));
  }, {passive: false});

  var ALL = [], base, st = {t: null, dep: null, q: '', n: 60}, dots = L.layerGroup();

  function rows() {
    var q = norm(st.q);
    return ALL.filter(function (l) {
      return (!st.t || l.t === st.t) && (!st.dep || l.d === st.dep) && (!q || norm(l.n + ' ' + (l.v || '') + ' ' + (l.a || '') + ' ' + (l.g || '')).indexOf(q) > -1);
    }).sort(function (a, b) { return norm(a.v + a.n) < norm(b.v + b.n) ? -1 : 1; });
  }
  function card(l) {
    var esc = base.esc;
    var name = l.u ? '<a href="' + esc(l.u) + '" rel="noopener">' + esc(l.n) + ' ↗</a>' : esc(l.n);
    return '<div class="fcard"><span class="fn">' + name + '</span>' +
      '<span class="fm">' + esc(l.t) + (l.c ? ' · ' + esc(l.c) + ' places' : (l.z ? ' · audience ' + esc(l.z.toLowerCase()) : '')) + (l.g ? ' · ' + esc(l.g) : '') + (l.s && l.s !== 'Actif' ? ' <i class="tagv">' + esc(l.s) + '</i>' : '') + '</span>' +
      '<span class="fm">' + esc(l.a || l.v || '') + (l.d ? ' (' + esc(l.d) + ')' : '') + '</span>' + (l.x ? '<span class="fx">' + esc(l.x) + '</span>' : '') + '</div>';
  }
  function draw() {
    var r = rows(), c = base.color;
    base.refresh(); dots.clearLayers();
    r.forEach(function (l) {
      if (l.la == null) return;
      L.circleMarker([l.la, l.lo], {radius: 7, color: c('bg'), weight: 1.5, fillColor: l.t === 'Bar' ? c('punk') : (l.t === 'Salle de concert' ? c('red') : c('metal')), fillOpacity: .9})
        .bindTooltip(base.esc(l.n), {className: 'cityTip', direction: 'top'}).bindPopup(card(l)).addTo(dots);
    });
    $('selT').textContent = (st.dep ? (base.names[st.dep] || st.dep) + ' (' + st.dep + ')' : (st.t || 'Tous les lieux')) + ' · ' + r.length;
    $('reset').hidden = !(st.t || st.dep || st.q);
    $('list').innerHTML = r.length ? r.slice(0, st.n).map(function (l) { return '<li class="fest">' + card(l) + '</li>'; }).join('') : '<li class="muted">Aucun lieu ne correspond.</li>';
    $('more').hidden = r.length <= st.n;
    $('more').textContent = 'Afficher plus (' + (r.length - st.n) + ')';
    [].forEach.call(document.querySelectorAll('#types .chip'), function (b) { b.setAttribute('aria-pressed', b.dataset.t === st.t); });
  }
  $('types').addEventListener('click', function (e) { var b = e.target.closest('[data-t]'); if (!b) return; st.t = st.t === b.dataset.t ? null : b.dataset.t; st.n = 60; draw(); });
  var tm; $('q').addEventListener('input', function (e) { clearTimeout(tm); tm = setTimeout(function () { st.q = e.target.value; st.n = 60; draw(); }, 150); });
  $('reset').addEventListener('click', function () { st = {t: null, dep: null, q: '', n: 60}; $('q').value = ''; draw(); map.fitBounds(FR); });
  $('more').addEventListener('click', function () { st.n += 60; draw(); });

  Promise.all([fetch('/assets/fond-carte.json').then(function (r) { return r.json(); }), fetch('/assets/lieux.json').then(function (r) { return r.json(); })])
    .then(function (res) {
      base = window.projoBase(map, res[0], function (c) { st.dep = st.dep === c ? null : c; st.n = 60; draw(); }, function (c) { return st.dep === c; });
      dots.addTo(map); ALL = res[1]; draw();
    })
    .catch(function () { $('list').innerHTML = '<li class="muted">Impossible de charger les lieux.</li>'; });
})();
