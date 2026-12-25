/* Compilations : le lecteur Bandcamp n'est chargé qu'au clic (pas de cookie Bandcamp avant). */
document.addEventListener('click', function (e) {
  var b = e.target.closest('.bc-play');
  if (!b) return;
  var art = b.closest('.compil'), zone = art.querySelector('.bc-zone');
  if (!zone.firstChild) {
    var f = document.createElement('iframe');
    f.src = b.getAttribute('data-src');
    f.style.height = b.getAttribute('data-h') + 'px';
    f.title = 'Lecteur Bandcamp';
    f.setAttribute('seamless', '');
    f.loading = 'lazy';
    zone.appendChild(f);
  }
  art.classList.add('playing');
  b.textContent = '♪ Lecteur ouvert';
  zone.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
});
