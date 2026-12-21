/* Bandeau d'info : annonces automatiques (vidéos lundi et jeudi 16h, live Twitch mercredi 18h)
   et annonces ponctuelles de l'onglet « Annonces ». Tout est calculé à l'heure de Paris. */
(function () {
  var box = document.getElementById('infos');
  var cfg = window.PJR || {};
  if (!box) return;
  var p = {};
  try {
    new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Paris', year: 'numeric', month: '2-digit', day: '2-digit',
      weekday: 'short', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })
      .formatToParts(new Date()).forEach(function (x) { p[x.type] = x.value; });
  } catch (e) { return; }
  var jour = { Sun: 0, Mon: 1, Tue: 2, Wed: 3, Thu: 4, Fri: 5, Sat: 6 }[p.weekday];
  var h = parseInt(p.hour, 10);
  var auj = p.year + '-' + p.month + '-' + p.day;
  var msgs = [];

  var pause = false;
  (cfg.annonces || []).forEach(function (a) {
    if (a.d <= auj && auj <= a.f) {
      if (a.p) pause = true;
      var deco = /^[\u2600-\u27bf\ud83c-\udbff]/.test(a.m) ? '' : '📣 ';
      msgs.push({ t: deco + a.m, l: a.l, k: 'a' + a.d + a.m, c: a.p ? 'fete' : '' });
    }
  });
  if (pause) jour = -1; // chaîne en pause : pas d'annonce vidéo ni live
  if (jour === 0 || jour === 3)
    msgs.push({ t: '🎬 Demain à 16h : un nouveau groupe à découvrir sur la chaîne Projotirock', l: cfg.chaine, k: 'v' + auj });
  if ((jour === 1 || jour === 4) && h < 16)
    msgs.push({ t: '🎬 Aujourd\u2019hui à 16h : nouvelle vidéo sur la chaîne Projotirock', l: cfg.chaine, k: 'v' + auj });
  if ((jour === 1 || jour === 4) && h >= 16)
    msgs.push({ t: '🎬 Nouvelle vidéo en ligne : viens découvrir le groupe du jour !', l: cfg.chaine, k: 'w' + auj });
  if (jour === 3 && cfg.twitch && h < 18)
    msgs.push({ t: '🔴 Ce soir à 18h : live sur Twitch', l: cfg.twitch, k: 't' + auj, c: 'tw' });
  if (jour === 3 && cfg.twitch && h >= 18 && h < 23)
    msgs.push({ t: '🔴 En direct sur Twitch en ce moment !', l: cfg.twitch, k: 'u' + auj, c: 'tw' });

  var fermes = [];
  try { fermes = JSON.parse(localStorage.getItem('pjr-infos') || '[]'); } catch (e) {}
  msgs = msgs.filter(function (m) { return fermes.indexOf(m.k) < 0; });
  if (!msgs.length) return;

  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  box.innerHTML = msgs.map(function (m, i) {
    var txt = m.l ? '<a href="' + esc(m.l) + '" target="_blank" rel="noopener">' + esc(m.t) + ' <span>→</span></a>' : '<span>' + esc(m.t) + '</span>';
    return '<div class="info' + (m.c ? ' ' + m.c : '') + '"><div class="wrap">' + txt + '<button type="button" aria-label="Fermer" data-i="' + i + '">×</button></div></div>';
  }).join('');
  box.hidden = false;
  box.addEventListener('click', function (e) {
    var b = e.target.closest('button[data-i]');
    if (!b) return;
    var m = msgs[+b.getAttribute('data-i')];
    fermes.push(m.k);
    try { localStorage.setItem('pjr-infos', JSON.stringify(fermes.slice(-30))); } catch (e2) {}
    b.closest('.info').remove();
    if (!box.querySelector('.info')) box.hidden = true;
  });
})();
