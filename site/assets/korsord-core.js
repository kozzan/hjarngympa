/* Korsordshjälp — pattern matching against a word list of a known length, plus
   clue lookup: candidates for a clue word come from site/data/syn/<shard>.json
   (built by tools/build-synonyms.py) and are filtered by the same pattern.
   Pure: no DOM, no fetch. The whole search is one filter over one shard, which
   measures ~4 ms on the biggest shard (101 019 eleven-letter words), so there
   is no index and no worker here on purpose. Fetching and rendering live in
   korsord.js. */

(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.KorsordCore = factory();
}(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  /* Shards exist for these lengths only — see build_length_shards in build.py. */
  var MIN_LEN = 2, MAX_LEN = 15;

  /* What people actually type for an unknown letter. '.' is in here *and* is a
     regex metachar, which is why blanks are resolved before escaping below —
     escape first and '.' becomes a literal dot that matches nothing. */
  var BLANK = '_?.* ';
  var META = /[.*+?^${}()|[\]\\]/g;

  /* å can arrive as U+00E5 or as 'a' + U+030A depending on keyboard and OS.
     Without this, a correct query returns nothing for some users and the bug
     is invisible on the machine it was written on. */
  function normalise(s) {
    return String(s == null ? '' : s).normalize('NFC').toLowerCase().trim();
  }

  /* "5" is how people say it ("5 bokstäver"); it means five unknown letters. */
  function expand(pattern) {
    var p = normalise(pattern);
    return /^\d+$/.test(p) ? new Array(Math.min(+p, 99) + 1).join('_') : p;
  }

  function toRegex(pattern) {
    var body = expand(pattern).split('').map(function (c) {
      return BLANK.indexOf(c) !== -1 ? '.' : c.replace(META, '\\$&');
    }).join('');
    return new RegExp('^' + body + '$');
  }

  /* Length drives which shard to load. It is the one thing a crossword solver
     always knows — the first letter is frequently one of the blanks. */
  function lengthOf(pattern) {
    return expand(pattern).length;
  }

  function isSearchable(pattern) {
    var n = lengthOf(pattern);
    return n >= MIN_LEN && n <= MAX_LEN;
  }

  /* A one-letter constraint on an 11-slot returns 4 711 hits. Matching that is
     fast; building 4 711 DOM nodes is not, so the cap is the caller's guard. */
  function search(words, pattern, limit) {
    if (!isSearchable(pattern)) return { total: 0, shown: [], searchable: false };
    var re = toRegex(pattern), hits = [];
    for (var i = 0; i < words.length; i++) {
      if (re.test(words[i])) hits.push(words[i]);
    }
    var cap = limit == null ? 200 : limit;
    return { total: hits.length, shown: hits.slice(0, cap), searchable: true };
  }

  /* Must match shard_name() in tools/build-synonyms.py: first two letters,
     å ä ö é ü spelled as digits so the file names stay ASCII. */
  var ASCII = { 'å': '1', 'ä': '2', 'ö': '3', 'é': '4', 'ü': '5' };
  function shardName(key) {
    return key.slice(0, 2).replace(/[åäöéü]/g, function (c) { return ASCII[c]; });
  }

  /* The index is keyed on base forms, but clues are often inflected ("bossen",
     "hundar"). Try the word as typed, then with common endings removed, longest
     first. Several words: the last is usually the head noun ("stor stenmassa"),
     so it goes first. A stem must keep two letters. */
  var ENDINGS = ['arna', 'erna', 'orna', 'heten', 'ande', 'ende', 'het', 'en', 'et',
                 'na', 'ar', 'er', 'or', 'n', 't', 's', 'a', 'e'];
  function clueKeys(clue) {
    var keys = [];
    normalise(clue).split(/[^a-zåäöéü]+/).filter(Boolean).reverse().forEach(function (w) {
      [w].concat(ENDINGS.filter(function (e) { return w.length - e.length >= 2 && w.slice(-e.length) === e; })
        .map(function (e) { return w.slice(0, -e.length); }))
        .forEach(function (k) { if (k.length >= 2 && keys.indexOf(k) === -1) keys.push(k); });
    });
    return keys;
  }

  /* shards: { shardName: { clue: [candidates] } } for every shard clueKeys needs.
     Uses the first key the index knows (the word as typed beats a guessed stem,
     so "hundar" never also pulls in "hunda"), and returns its candidates that fit
     the pattern, closest first. key is null when no form of the clue is known. */
  function fromClue(shards, clue, pattern) {
    if (!isSearchable(pattern)) return { key: null, shown: [] };
    var keys = clueKeys(clue);
    for (var i = 0; i < keys.length; i++) {
      var cands = (shards[shardName(keys[i])] || {})[keys[i]];
      if (!cands) continue;
      var re = toRegex(pattern);
      return { key: keys[i], shown: cands.filter(function (w) { return re.test(w); }) };
    }
    return { key: null, shown: [] };
  }

  return {
    shardName: shardName,
    clueKeys: clueKeys,
    fromClue: fromClue,
    expand: expand,
    MIN_LEN: MIN_LEN,
    MAX_LEN: MAX_LEN,
    normalise: normalise,
    toRegex: toRegex,
    lengthOf: lengthOf,
    isSearchable: isSearchable,
    search: search
  };
}));
