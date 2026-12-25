/* Bandeau d'info : annonces automatiques (vidéos lundi et jeudi 16h, live Twitch mercredi 18h-19h30)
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
  var h = parseInt(p.hour, 10), hm = h * 60 + parseInt(p.minute, 10); // minutes depuis minuit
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
    msgs.push({ t: '🔴 Ce soir de 18h à 19h30 : live sur Twitch', l: cfg.twitch, k: 't' + auj, c: 'tw' });
  if (jour === 3 && cfg.twitch && h >= 18 && hm < 19 * 60 + 30)
    msgs.push({ t: '🔴 En direct sur Twitch en ce moment !', l: cfg.twitch, k: 'u' + auj, c: 'tw' });

  var fermes = [];
  try { fermes = JSON.parse(localStorage.getItem('pjr-infos') || '[]'); } catch (e) {}
  msgs = msgs.filter(function (m) { return fermes.indexOf(m.k) < 0; });
  if (!msgs.length) return;

  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  // Bande défilante : les messages à la suite, répétés pour une boucle sans à-coup.
  var theme = msgs.some(function (m) { return m.c === 'fete'; }) ? 'fete'
            : msgs.some(function (m) { return m.c === 'tw'; }) ? 'tw' : '';
  var items = msgs.map(function (m) {
    var t = esc(m.t);
    return m.l ? '<a class="it" href="' + esc(m.l) + '" target="_blank" rel="noopener">' + t + ' <b>→</b></a>'
               : '<span class="it">' + t + '</span>';
  }).join('<span class="sep" aria-hidden="true">★</span>') + '<span class="sep" aria-hidden="true">★</span>';
  box.className = 'infos' + (theme ? ' ' + theme : '');
  box.innerHTML = '<div class="track"><div class="run"><div class="grp">' + items + '</div></div></div>' +
    '<button type="button" class="x" aria-label="Fermer le bandeau">×</button>';
  box.hidden = false;
  var run = box.querySelector('.run'), grp = run.firstChild;
  function remplir() {
    // assez de copies pour couvrir deux fois la largeur de l'écran
    while (run.children.length > 1) run.removeChild(run.lastChild);
    var w = grp.offsetWidth || 1, n = Math.max(1, Math.ceil(box.offsetWidth / w));
    for (var k = 0; k < n * 2 - 1; k++) { var c = grp.cloneNode(true); c.setAttribute('aria-hidden', 'true'); run.appendChild(c); }
    run.style.setProperty('--dx', -(w * n) + 'px');
    run.style.animationDuration = Math.max(12, (w * n) / 90) + 's'; // ~90 px par seconde
  }
  remplir();
  var to; window.addEventListener('resize', function () { clearTimeout(to); to = setTimeout(remplir, 200); });
  box.querySelector('.x').addEventListener('click', function () {
    msgs.forEach(function (m) { fermes.push(m.k); });
    try { localStorage.setItem('pjr-infos', JSON.stringify(fermes.slice(-30))); } catch (e2) {}
    box.hidden = true;
  });
})();
