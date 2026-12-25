/* Compilations : les lecteurs Bandcamp ne sont chargés qu'au clic (pas de cookie Bandcamp avant). */
function pjrLecteur(src, h) {
  var f = document.createElement('iframe');
  f.src = src; f.style.height = h + 'px'; f.title = 'Lecteur Bandcamp'; f.setAttribute('seamless', '');
  return f;
}
document.addEventListener('click', function (e) {
  var b = e.target.closest('.bc-play');
  if (b) {
    var art = b.closest('.compil'), zone = art.querySelector('.bc-zone');
    if (!zone.firstChild) zone.appendChild(pjrLecteur(b.getAttribute('data-src'), b.getAttribute('data-h')));
    art.classList.add('playing');
    b.textContent = '♪ Lecteur ouvert : appuie sur lecture';
    zone.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    return;
  }
  var t = e.target.closest('.tp');
  if (t) {
    var li = t.closest('li'), open = li.classList.contains('on');
    document.querySelectorAll('.tracks li.on').forEach(function (x) {
      x.classList.remove('on'); var p = x.querySelector('.tpl'); if (p) p.remove();
      x.querySelector('.tp').textContent = '▶';
    });
    if (open) return;
    var box = document.createElement('div');
    box.className = 'tpl';
    box.appendChild(pjrLecteur(t.getAttribute('data-src'), 42));
    li.appendChild(box);
    li.classList.add('on');
    t.textContent = '■';
  }
});
