// Liste A-Z : n'affiche que la lettre choisie (barre de lettres toujours visible) + recherche.
(function () {
  var secs = [].slice.call(document.querySelectorAll('.azsec'));
  var links = [].slice.call(document.querySelectorAll('#az a'));
  var q = document.getElementById('azq'), count = document.getElementById('azcount');
  var norm = function (s) { return String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase(); };

  function showLetter(l) {
    q.value = '';
    secs.forEach(function (s) {
      s.hidden = s.dataset.l !== l;
      [].forEach.call(s.querySelectorAll('li'), function (li) { li.hidden = false; });
    });
    links.forEach(function (a) { a.setAttribute('aria-current', a.dataset.l === l ? 'true' : 'false'); });
    var sec = secs.filter(function (s) { return s.dataset.l === l; })[0];
    count.textContent = sec ? sec.querySelectorAll('li').length + ' groupes' : '';
  }
  function fromHash() {
    var h = decodeURIComponent(location.hash.slice(1));
    var l = h === 'chiffres' ? '#' : h.toUpperCase();
    showLetter(secs.some(function (s) { return s.dataset.l === l; }) ? l : secs[0].dataset.l);
  }
  document.getElementById('az').addEventListener('click', function (e) {
    var a = e.target.closest('a'); if (!a) return;
    e.preventDefault();
    history.replaceState(null, '', a.getAttribute('href'));
    showLetter(a.dataset.l);
  });
  q.addEventListener('input', function () {
    var v = norm(q.value.trim());
    if (!v) { fromHash(); return; }
    var n = 0;
    links.forEach(function (a) { a.setAttribute('aria-current', 'false'); });
    secs.forEach(function (s) {
      var any = false;
      [].forEach.call(s.querySelectorAll('li'), function (li) {
        var ok = norm(li.textContent).indexOf(v) > -1; li.hidden = !ok; if (ok) { any = true; n++; }
      });
      s.hidden = !any;
    });
    count.textContent = n ? n + ' résultat' + (n > 1 ? 's' : '') : 'Aucun groupe ne correspond.';
  });
  window.addEventListener('hashchange', fromHash);
  fromHash();
})();
