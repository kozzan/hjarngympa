"""Build the clue index for korsordshjälp: clue word -> candidate answers.

    curl -O https://svn.spraakbanken.gu.se/sb-arkiv/pub/lmf/saldo/saldo.xml
    curl -O https://folkets-lexikon.csc.kth.se/lexikon/synpairs.xml
    python3 tools/build-synonyms.py saldo.xml synpairs.xml site/data/syn/

Writes one JSON file per first two letters of the clue (shard_name() spells
å ä ö é ü as digits so file names stay ASCII), so the page fetches only the
file for the clue it was given: median 3 KB, worst ("st") 250 KB gzipped. Candidates are ordered by how close they are:
Synlex synonyms first, then words SALDO links directly to the clue, then
SALDO siblings (words sharing the clue's descriptor). Measured against the
1 002 one/two-word clues in korsord-ledtradar.json, the answer is among the
candidates of the right length 56 % of the time with the cap below (63 % uncapped,
at ~9x the size; SALDO alone 51 %, Synlex alone 43 %).
"""
import json, os, re, sys, xml.etree.ElementTree as ET
from collections import defaultdict

WORD = re.compile(r"^[a-zåäöéü]{2,15}$")
PER_LEN = 5  # candidates kept per answer length; a crossword always knows the length, so a
             # cap per length keeps recall where a flat cap drops whole lengths. 8 -> +2 % recall, +30 % bytes
ASCII = str.maketrans("åäöéü", "12345")


def shard_name(clue):
    """Must match shardName() in korsord-core.js."""
    return clue[:2].translate(ASCII)
NOTICE = ("Synonymer ur Folkets synonymlexikon Synlex, Copyright (c) Viggo Kann KTH 2009, och "
          "SALDO (Språkbanken Text, Göteborgs universitet, CC BY 4.0). Omformat för hjarngympa.se.")


def saldo_graph(path):
    sense_words, word_senses, rel = defaultdict(set), defaultdict(set), defaultdict(set)
    for _, el in ET.iterparse(path):
        if el.tag != "LexicalEntry":
            continue
        words = {f.get("val").lower() for f in el.iter("feat") if f.get("att") == "writtenForm"}
        for s in el.iter("Sense"):
            sid = s.get("id")
            for w in words:
                sense_words[sid].add(w); word_senses[w].add(sid)
            for r in s.iter("SenseRelation"):
                t = r.get("targets"); rel[sid].add(t); rel[t].add(sid)
        el.clear()
    return sense_words, word_senses, rel


def synlex_pairs(path):
    syn = defaultdict(list)
    text = open(path, encoding="latin-1").read()
    for m in re.finditer(r'<syn level="([\d.]+)"><w1>(.*?)</w1><w2>(.*?)</w2></syn>', text):
        lvl, a, b = float(m.group(1)), m.group(2).lower(), m.group(3).lower()
        syn[a].append((lvl, b)); syn[b].append((lvl, a))
    return {w: [b for _, b in sorted(v, key=lambda x: -x[0])] for w, v in syn.items()}


def index(saldo_path, synlex_path):
    sense_words, word_senses, rel = saldo_graph(saldo_path)
    syn = synlex_pairs(synlex_path)
    out = {}
    for clue in set(word_senses) | set(syn):
        if not WORD.match(clue):
            continue
        direct, siblings = set(), set()
        for s in word_senses.get(clue, ()):
            for r in rel[s]:
                direct |= sense_words[r]
                for r2 in rel[r]:
                    siblings |= sense_words[r2]
        seen, cands = {clue}, []
        for tier in (syn.get(clue, []), sorted(direct), sorted(siblings)):
            for w in tier:
                if w not in seen and WORD.match(w):
                    seen.add(w); cands.append(w)
        per, kept = defaultdict(int), []
        for w in cands:
            if per[len(w)] < PER_LEN:
                per[len(w)] += 1; kept.append(w)
        if kept:
            out[clue] = kept
    return out


def write(idx, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    shards = defaultdict(dict)
    for clue, cands in idx.items():
        shards[shard_name(clue)][clue] = cands
    for name, d in shards.items():
        with open(os.path.join(out_dir, name + ".json"), "w", encoding="utf-8") as f:
            json.dump({"notice": NOTICE, "clues": dict(sorted(d.items()))}, f, ensure_ascii=False, separators=(",", ":"))
    return shards


if __name__ == "__main__":
    saldo, synlex, out = sys.argv[1:4]
    shards = write(index(saldo, synlex), out)
    print(sum(len(d) for d in shards.values()), "clues in", len(shards), "files")
