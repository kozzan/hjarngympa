/* Dagens frågesport — pure rules: which five questions today, in which option
   order, and the share text. No DOM, so node:test can check it.

   The bank (site/data/fragesport.json) is append-only and its order IS the
   schedule: day N plays entries 5N..5N+4. Appending a batch extends the run
   without moving anything already played. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.FragesportCore = factory();
}(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var EPOCH = '2026-12-19';   // quiz #1 -- set to the launch day, never move after
  var PER_DAY = 5;

  // ponytail: mulberry32 + FNV-1a duplicated from dagens-korsord-core.js;
  // extract a shared rng module if a third game needs them.
  function makeRng(seed) {
    var s = seed | 0;
    return function () {
      s = (s + 0x6d2b79f5) | 0;
      var t = Math.imul(s ^ (s >>> 15), 1 | s);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  function hash(text) {
    var h = 0x811c9dc5;
    for (var i = 0; i < text.length; i++) {
      h ^= text.charCodeAt(i);
      h = Math.imul(h, 0x01000193);
    }
    return h | 0;
  }

  /* The quiz changes at Swedish midnight for everyone, wherever they are. */
  function swedishDate(date) {
    return new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Stockholm', year: 'numeric', month: '2-digit', day: '2-digit' })
      .format(date);
  }

  function utcDay(dateStr) {
    var p = dateStr.split('-');
    return Date.UTC(+p[0], p[1] - 1, +p[2]) / 86400000;
  }
  function dayNumber(dateStr, epochStr) {
    return utcDay(dateStr) - utcDay(epochStr || EPOCH);
  }

  /* Shuffle a question's options for this date; the answer index follows its
     text, and the bank record is left untouched. */
  function shuffled(rec, dateStr, i) {
    var rng = makeRng(hash(dateStr + ':' + i));
    var order = [0, 1, 2, 3];
    for (var k = order.length - 1; k > 0; k--) {
      var j = Math.floor(rng() * (k + 1));
      var t = order[k]; order[k] = order[j]; order[j] = t;
    }
    return {
      q: rec.q, why: rec.why, source: rec.source, cat: rec.cat,
      options: order.map(function (o) { return rec.options[o]; }),
      answer: order.indexOf(rec.answer)
    };
  }

  function today(bank, dateStr, epochStr) {
    var n = dayNumber(dateStr, epochStr);
    var days = Math.floor(bank.length / PER_DAY);
    var d = ((n % days) + days) % days;   // wraps if the bank runs out
    var questions = [];
    for (var i = 0; i < PER_DAY; i++) questions.push(shuffled(bank[d * PER_DAY + i], dateStr, i));
    return { no: n + 1, questions: questions };
  }

  // Saved state is per day; only the running totals survive a date change.
  // Keeping yesterday's `done` locked today's quiz after its first answer.
  function forDate(saved, dateStr) {
    saved = saved || {};
    if (saved.date === dateStr) return saved;
    var s = {};
    if ('played' in saved) s.played = saved.played;
    if ('best' in saved) s.best = saved.best;
    return s;
  }

  function shareText(no, marks) {
    var score = marks.filter(Boolean).length;
    return 'hjärngympa — Dagens frågesport #' + no + '\n' + score + '/' + marks.length + ' ' +
      marks.map(function (m) { return m ? '✅' : '❌'; }).join('') +
      '\n\nhttps://hjarngympa.se/fragesport/';
  }

  return { EPOCH: EPOCH, PER_DAY: PER_DAY, swedishDate: swedishDate, dayNumber: dayNumber, today: today, forDate: forDate, shareText: shareText };
}));
