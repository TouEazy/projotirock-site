// Fond de carte partagé : pays, départements cliquables, contour de la France.
window.projoBase = function (map, geo, onDep, isSelected) {
  var css = getComputedStyle(document.documentElement);
  var color = function (v) { return css.getPropertyValue('--' + v).trim(); };
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); };
  var pick = function (k) { return {type: 'FeatureCollection', features: geo.features.filter(function (f) { return f.properties.k === k || (k === 'm' && f.properties.k === 'v'); })}; };
  var DEP = {};
  L.geoJSON(pick('m'), {interactive: false, style: {color: color('line'), weight: 1, fillColor: color('land2'), fillOpacity: 1}}).addTo(map);
  var style = function (f) { return {color: color('line'), weight: 1, fillColor: isSelected(f.properties.c) ? color('sel') : color('land'), fillOpacity: 1}; };
  var depLayer = L.geoJSON(pick('d'), {
    style: style,
    onEachFeature: function (f, l) {
      DEP[f.properties.c] = f.properties.n;
      l.bindTooltip(esc(f.properties.n) + ' (' + esc(f.properties.c) + ')', {className: 'cityTip', sticky: true});
      l.on('click', function () { onDep(f.properties.c); });
      l.on('mouseover', function () { if (!isSelected(f.properties.c)) l.setStyle({fillColor: color('hover')}); });
      l.on('mouseout', function () { depLayer.resetStyle(l); });
    }
  }).addTo(map);
  L.geoJSON(pick('fr'), {interactive: false, style: {color: color('ink'), weight: 1.6, fill: false}}).addTo(map);
  return {names: DEP, refresh: function () { depLayer.setStyle(style); }, color: color, esc: esc};
};
