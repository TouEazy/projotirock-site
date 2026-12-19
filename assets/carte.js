// Carte d'accueil : fond de carte maison (pays + départements), un point par ville, liste filtrable.
(function () {
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); };
  var norm = function (s) { return String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase(); };
  var FAM = {rock:'Rock', rockfr:'Rock français', metal:'Metal', punk:'Punk', hardcore:'Hardcore', stoner:'Stoner', doom:'Doom', grunge:'Grunge', autre:'Autres'};
  var css = getComputedStyle(document.documentElement);
  var color = function (v) { return css.getPropertyValue('--' + v).trim(); };
  var $ = function (id) { return document.getElementById(id); };

  var FR = [[42.3, -4.8], [51.1, 8.2]];
  var map = L.map('map', {scrollWheelZoom: false, minZoom: 2, maxZoom: 11, zoomSnap: 0.25, attributionControl: false});
  map.fitBounds(FR);
  // Molette = défiler la page ; Ctrl + molette (ou pincer sur pavé tactile) = zoomer la carte.
  map.getContainer().addEventListener('wheel', function (e) {
    if (!e.ctrlKey && !e.metaKey) return;
    e.preventDefault();
    map.setZoomAround(map.mouseEventToContainerPoint(e), map.getZoom() + (e.deltaY < 0 ? 0.5 : -0.5));
  }, {passive: false});

  var ALL = [], DEP = {}, st = {f: null, city: null, dep: null, q: '', n: 60};
  var depLayer, dots = L.layerGroup(), labels = L.layerGroup();

  function depStyle(f) {
    var on = st.dep === f.properties.c;
    return {color: color('line'), weight: 1, fillColor: on ? color('sel') : color('land'), fillOpacity: 1};
  }
  function drawBase(geo) {
    L.geoJSON({type: 'FeatureCollection', features: geo.features.filter(function (f) { return f.properties.k !== 'd'; })}, {
      interactive: false,
      style: function (f) {
        return f.properties.k === 'fr' ? {color: color('ink'), weight: 1.5, fillColor: color('land'), fillOpacity: 1}
                                       : {color: color('line'), weight: 1, fillColor: color('land2'), fillOpacity: 1};
      }
    }).addTo(map);
    depLayer = L.geoJSON({type: 'FeatureCollection', features: geo.features.filter(function (f) { return f.properties.k === 'd'; })}, {
      style: depStyle,
      onEachFeature: function (f, l) {
        DEP[f.properties.c] = {n: f.properties.n, l: l};
        l.bindTooltip(esc(f.properties.n) + ' (' + esc(f.properties.c) + ')', {className: 'cityTip', sticky: true});
        l.on('click', function () { st.dep = st.dep === f.properties.c ? null : f.properties.c; st.city = null; st.n = 60; render(); });
        l.on('mouseover', function () { if (st.dep !== f.properties.c) l.setStyle({fillColor: color('hover')}); });
        l.on('mouseout', function () { depLayer.resetStyle(l); });
      }
    }).addTo(map);
    // contour national par-dessus les départements
    L.geoJSON({type: 'FeatureCollection', features: geo.features.filter(function (f) { return f.properties.k === 'fr'; })}, {
      interactive: false, style: {color: color('ink'), weight: 1.6, fill: false}
    }).addTo(map);
    dots.addTo(map); labels.addTo(map);
  }

  function rows(ignorePlace) {
    var q = norm(st.q);
    return ALL.filter(function (r) {
      return (!st.f || r.f === st.f) &&
             (ignorePlace || ((!st.city || r.v === st.city) && (!st.dep || r.d === st.dep))) &&
             (!q || norm(r.n + ' ' + r.v + ' ' + r.g).indexOf(q) > -1);
    });
  }
  function cities() {
    var c = {};
    rows(true).forEach(function (r) { (c[r.v] = c[r.v] || {v: r.v, la: r.la, lo: r.lo, d: r.d, n: 0}).n++; });
    return Object.keys(c).map(function (k) { return c[k]; }).sort(function (a, b) { return b.n - a.n; });
  }
  function drawDots() {
    dots.clearLayers(); labels.clearLayers();
    var list = cities(), max = list.length ? list[0].n : 1, fill = color(st.f || 'red');
    list.forEach(function (c) {
      var on = st.city === c.v, dim = (st.city && !on) || (st.dep && c.d !== st.dep);
      L.circleMarker([c.la, c.lo], {
        radius: 4 + Math.sqrt(c.n / max) * 20, color: on ? color('ink') : color('bg'), weight: on ? 3 : 1.2,
        fillColor: fill, fillOpacity: dim ? .3 : .85
      }).bindTooltip(esc(c.v) + ' · ' + c.n + ' groupe' + (c.n > 1 ? 's' : ''), {className: 'cityTip', direction: 'top'})
        .on('click', function (e) { L.DomEvent.stopPropagation(e); st.city = st.city === c.v ? null : c.v; st.dep = null; st.n = 60; render(); })
        .addTo(dots);
    });
    list.slice(0, 10).forEach(function (c) {
      L.marker([c.la, c.lo], {interactive: false, icon: L.divIcon({className: 'mlabel', html: '<span>' + esc(c.v) + '</span>', iconSize: null})}).addTo(labels);
    });
    var away = list.filter(function (c) { return !(c.la > 41 && c.la < 51.6 && c.lo > -5.5 && c.lo < 10); });
    $('away').innerHTML = away.length ? '<span>Hors métropole :</span>' + away.map(function (c) {
      return '<button class="chip" data-c="' + esc(c.v) + '" data-la="' + c.la + '" data-lo="' + c.lo + '" aria-pressed="' + (st.city === c.v) + '">' + esc(c.v) + ' · ' + c.n + '</button>';
    }).join('') : '';
  }
  function drawList() {
    var r = rows(false);
    $('selT').textContent = st.city || (st.dep && DEP[st.dep] ? DEP[st.dep].n + ' (' + st.dep + ')' : (st.f ? FAM[st.f] : 'Toute la scène'));
    $('reset').hidden = !(st.city || st.f || st.q || st.dep);
    $('list').innerHTML = r.length ? r.slice(0, st.n).map(function (x) {
      return '<li><a href="/groupes/' + esc(x.s) + '/"><i class="f ' + esc(x.f) + '"></i><b>' + esc(x.n) + '</b><span>' + esc(x.v) + (x.g ? ' · ' + esc(x.g) : '') + '</span></a></li>';
    }).join('') : '<li class="muted">Aucun groupe ne correspond.</li>';
    $('more').hidden = r.length <= st.n;
    $('more').textContent = 'Afficher plus (' + (r.length - st.n) + ')';
    [].forEach.call(document.querySelectorAll('#fams .chip'), function (b) { b.setAttribute('aria-pressed', b.dataset.f === st.f); });
  }
  function render() {
    if (depLayer) depLayer.setStyle(depStyle);
    drawDots(); drawList();
  }

  $('fams').addEventListener('click', function (e) {
    var b = e.target.closest('[data-f]'); if (!b) return;
    st.f = st.f === b.dataset.f ? null : b.dataset.f; st.city = null; st.n = 60; render();
  });
  var t; $('q').addEventListener('input', function (e) { clearTimeout(t); t = setTimeout(function () { st.q = e.target.value; st.city = null; st.dep = null; st.n = 60; render(); }, 150); });
  $('reset').addEventListener('click', function () { st = {f: null, city: null, dep: null, q: '', n: 60}; $('q').value = ''; render(); map.fitBounds(FR); });
  $('more').addEventListener('click', function () { st.n += 60; drawList(); });
  $('away').addEventListener('click', function (e) {
    var b = e.target.closest('[data-c]'); if (!b) return;
    st.city = b.dataset.c; st.dep = null; st.n = 60; render(); map.setView([+b.dataset.la, +b.dataset.lo], 7);
  });

  // Lien depuis une page de style : /?style=stoner
  var pf = new URLSearchParams(location.search).get('style');
  if (pf && FAM[pf]) st.f = pf;

  Promise.all([fetch('/assets/fond-carte.json').then(function (r) { return r.json(); }), fetch('/assets/groupes.json').then(function (r) { return r.json(); })])
    .then(function (res) { drawBase(res[0]); ALL = res[1]; render(); })
    .catch(function () { $('list').innerHTML = '<li class="muted">Impossible de charger la carte.</li>'; });
})();
