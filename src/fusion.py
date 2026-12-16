import argparse

from evaluate import SPLITS, check_frozen, frac, load_questions, mcnemar, rank_of, table, write
from retrieve import Retriever, embed, version_for

DEPTH = 10
K = 5


def minmax(scores):
    low = scores.min()
    high = scores.max()
    if low == high:
        return scores * 0
    return (scores - low) / (high - low)


def zscore(scores):
    if scores.std() == 0:
        return scores * 0
    return (scores - scores.mean()) / scores.std()


def mix(dense, bm25, weight):
    return weight * dense + (1 - weight) * bm25


def rankings(retriever, question):
    dense = retriever.vectors @ embed([question])[0]
    tokens = retriever.query_tokens(question)
    bm25, informative = retriever._bm25.scores(tokens)
    bm25 = bm25 * informative

    found = {
        "dense": retriever.dense(question),
        "bm25": retriever.bm25(question),
        "rrf": retriever.hybrid(question),
        "minmax 80/20": retriever._parts(mix(minmax(dense), minmax(bm25), 0.8), DEPTH),
        "minmax 50/50": retriever._parts(mix(minmax(dense), minmax(bm25), 0.5), DEPTH),
        "zscore 80/20": retriever._parts(mix(zscore(dense), zscore(bm25), 0.8), DEPTH),
        "zscore 50/50": retriever._parts(mix(zscore(dense), zscore(bm25), 0.5), DEPTH),
    }
    result = {}
    for name in found:
        result[name] = [hit[0] for hit in found[name][:DEPTH]]
    return result


def in_top(rank):
    return rank is not None and rank <= K


def count_top(rows, name, wording=None):
    total = 0
    found = 0
    for row in rows:
        if wording and row["wording"] != wording:
            continue
        total += 1
        if in_top(row["ranks"][name]):
            found += 1
    return frac(found, total)


def against_dense(rows, name):
    better = 0
    worse = 0
    for row in rows:
        here = in_top(row["ranks"][name])
        dense = in_top(row["ranks"]["dense"])
        if here and not dense:
            better += 1
        if dense and not here:
            worse += 1
    return better, worse


def main():
    parser = argparse.ArgumentParser(description="Compare ways to mix bge-m3 and BM25")
    parser.add_argument("--split", default="dev", choices=SPLITS)
    args = parser.parse_args()
    check_frozen(args.split)

    retrievers = {}
    rows = []
    for q in load_questions(args.split):
        if not q["gold"]:
            continue
        version = version_for(q["question"])
        if version not in retrievers:
            retrievers[version] = Retriever(version)
        ranks = {}
        ranked = rankings(retrievers[version], q["question"])
        for name in ranked:
            ranks[name] = rank_of(q["gold"], ranked[name])
            if version != q["version"]:
                ranks[name] = None
        rows.append({"id": q["id"], "type": q["type"], "wording": q["wording"], "gold": q["gold"], "ranks": ranks})

    body = []
    for name in rows[0]["ranks"]:
        first = 0
        reciprocal = 0
        for row in rows:
            rank = row["ranks"][name]
            if rank == 1:
                first += 1
            if rank:
                reciprocal += 1 / rank
        better, worse = against_dense(rows, name)
        body.append((name, frac(first, len(rows)), count_top(rows, name), count_top(rows, name, "legal"),
                     count_top(rows, name, "everyday"), f"{reciprocal / len(rows):.3f}", better, worse,
                     f"{mcnemar(better, worse):.3f}"))

    header = ("method", "hit@1", "recall@5", "recall@5 legal", "recall@5 everyday", "MRR@10",
              "better than dense", "worse than dense", "p")
    lines = [f"# Ways to mix bge-m3 and BM25 on {args.split} ({len(rows)} questions)", ""]
    lines.append("80/20 means 0.8 of the bge-m3 score and 0.2 of the BM25 score. The weights were not tuned.")
    lines += ["", table(header, body)]
    write(f"fusion_{args.split}", rows, "\n".join(lines))


if __name__ == "__main__":
    main()
