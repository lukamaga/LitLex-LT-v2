import argparse
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

import numpy as np
import requests
import snowballstemmer

from parse_ank import MONTHS

ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
INDEX = ROOT / "data" / "index"

OLLAMA = "http://localhost:11434"
EMBED_MODEL = "bge-m3"
DEFAULT_VERSION = "2026-11-01"
VERSIONS = []
for processed_file in PROCESSED.glob("ank_*.jsonl"):
    VERSIONS.append(processed_file.stem.removeprefix("ank_"))
VERSIONS.sort()
MAX_CHARS = 1500
RRF_K = 60
CANDIDATES = 100

SUPERSCRIPT = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
STOP = {
    "kas", "ką", "ko", "kam", "kuo", "koks", "kokia", "kokie", "kokios", "kokį", "kokią", "kokius", "kokias",
    "kokio", "kokiam", "kokiai", "kokiu", "kokių", "kokiais", "kokiems", "kokiame", "kokioje", "kokiomis", "kokiose",
    "kokiuose", "kodėl", "kada", "kiek", "ar", "yra", "už", "ir", "arba", "kai", "jei", "jeigu", "kaip", "per", "ank",
}

NUM = r"\d+(?:\s*(?:[⁰¹²³⁴⁵⁶⁷⁸⁹]+|-\s*\d+))?"
SEP = r"\s*(?:,|\bir\b|\bbei\b|\barba\b)\s*"
PART_WORD = r"(?:d\b\.?|dal\w*)"
ARTICLE_WORD = r"(?:str\b\.?|straipsn\w*)"
ARTICLE_NUMBERS = rf"((?:{NUM}{SEP})*{NUM})"
PART_NUMBERS = rf"((?:{NUM}(?:\s*{PART_WORD})?{SEP})*{NUM})"
REFERENCE = re.compile(
    rf"(?:\bANK\s+)?\b{ARTICLE_NUMBERS}\s*{ARTICLE_WORD}"
    rf"(?:\s*,?\s*{PART_NUMBERS}\s*{PART_WORD})?",
    re.I,
)
ONE_NUMBER = re.compile(r"(\d+)\s*(?:([⁰¹²³⁴⁵⁶⁷⁸⁹]+)|-\s*(\d+))?")
BARE_ANK = re.compile(
    r"\bANK\s+(\d+)([⁰¹²³⁴⁵⁶⁷⁸⁹]+)?\b"
    r"(?!\s*(?:[-,]|str\b|straipsn|m\b|met\w*|\d))",
    re.I,
)
OTHER_ACT = re.compile(
    r"(?:įstatym\w*|\b(?:BK|CK|DK|BPK|CPK|ATPK)|taisykl\w*|reglament\w*|direktyv\w*|nutarim\w*|konvencij\w*"
    r"|(?<!nusižengimų\s)(?<!šio\s)kodeks\w*)\s*$",
    re.I,
)
REFS = re.compile(r"((?:\d+\s*,\s*)*\d+(?:\s+ir\s+\d+)?)(?=\s+straipsn)")

ISO_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
DOT_DATE = re.compile(r"\b(\d{4})\.(\d{2})\.(\d{2})\b")
YEAR_AND_MONTH = r"(\d{4})\s*(?:m\.|metų)?\s*([a-ząčęėįšųūž]+)\s+"
LT_DAY = re.compile(YEAR_AND_MONTH + r"(\d{1,2})\s*(?:d\.?|dien\w*)")
LT_MONTH = re.compile(YEAR_AND_MONTH + r"mėn\w*\.?")

stemmer = snowballstemmer.stemmer("lithuanian")


def split_long(text):
    if len(text) <= MAX_CHARS:
        return [text]
    before_list_item = r"(?<=[;:.])\s+(?=\d+\)\s)"
    before_sentence = r"(?<=\.)\s+(?=[A-ZĄČĘĖĮŠŲŪŽ])"
    pieces = re.split(before_list_item + "|" + before_sentence, text)
    out = []
    buf = ""
    for piece in pieces:
        new_length = len(buf) + len(piece) + 1
        if buf and new_length > MAX_CHARS:
            out.append(buf)
            buf = piece
        else:
            buf = f"{buf} {piece}".strip()
    if buf:
        out.append(buf)
    return out


def load_units(version):
    units = []
    path = PROCESSED / f"ank_{version}.jsonl"
    if not path.is_file():
        raise SystemExit(f"ANK version {version} is not parsed; available: {', '.join(VERSIONS)}")
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        pieces = split_long(row["text"])
        for i, piece in enumerate(pieces, 1):
            if len(pieces) == 1:
                uid = row["id"]
            else:
                uid = f"{row['id']}#{i}"
            unit = dict(row)
            unit["uid"] = uid
            unit["text"] = piece
            units.append(unit)
    return units


def tag(article, part=None):
    article = article.replace("-", "_")
    if part:
        part = part.replace("-", "_")
        return f"part_{article}_{part}"
    return f"art_{article}"


def number(base, sup, dashed):
    if sup:
        return f"{base}-{sup.translate(SUPERSCRIPT)}"
    if dashed:
        return f"{base}-{dashed}"
    return base


def resolve(article, known):
    if article in known or "-" in article:
        return article
    for i in range(len(article) - 1, 0, -1):
        candidate = f"{article[:i]}-{article[i:]}"
        if article[i] != "0" and candidate in known:
            return candidate
    return article


def references(text, known):
    found = []

    def take(m):
        before = text[max(0, m.start() - 60):m.start()]
        if OTHER_ACT.search(before):
            return m.group(0)

        parts = []
        part_text = m.group(2) or ""
        for n in ONE_NUMBER.finditer(part_text):
            parts.append(number(n.group(1), n.group(2), n.group(3)))

        for n in ONE_NUMBER.finditer(m.group(1)):
            article = number(n.group(1), n.group(2), n.group(3))
            article = resolve(article, known)
            if parts:
                for p in parts:
                    found.append((article, p))
            else:
                found.append((article, None))
        return " "

    rest = REFERENCE.sub(take, text)
    for m in BARE_ANK.finditer(rest):
        article = number(m.group(1), m.group(2), None)
        article = resolve(article, known)
        found.append((article, None))
    rest = BARE_ANK.sub(" ", rest)
    return found, rest


def dates_in(text):
    found = []
    for pattern in (ISO_DATE, DOT_DATE):
        for m in pattern.finditer(text):
            day = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
            found.append((m.start(), day))

    low = text.lower()
    for m in LT_DAY.finditer(low):
        month_name = m.group(2)
        if month_name in MONTHS:
            month = MONTHS[month_name]
            day_number = int(m.group(3))
            day = f"{m.group(1)}-{month:02d}-{day_number:02d}"
            found.append((m.start(), day))
    for m in LT_MONTH.finditer(low):
        month_name = m.group(2)
        if month_name in MONTHS:
            month = MONTHS[month_name]
            day = f"{m.group(1)}-{month:02d}-01"
            found.append((m.start(), day))

    found.sort()
    days = []
    for position, day in found:
        days.append(day)
    return days


def version_for(question):
    days = dates_in(question)
    if not days:
        return DEFAULT_VERSION
    earlier = []
    for v in VERSIONS:
        if v <= days[0]:
            earlier.append(v)
    if earlier:
        return earlier[-1]
    return VERSIONS[0]


def words(text):
    def plain_number(m):
        sup = m.group(2).translate(SUPERSCRIPT)
        return f"{m.group(1)}_{sup}"

    text = re.sub(r"(\d+)([⁰¹²³⁴⁵⁶⁷⁸⁹]+)", plain_number, text)
    kept = []
    for w in re.findall(r"\w+", text.lower()):
        if w not in STOP:
            kept.append(w)
    return stemmer.stemWords(kept)


class BM25:
    def __init__(self, docs, k1=1.2, b=0.75):
        self.k1 = k1
        self.b = b
        self.tf = []
        for d in docs:
            self.tf.append(Counter(d))
        lengths = [len(d) for d in docs]
        self.len = np.array(lengths, dtype=np.float32)
        self.avg = float(self.len.mean())

        df = Counter()
        for counts in self.tf:
            for term in counts:
                df[term] += 1
        n = len(docs)
        self.idf = {}
        self.common = set()
        for t, f in df.items():
            self.idf[t] = math.log(1 + (n - f + 0.5) / (f + 0.5))
            if f > n / 2:
                self.common.add(t)

    def scores(self, query):
        out = np.zeros(len(self.tf), dtype=np.float32)
        informative = np.zeros(len(self.tf), dtype=bool)
        norm = self.k1 * (1 - self.b + self.b * self.len / self.avg)
        for term in set(query):
            idf = self.idf.get(term)
            if idf is None:
                continue
            counts = []
            for d in self.tf:
                counts.append(d.get(term, 0))
            tf = np.array(counts, dtype=np.float32)
            numerator = idf * tf * (self.k1 + 1)
            denominator = tf + norm
            out += numerator / denominator
            if term not in self.common:
                informative |= tf > 0
        return out, informative


def embed(texts, batch=32):
    vectors = []
    for start in range(0, len(texts), batch):
        body = {"model": EMBED_MODEL, "input": texts[start:start + batch]}
        resp = requests.post(f"{OLLAMA}/api/embed", json=body, timeout=600)
        resp.raise_for_status()
        vectors.extend(resp.json()["embeddings"])
    matrix = np.asarray(vectors, dtype=np.float32)
    lengths = np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix / lengths


def model_digest():
    resp = requests.get(f"{OLLAMA}/api/tags", timeout=60)
    tags = resp.json()["models"]
    for m in tags:
        if m["name"].split(":")[0] == EMBED_MODEL:
            return m["digest"]
    return None


def restore_refs(text, known):
    def fix_number(n):
        article = resolve(n.group(0), known)
        return article.replace("-", "_")

    def fix(m):
        return re.sub(r"\d+", fix_number, m.group(1))

    return REFS.sub(fix, text)


class Retriever:
    def __init__(self, version=DEFAULT_VERSION, dense=True):
        self.version = version
        self.units = load_units(version)
        self.known = set()
        for u in self.units:
            self.known.add(u["article"])
        docs = []
        for u in self.units:
            docs.append(self.bm25_tokens(u))
        self._bm25 = BM25(docs)
        if dense:
            self.vectors = self._dense_index()
        else:
            self.vectors = None

    def bm25_tokens(self, unit):
        own = [tag(unit["article"])]
        if unit["part"]:
            own.append(tag(unit["article"], unit["part"]))
        text = f"{unit['title']}\n{unit['text']}"
        text = restore_refs(text, self.known)
        return own + words(text)

    def query_tokens(self, text):
        refs, rest = references(text, self.known)
        tags = []
        for article, part in refs:
            article_tag = tag(article)
            if article_tag not in tags:
                tags.append(article_tag)
            if part:
                tags.append(tag(article, part))
        rest = restore_refs(rest, self.known)
        return tags + words(rest)

    @staticmethod
    def dense_text(unit):
        return f"{unit['header']}\n{unit['text']}"

    def _dense_index(self):
        docs = [self.dense_text(u) for u in self.units]
        joined = "\n\0".join(docs)
        fingerprint = hashlib.sha256(joined.encode("utf-8")).hexdigest()
        digest = model_digest()
        vec_path = INDEX / f"dense_{self.version}.npy"
        meta_path = INDEX / f"dense_{self.version}.json"
        if vec_path.exists() and meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            vectors = np.load(vec_path)
            same_docs = meta.get("fingerprint") == fingerprint
            same_model = meta.get("model") == EMBED_MODEL
            same_digest = meta.get("digest") == digest
            if same_docs and same_model and same_digest and len(vectors) == len(docs):
                return vectors
        print(f"embedding {len(docs)} units with {EMBED_MODEL}...")
        vectors = embed(docs)
        INDEX.mkdir(parents=True, exist_ok=True)
        np.save(vec_path, vectors)
        meta = {"model": EMBED_MODEL, "digest": digest, "units": len(docs), "fingerprint": fingerprint}
        meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        return vectors

    def _parts(self, scores, n, allowed=None):
        best = {}
        order = np.argsort(-scores, kind="stable")
        for i in order:
            if allowed is not None and not allowed[i]:
                continue
            part = self.units[i]["id"]
            if part not in best:
                best[part] = (int(i), float(scores[i]))
                if len(best) == n:
                    break
        return list(best.items())

    def bm25(self, query, n=CANDIDATES):
        tokens = self.query_tokens(query)
        scores, informative = self._bm25.scores(tokens)
        allowed = informative & (scores > 0)
        return self._parts(scores, n, allowed=allowed)

    def dense(self, query, n=CANDIDATES):
        query_vector = embed([query])[0]
        scores = self.vectors @ query_vector
        return self._parts(scores, n)

    def hybrid(self, query, n=CANDIDATES):
        bm25 = self.bm25(query)
        dense = self.dense(query)

        bm25_ranks = {}
        for rank, hit in enumerate(bm25, 1):
            part = hit[0]
            bm25_ranks[part] = rank
        dense_ranks = {}
        for rank, hit in enumerate(dense, 1):
            part = hit[0]
            dense_ranks[part] = rank

        unit = {}
        for part, position in bm25 + dense:
            if part not in unit:
                unit[part] = position[0]

        fused = {}
        for part in unit:
            shares = []
            if part in bm25_ranks:
                shares.append(1.0 / (RRF_K + bm25_ranks[part]))
            if part in dense_ranks:
                shares.append(1.0 / (RRF_K + dense_ranks[part]))
            fused[part] = sum(shares)

        missing = CANDIDATES + 1

        def order(part):
            bm25_rank = bm25_ranks.get(part, missing)
            dense_rank = dense_ranks.get(part, missing)
            best = min(bm25_rank, dense_rank)
            return -fused[part], best, dense_rank, bm25_rank

        ranked = sorted(unit, key=order)
        result = []
        for part in ranked[:n]:
            result.append((part, (unit[part], fused[part])))
        return result

    def search(self, query, method="dense", k=5):
        rank_parts = getattr(self, method)
        ranking = rank_parts(query)
        hits = []
        for part, position in ranking[:k]:
            index, score = position
            hit = dict(self.units[index])
            hit["score"] = score
            hits.append(hit)
        return hits


def main():
    parser = argparse.ArgumentParser(description="Search ANK article parts")
    parser.add_argument("query")
    parser.add_argument("--method", choices=["bm25", "dense", "hybrid", "all"], default="all")
    parser.add_argument("--k", type=int, default=5)
    version_help = "default: chosen from a date in the query, else the current version"
    parser.add_argument("--version", choices=VERSIONS, help=version_help)
    args = parser.parse_args()

    version = args.version
    if not version:
        version = version_for(args.query)
    retriever = Retriever(version)

    if args.method == "all":
        methods = ["bm25", "dense", "hybrid"]
    else:
        methods = [args.method]
    for method in methods:
        print(f"\n{method}:")
        hits = retriever.search(args.query, method, args.k)
        for rank, hit in enumerate(hits, 1):
            title = hit["title"][:80]
            print(f"  {rank}. {hit['label']:<10} {hit['score']:.4f}  {title}")


if __name__ == "__main__":
    main()
