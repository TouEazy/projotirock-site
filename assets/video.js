// Les vidéos YouTube ne se chargent qu'au clic (rapide, et pas de cookie avant).
document.addEventListener('click', function (e) {
  var box = e.target.closest('.yt');
  if (!box || box.querySelector('iframe')) return;
  var f = document.createElement('iframe');
  f.src = 'https://www.youtube-nocookie.com/embed/' + encodeURIComponent(box.dataset.id) + '?autoplay=1&rel=0';
  f.title = box.dataset.title || 'Vidéo';
  f.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
  f.allowFullscreen = true;
  box.appendChild(f);
});
