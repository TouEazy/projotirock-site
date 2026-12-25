/* Bonus : bouton « groupe au hasard » et copie du code du badge. */
document.addEventListener('click', function (e) {
  var h = e.target.closest('[data-hasard]');
  if (h) {
    e.preventDefault();
    fetch('/assets/groupes.json').then(function (r) { return r.json(); }).then(function (l) {
      var g = l[Math.floor(Math.random() * l.length)];
      if (g && g.s) location.href = '/groupes/' + g.s + '/';
    }).catch(function () { location.href = '/groupes/'; });
    return;
  }
  var c = e.target.closest('.badge-box .copy');
  if (c) {
    var t = c.parentNode.querySelector('textarea');
    t.select();
    var ok = function () { c.textContent = 'Copié ✓'; setTimeout(function () { c.textContent = 'Copier le code'; }, 2000); };
    if (navigator.clipboard) navigator.clipboard.writeText(t.value).then(ok, function () { document.execCommand('copy'); ok(); });
    else { document.execCommand('copy'); ok(); }
  }
});
