/* Dagens frågesport — rendering and storage. The rules (which questions,
   option order, share text) live in fragesport-core.js. */
(function () {
  'use strict';

  var Core = window.FragesportCore;
  var KEY = 'fragesport';
  var root = document.getElementById('quiz');
  var meta = document.getElementById('meta');
  var panel = document.getElementById('result');
  var toast = document.getElementById('toast');

  var date = Core.swedishDate(new Date());
  var quiz = null, picks = [null, null, null, null, null], at = 0;

  function load() {
    try { return Core.forDate(JSON.parse(localStorage.getItem(KEY)), date); } catch (e) { return {}; }
  }
  function save(extra) {
    var s = load();
    s.date = date; s.picks = picks;
    if (extra) for (var k in extra) s[k] = extra[k];
    try { localStorage.setItem(KEY, JSON.stringify(s)); } catch (e) {}
  }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  function marks() {
    return quiz.questions.map(function (q, i) { return picks[i] === q.answer; });
  }

  function render() {
    var q = quiz.questions[at], picked = picks[at];
    meta.textContent = 'Quiz #' + quiz.no + ' · Fråga ' + (at + 1) + ' / ' + quiz.questions.length;
    root.innerHTML = '';
    var card = el('div', 'qcard');
    card.appendChild(el('p', 'qtext', q.q));
    var list = el('div', 'qopts');
    q.options.forEach(function (text, i) {
      var b = el('button', 'qopt', text);
      b.type = 'button';
      if (picked != null) {
        b.disabled = true;
        if (i === q.answer) { b.classList.add('right'); b.setAttribute('aria-label', text + ', rätt svar'); }
        else if (i === picked) { b.classList.add('wrong'); b.setAttribute('aria-label', text + ', ditt svar, fel'); }
      }
      b.addEventListener('click', function () { choose(i); });
      list.appendChild(b);
    });
    card.appendChild(list);

    if (picked != null) {
      var right = picked === q.answer;
      var why = el('div', 'qwhy');
      why.appendChild(el('p', 'qverdict ' + (right ? 'right' : 'wrong'), right ? '✓ Rätt!' : '× Fel — rätt svar är ' + q.options[q.answer] + '.'));
      why.appendChild(el('p', null, q.why));
      var src = el('a', 'qsrc', 'Källa');
      src.href = q.source; src.rel = 'noopener'; src.target = '_blank';
      why.appendChild(src);
      card.appendChild(why);
      var last = at === quiz.questions.length - 1;
      var next = el('button', 'pill', last ? 'Se resultatet' : 'Nästa fråga');
      next.type = 'button';
      next.addEventListener('click', function () { if (last) finish(true); else { at++; render(); } });
      card.appendChild(next);
    }
    root.appendChild(card);
  }

  function choose(i) {
    if (picks[at] != null) return;            // double taps count once
    picks[at] = i;
    save();
    render();
  }

  function finish(fresh) {
    var m = marks(), score = m.filter(Boolean).length;
    root.innerHTML = '';
    meta.textContent = 'Quiz #' + quiz.no + ' · klart';
    panel.querySelector('[data-h]').textContent = score + ' av 5 rätt';
    panel.querySelector('[data-sub]').textContent =
      m.map(function (x) { return x ? '✅' : '❌'; }).join(' ');
    panel.querySelector('[data-countdown]').textContent = 'Nytt quiz om ' + untilMidnight();
    panel.classList.add(score >= 3 ? 'win' : 'loss');
    panel.hidden = false;
    if (fresh) {
      var s = load();
      save({ done: true, played: (s.played || 0) + 1, best: Math.max(s.best || 0, score) });
      if (window.markPlayed) window.markPlayed(panel);
    }
    if (window.mountAd) Array.prototype.forEach.call(panel.querySelectorAll('ins.adsbygoogle'), window.mountAd);
    panel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  function untilMidnight() {
    var parts = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Stockholm', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })
      .formatToParts(new Date());
    var h = +parts.filter(function (p) { return p.type === 'hour'; })[0].value;
    var mi = +parts.filter(function (p) { return p.type === 'minute'; })[0].value;
    var left = 24 * 60 - (h * 60 + mi);
    return Math.floor(left / 60) + ' tim ' + (left % 60) + ' min';
  }

  function flash(msg) {
    toast.textContent = msg; toast.hidden = false;
    setTimeout(function () { toast.hidden = true; }, 1800);
  }

  panel.addEventListener('click', function (e) {
    if (!e.target.closest('[data-share]')) return;
    var text = Core.shareText(quiz.no, marks());
    if (navigator.share) { navigator.share({ text: text }).catch(function () {}); return; }
    if (navigator.clipboard) navigator.clipboard.writeText(text).then(function () { flash('Resultatet är kopierat'); });
  });

  fetch((window.BASE_PATH || '') + '/data/fragesport.json')
    .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(function (bank) {
      quiz = Core.today(bank, date);
      var s = load();
      if (s.date === date && Array.isArray(s.picks)) picks = s.picks;
      if (s.date === date && s.done) { finish(false); return; }
      // Resume at the first unanswered question; if all five are answered but
      // the result was never opened, stay on the last one.
      at = picks.indexOf(null);
      if (at === -1) at = quiz.questions.length - 1;
      render();
    })
    .catch(function () { meta.textContent = 'Kunde inte ladda dagens frågor. Ladda om sidan.'; });
})();
