// Carte d'accueil : un point par ville, liste filtrable à côté.
(function () {
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); };
  var norm = function (s) { return String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase(); };
  var FAM = {rock:'Rock', metal:'Metal', punk:'Punk / Hardcore', stoner:'Stoner / Grunge', autre:'Autres'};
  var css = getComputedStyle(document.documentElement);
  var color = function (f) { return css.getPropertyValue('--' + (f || 'red')).trim() || '#d42a1f'; };
  var dark = matchMedia('(prefers-color-scheme: dark)').matches;

  var map = L.map('map', {scrollWheelZoom: false, minZoom: 2});
  var FR = [[42.3, -4.8], [51.1, 8.2]];
  map.fitBounds(FR);
  map.on('focus', function () { map.scrollWheelZoom.enable(); });
  map.on('blur', function () { map.scrollWheelZoom.disable(); });
  L.tileLayer('https://{s}.basemaps.cartocdn.com/' + (dark ? 'dark_all' : 'light_all') + '/{z}/{x}/{y}{r}.png', {
    subdomains: 'abcd', maxZoom: 18,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> &copy; <a href="https://carto.com/attributions">CARTO</a>'
  }).addTo(map);
  var layer = L.layerGroup().addTo(map);

  var ALL = [], st = {f: null, city: null, q: '', n: 60};
  var $ = function (id) { return document.getElementById(id); };

  function rows(ignoreCity) {
    var q = norm(st.q);
    return ALL.filter(function (r) {
      return (!st.f || r.f === st.f) && (ignoreCity || !st.city || r.v === st.city) && (!q || norm(r.n + ' ' + r.v + ' ' + r.g).indexOf(q) > -1);
    });
  }
  function drawMap() {
    layer.clearLayers();
    var cities = {};
    rows(true).forEach(function (r) { (cities[r.v] = cities[r.v] || {v: r.v, la: r.la, lo: r.lo, n: 0}).n++; });
    var list = Object.keys(cities).map(function (k) { return cities[k]; }).sort(function (a, b) { return b.n - a.n; });
    var max = list.length ? list[0].n : 1;
    list.forEach(function (c) {
      var on = st.city === c.v;
      L.circleMarker([c.la, c.lo], {
        radius: 5 + Math.sqrt(c.n / max) * 22, color: on ? color('ink') : color('bg'), weight: on ? 3 : 1.2,
        fillColor: color(st.f || 'red'), fillOpacity: st.city && !on ? .35 : .82
      }).bindTooltip(esc(c.v) + ' · ' + c.n + ' groupe' + (c.n > 1 ? 's' : ''), {className: 'cityTip', direction: 'top'})
        .on('click', function () { st.city = st.city === c.v ? null : c.v; st.n = 60; render(false); })
        .addTo(layer);
    });
  }
  function drawList() {
    var r = rows(false);
    $('selT').textContent = st.city || (st.f ? FAM[st.f] : 'Toute la scène');
    $('reset').hidden = !(st.city || st.f || st.q);
    $('list').innerHTML = r.length ? r.slice(0, st.n).map(function (x) {
      return '<li><a href="/groupes/' + esc(x.s) + '/"><i class="f ' + esc(x.f) + '"></i><b>' + esc(x.n) + '</b><span>' + esc(x.v) + (x.g ? ' · ' + esc(x.g) : '') + '</span></a></li>';
    }).join('') : '<li class="muted">Aucun groupe ne correspond.</li>';
    $('more').hidden = r.length <= st.n;
    $('more').textContent = 'Afficher plus (' + (r.length - st.n) + ')';
    [].forEach.call(document.querySelectorAll('#fams .chip'), function (b) { b.setAttribute('aria-pressed', b.dataset.f === st.f); });
  }
  function render(fit) {
    drawMap(); drawList();
    if (fit && st.q && layer.getLayers().length) map.fitBounds(L.featureGroup(layer.getLayers()).getBounds(), {maxZoom: 9, padding: [30, 30]});
  }

  $('fams').addEventListener('click', function (e) {
    var b = e.target.closest('[data-f]'); if (!b) return;
    st.f = st.f === b.dataset.f ? null : b.dataset.f; st.city = null; st.n = 60; render(false);
  });
  var t; $('q').addEventListener('input', function (e) { clearTimeout(t); t = setTimeout(function () { st.q = e.target.value; st.city = null; st.n = 60; render(true); }, 150); });
  $('reset').addEventListener('click', function () { st = {f: null, city: null, q: '', n: 60}; $('q').value = ''; render(false); map.fitBounds(FR); });
  $('more').addEventListener('click', function () { st.n += 60; drawList(); });

  fetch('/assets/groupes.json').then(function (r) { return r.json(); }).then(function (d) { ALL = d; render(false); })
    .catch(function () { $('list').innerHTML = '<li class="muted">Impossible de charger les groupes.</li>'; });
})();
