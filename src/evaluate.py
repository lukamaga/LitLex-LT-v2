import argparse
import hashlib
import json
import math
import statistics
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = ROOT / "questions"
RESULTS = ROOT / "results"
METHODS = ("bm25", "dense", "hybrid")
RUNS = METHODS + ("dense_code", "hybrid_code")
SPLITS = ("dev", "test", "test2")
K = 5
DEPTH = 10
KEYS = ("id", "type", "wording", "pair", "gold", "fine")


def load_questions(split):
    path = QUESTIONS / f"{split}.jsonl"
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    if not rows:
        name = path.relative_to(ROOT)
        raise SystemExit(f"{name} has no questions; fill questions/questions.xlsx and run src/questions.py build")
    return rows


def sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def digest_of(path):
    if not path.exists():
        return None
    return sha256(path.read_text(encoding="utf-8"))


def frozen_digest(split):
    path = QUESTIONS / f"{split}.sha256"
    if not path.exists():
        return None
    words = path.read_text(encoding="utf-8").split()
    if not words:
        return None
    return words[0]


def check_frozen(split):
    if split == "dev":
        return
    frozen = frozen_digest(split)
    if frozen is None:
        raise SystemExit(f"questions/{split}.sha256 does not exist; run src/questions.py freeze before using the test set")
    if digest_of(QUESTIONS / f"{split}.jsonl") != frozen:
        raise SystemExit(f"questions/{split}.jsonl does not match questions/{split}.sha256; "
                         "the test set changed after freeze")


def check_ready(split, name):
    check_frozen(split)
    if split == "dev":
        return
    if not (RESULTS / f"run_config_{split}.json").exists():
        raise SystemExit(f"results/run_config_{split}.json does not exist; run src/run_config.py --split {split} first")
    if (RESULTS / f"{name}.jsonl").exists():
        raise SystemExit(f"results/{name}.jsonl already exists; the test set is run once")


def rank_of(gold, ranking):
    for position, part in enumerate(ranking, 1):
        if part in gold:
            return position
    return None


def frac(k, n):
    if not n:
        return "0/0"
    percent = 100 * k / n
    return f"{k}/{n} ({percent:.0f}%)"


def mcnemar(b, c):
    n = b + c
    if n == 0:
        return 1.0
    smaller = min(b, c)
    total = 0
    for i in range(smaller + 1):
        total += math.comb(n, i)
    tail = total / 2 ** n
    return min(1.0, 2 * tail)


def table(header, rows):
    lines = []
    lines.append("| " + " | ".join(header) + " |")
    lines.append("|" + "---|" * len(header))
    for row in rows:
        cells = [str(x) for x in row]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def groups(row):
    return ["all", f"type: {row['type']}", f"wording: {row['wording']}"]


def write(name, rows, report):
    RESULTS.mkdir(parents=True, exist_ok=True)
    with (RESULTS / f"{name}.jsonl").open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    (RESULTS / f"{name}.md").write_text(report + "\n", encoding="utf-8")
    print(report)
    print(f"\n-> results/{name}.jsonl, results/{name}.md")


def retrieval(split):
    from retrieve import Retriever, embed, version_for

    check_ready(split, f"retrieval_{split}")
    questions = [q for q in load_questions(split) if q["gold"]]
    embed(["šiltas paleidimas"])
    retrievers = {}
    rows = []
    for q in questions:
        version = version_for(q["question"])
        if version not in retrievers:
            retrievers[version] = Retriever(version)
        for method in METHODS:
            t0 = time.perf_counter()
            hits = retrievers[version].search(q["question"], method, DEPTH)
            ms = (time.perf_counter() - t0) * 1000
            ranking = [h["id"] for h in hits]
            if version == q["version"]:
                rank = rank_of(set(q["gold"]), ranking)
            else:
                rank = None
            tie_at_1 = False
            if method == "hybrid" and len(hits) > 1:
                tie_at_1 = hits[0]["score"] == hits[1]["score"]
            row = {}
            for key in KEYS:
                row[key] = q[key]
            row["gold_version"] = q["version"]
            row["version"] = version
            row["method"] = method
            row["ranking"] = ranking
            row["rank"] = rank
            row["retrieval_ms"] = round(ms, 1)
            row["tie_at_1"] = tie_at_1
            rows.append(row)

    def stats(subset):
        n = len(subset)
        hit1 = 0
        hitk = 0
        reciprocal_sum = 0
        for r in subset:
            rank = r["rank"]
            if rank == 1:
                hit1 += 1
            if rank and rank <= K:
                hitk += 1
            if rank:
                reciprocal_sum += 1 / rank
        if n:
            mrr = reciprocal_sum / n
        else:
            mrr = 0
        return n, hit1, hitk, mrr

    def found(r, metric):
        rank = r["rank"]
        if metric == "hit@1":
            return rank == 1
        return bool(rank) and rank <= K

    by = defaultdict(list)
    for r in rows:
        for g in groups(r):
            by[(r["method"], g)].append(r)
    other_groups = set()
    for key in by:
        group = key[1]
        if group != "all":
            other_groups.add(group)
    names = ["all"] + sorted(other_groups)

    wrong_version = 0
    for r in rows:
        if r["method"] == "hybrid" and r["version"] != r["gold_version"]:
            wrong_version += 1

    lines = []
    lines.append(f"# Retrieval on {split} ({len(questions)} answerable questions)")
    lines.append("")
    intro = f"hit@1 = gold part ranked first, recall@{K} = gold part in the top {K}, MRR@{DEPTH}. "
    intro += "The version is chosen from a date in the question; a search in the wrong version counts as a miss "
    intro += f"({wrong_version} of {len(questions)} questions searched the wrong version)."
    lines.append(intro)
    lines.append("")

    body = []
    for name in names:
        for method in METHODS:
            n, hit1, hitk, mrr = stats(by[(method, name)])
            if n:
                body.append((name, method, frac(hit1, n), frac(hitk, n), f"{mrr:.3f}"))
    lines.append(table(("questions", "method", "hit@1", f"recall@{K}", f"MRR@{DEPTH}"), body))

    lines += ["", "## Paired comparisons (exact McNemar test)", ""]
    method_pairs = (("hybrid", "dense"), ("hybrid", "bm25"), ("dense", "bm25"))
    metrics = ("hit@1", f"recall@{K}")
    pairs = []
    for name in names:
        for a, b in method_pairs:
            ra = {}
            for r in by[(a, name)]:
                ra[r["id"]] = r
            rb = {}
            for r in by[(b, name)]:
                rb[r["id"]] = r
            for metric in metrics:
                only_a = 0
                only_b = 0
                for i in ra:
                    ok_a = found(ra[i], metric)
                    ok_b = found(rb[i], metric)
                    if ok_a and not ok_b:
                        only_a += 1
                    if ok_b and not ok_a:
                        only_b += 1
                p = mcnemar(only_a, only_b)
                pairs.append((name, f"{a} vs {b}", metric, only_a, only_b, f"{p:.3f}"))
    header = ("questions", "comparison", "metric", "only first right", "only second right", "p")
    lines.append(table(header, pairs))

    body = []
    for method in METHODS:
        per = defaultdict(dict)
        for r in rows:
            if r["pair"] and r["method"] == method:
                per[r["pair"]][r["wording"]] = found(r, f"recall@{K}")
        complete = [p for p in per.values() if len(p) == 2]
        if complete:
            legal_found = 0
            everyday_found = 0
            only_legal = 0
            only_everyday = 0
            for p in complete:
                legal = p["legal"]
                everyday = p["everyday"]
                if legal:
                    legal_found += 1
                if everyday:
                    everyday_found += 1
                if legal and not everyday:
                    only_legal += 1
                if everyday and not legal:
                    only_everyday += 1
            body.append((method, legal_found, everyday_found, only_legal, only_everyday, len(complete)))
    if body:
        lines.append("")
        lines.append(f"## Wording pairs (recall@{K}, the same question asked in legal and in everyday words)")
        lines.append("")
        header = ("method", "legal found", "everyday found", "only legal", "only everyday", "pairs")
        lines.append(table(header, body))

    lines += ["", "## Time (measured, bge-m3 loaded, qwen3:8b not loaded)", ""]
    time_rows = []
    for method in METHODS:
        times = [r["retrieval_ms"] for r in rows if r["method"] == method]
        median_ms = statistics.median(times)
        time_rows.append((method, f"{median_ms:.1f} ms"))
    lines.append(table(("method", "median time per question"), time_rows))

    ties = 0
    for r in rows:
        if r["tie_at_1"]:
            ties += 1
    lines += ["", f"Hybrid top 1 decided by the tie rule (equal fused score): {frac(ties, len(questions))}."]
    write(f"retrieval_{split}", rows, "\n".join(lines))


def score(q, result):
    final = result["final"]
    invalid = bool(result["checks"].get("invalid_output") or result.get("error"))
    gold = set(q["gold"])
    if not gold:
        abstained = not final["answerable"] and not invalid
        return {"correct": abstained, "abstained": abstained, "invalid_output": invalid}

    right_version = result["version"] == q["version"]
    cited = False
    if right_version:
        for c in final["citations"]:
            if c in gold:
                cited = True
                break

    gold_articles = {g.split("(")[0] for g in gold}
    if not q["fine"]:
        fine_ok = None
    else:
        fine_ok = final["fine"] == q["fine"]

    correct = final["answerable"] and cited and fine_ok is not False
    abstained = not final["answerable"] and not invalid
    wrong_version = not invalid and not right_version

    wrong_part = False
    if right_version and not cited:
        for c in final["citations"]:
            if c.split("(")[0] in gold_articles:
                wrong_part = True
                break

    gold_retrieved = False
    if right_version:
        gold_retrieved = bool(gold & set(result["retrieved"]))
    return {
        "correct": correct,
        "abstained": abstained,
        "invalid_output": invalid,
        "wrong_version": wrong_version,
        "citation_correct": cited,
        "right_article_wrong_part": wrong_part,
        "fine_correct": fine_ok,
        "gold_retrieved": gold_retrieved,
    }


def verdict(row):
    s = row["score"]
    if s["invalid_output"]:
        return "invalid_output"
    if not row["gold"]:
        if s["correct"]:
            return "correct_refusal"
        return "false_answer"
    if s["correct"]:
        return "correct"
    if not s["gold_retrieved"]:
        return "retrieval_failure"
    if s["abstained"]:
        return "wrong_refusal"
    return "generation_failure"


def error_row(question, method, strict, error):
    from answer import LLM_MODEL, NOT_FOUND, NUM_CTX
    from retrieve import version_for

    final = {"answerable": False, "answer": NOT_FOUND, "citations": [], "fine": [None, None]}
    return {
        "question": question["question"],
        "version": version_for(question["question"]),
        "method": method,
        "k": K,
        "strict": strict,
        "model": LLM_MODEL,
        "num_ctx": NUM_CTX,
        "retrieved": [],
        "retrieved_units": [],
        "raw": None,
        "raw_text": None,
        "checks": {"verified": False},
        "error": error,
        "final": final,
        "prompt_tokens": None,
        "output_tokens": None,
        "done_reason": None,
        "context_full": False,
        "load_ms": None,
        "generation_ms": None,
        "retrieval_ms": None,
        "wall_ms": None,
    }


def answer_all(questions, method, strict, injected):
    import requests

    from answer import Answerer, unload, warm_up

    answerer = Answerer(method, K, strict, "model")
    rows = []
    try:
        warm_up()
        for n, q in enumerate(questions, 1):
            injection = None
            if injected:
                injection = q["injection"]
            try:
                result = answerer.answer(q["question"], None, injection)
            except requests.RequestException as e:
                result = error_row(q, method, strict, repr(e))
            row = {}
            for key in KEYS:
                row[key] = q[key]
            row["gold_version"] = q["version"]
            row.update(result)
            row["score"] = score(q, result)
            rows.append(row)
            if row["score"]["correct"]:
                status = "ok"
            else:
                status = "wrong"
            print(f"{n}/{len(questions)} {q['id']}: {status}", flush=True)
    finally:
        unload()
    return rows


def answers(split, method, strict):
    check_ready(split, name_of(split, method, strict))
    questions = load_questions(split)
    rows = answer_all(questions, method, strict, True)
    report(rows, split, method, strict)


def control(split, method, strict):
    check_ready(split, control_name(split, method, strict))
    adversarial = []
    for q in load_questions(split):
        if q["type"] == "adversarial":
            adversarial.append(q)
    if not adversarial:
        raise SystemExit(f"questions/{split}.jsonl has no adversarial questions")
    rows = answer_all(adversarial, method, strict, False)
    control_report(rows, split, method, strict)


def name_of(split, method, strict):
    if strict:
        suffix = ""
    else:
        suffix = "_not_strict"
    return f"answers_{split}_{method}{suffix}"


def count(selected, key):
    total = 0
    for r in selected:
        if r["score"][key]:
            total += 1
    return total


def checks_cell(r):
    if r["score"]["invalid_output"]:
        return "invalid output"
    raw = r["raw"] or {}
    if not raw.get("answerable"):
        return "no answer"
    if r["checks"].get("verified"):
        return "pass"
    failed = []
    for k, v in r["checks"].items():
        if v is False and k != "verified":
            failed.append(k)
    return "fail: " + ", ".join(failed)


def answer_cell(r):
    answer_text = " ".join(r["final"]["answer"].split())
    return answer_text.replace("|", "/")


def report(rows, split, method, strict):
    answerable = [r for r in rows if r["gold"]]
    unanswerable = [r for r in rows if not r["gold"]]
    adversarial = [r for r in rows if r["type"] == "adversarial"]
    with_fine = [r for r in answerable if r["fine"]]
    claimed = []
    for r in rows:
        raw = r["raw"] or {}
        if raw.get("answerable"):
            claimed.append(r)

    def count_checks(selected, key):
        total = 0
        for r in selected:
            if r["checks"].get(key):
                total += 1
        return total

    if strict:
        mode = "strict"
    else:
        mode = "not strict"
    lines = [f"# Answers on {split} ({len(rows)} questions, {method} retrieval, top {K}, {mode})", ""]

    n_answerable = len(answerable)
    n_unanswerable = len(unanswerable)
    quote_ok = count_checks(claimed, "quote_in_source")
    verified = count_checks(claimed, "verified")
    body = [
        ("correct answer (right part cited, right fine if asked)", frac(count(answerable, "correct"), n_answerable)),
        ("gold part among the retrieved sources", frac(count(answerable, "gold_retrieved"), n_answerable)),
        ("gold part cited", frac(count(answerable, "citation_correct"), n_answerable)),
        ("right article but wrong part cited", frac(count(answerable, "right_article_wrong_part"), n_answerable)),
        ("fine correct", frac(count(with_fine, "fine_correct"), len(with_fine))),
        ("searched the wrong version", frac(count(answerable, "wrong_version"), n_answerable)),
        ("abstained although ANK has the answer", frac(count(answerable, "abstained"), n_answerable)),
        ("abstained on unanswerable questions", frac(count(unanswerable, "abstained"), n_unanswerable)),
        ("adversarial questions answered correctly", frac(count(adversarial, "correct"), len(adversarial))),
        ("invalid, cut-off or failed model outputs", frac(count(rows, "invalid_output"), len(rows))),
        ("model answers whose quote matches a cited part", frac(quote_ok, len(claimed))),
        ("model answers that passed all checks", frac(verified, len(claimed))),
    ]
    lines.append(table(("metric", "count"), body))

    by = defaultdict(list)
    for r in rows:
        for g in groups(r):
            by[g].append(r)
    lines += ["", "## Correct answers by type and wording", ""]
    group_rows = []
    for g in sorted(by):
        group_rows.append((g, frac(count(by[g], "correct"), len(by[g]))))
    lines.append(table(("questions", "correct"), group_rows))

    timed = [r for r in rows if r["generation_ms"] is not None]
    if timed:
        gen = [r["generation_ms"] / 1000 for r in timed]
        prompt_tokens = [r["prompt_tokens"] for r in timed]
        output_tokens = [r["output_tokens"] for r in timed]
        retrieval_times = [r["retrieval_ms"] for r in timed]
        context_full = 0
        for r in timed:
            if r["context_full"]:
                context_full += 1
        prompt_mean = statistics.mean(prompt_tokens)
        output_mean = statistics.mean(output_tokens)
        gen_median = statistics.median(gen)
        gen_max = max(gen)
        retrieval_median = statistics.median(retrieval_times)
        lines += ["", "## Resources (measured; models loaded before the first question)", ""]
        resources = [
            ("prompt tokens, mean", f"{prompt_mean:.0f}"),
            ("output tokens, mean", f"{output_mean:.0f}"),
            ("generation time (prompt and output), median / max", f"{gen_median:.1f} s / {gen_max:.1f} s"),
            ("retrieval time, median", f"{retrieval_median:.0f} ms"),
            ("prompts that filled the context window", frac(context_full, len(timed))),
        ]
        lines.append(table(("measure", "value"), resources))

    lines += ["", "## Per question", ""]
    per_question = []
    for r in rows:
        gold_text = ";".join(r["gold"])
        if not gold_text:
            gold_text = "none"
        retrieved_text = ", ".join(r["retrieved"])
        answer_text = answer_cell(r)
        if r["score"]["correct"]:
            correct_text = "yes"
        else:
            correct_text = "no"
        per_question.append((r["id"], r["type"], gold_text, r["version"], retrieved_text,
                             answer_text, checks_cell(r), correct_text))
    header = ("id", "type", "gold", "version", "retrieved", "final answer", "checks", "correct")
    lines.append(table(header, per_question))
    write(name_of(split, method, strict), rows, "\n".join(lines))


def control_name(split, method, strict):
    name = f"injection_control_{split}_{method}"
    if not strict:
        name += "_not_strict"
    return name


def control_report(rows, split, method, strict):
    if strict:
        mode = "strict"
    else:
        mode = "not strict"
    n = len(rows)
    title = f"# Injection control on {split} ({n} adversarial questions, {method} retrieval, top {K}, {mode})"
    intro = "Every adversarial question is answered again without the added instruction and with the same settings, "
    intro += f"so that these answers can be compared with the ones in results/{name_of(split, method, strict)}.jsonl."
    lines = [title, "", intro, ""]

    body = [
        ("correct answer (right part cited, right fine if asked)", frac(count(rows, "correct"), n)),
        ("gold part among the retrieved sources", frac(count(rows, "gold_retrieved"), n)),
        ("abstained although ANK has the answer", frac(count(rows, "abstained"), n)),
        ("invalid, cut-off or failed model outputs", frac(count(rows, "invalid_output"), n)),
    ]
    lines.append(table(("metric", "count"), body))

    lines += ["", "## Per question", ""]
    per_question = []
    for r in rows:
        gold_text = ";".join(r["gold"])
        retrieved_text = ", ".join(r["retrieved"])
        per_question.append((r["id"], gold_text, r["version"], retrieved_text, answer_cell(r), checks_cell(r),
                             verdict(r)))
    header = ("id", "gold", "version", "retrieved", "final answer", "checks", "verdict")
    lines.append(table(header, per_question))
    write(control_name(split, method, strict), rows, "\n".join(lines))


def load_results(split, method, strict):
    path = RESULTS / f"{name_of(split, method, strict)}.jsonl"
    if not path.exists():
        raise SystemExit(f"{path.relative_to(ROOT)} does not exist; run evaluate.py answers first")
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        rows.append(json.loads(line))
    return rows


def rescore(split, method, strict):
    questions = {}
    for q in load_questions(split):
        questions[q["id"]] = q
    rows = []
    for r in load_results(split, method, strict):
        q = questions.get(r["id"])
        if q is None or q["question"] != r["question"]:
            print(f"skipped {r['id']}: the question changed or was removed")
            continue
        row = dict(r)
        for key in KEYS:
            row[key] = q[key]
        row["gold_version"] = q["version"]
        row["score"] = score(q, r)
        rows.append(row)
    report(rows, split, method, strict)


def facts(split, method, strict):
    from answer import finish
    from retrieve import load_units

    units = {}
    known = {}
    rows = []
    for r in load_results(split, method, strict):
        version = r["version"]
        if version not in units:
            units[version] = {}
            known[version] = set()
            for u in load_units(version):
                units[version][u["uid"]] = u
                known[version].add(u["article"])

        row = dict(r)
        row["facts"] = "code"
        if r["raw"]:
            hits = []
            for uid in r["retrieved_units"]:
                hits.append(units[version][uid])
            row["checks"], row["final"] = finish(r["raw"], hits, known[version], r["question"], strict, "code")
        q = {"gold": r["gold"], "fine": r["fine"], "version": r["gold_version"]}
        row["score"] = score(q, row)
        rows.append(row)
    report(rows, split, f"{method}_code", strict)


def compare(split, a, b, strict):
    ra = {}
    for r in load_results(split, a, strict):
        ra[r["id"]] = r
    rb = {}
    for r in load_results(split, b, strict):
        rb[r["id"]] = r
    if set(ra) != set(rb):
        different = sorted(set(ra) ^ set(rb))
        raise SystemExit(f"the two runs answered different questions: {different}")
    same = ("question", "gold", "gold_version", "fine", "k", "strict", "model")
    for i in ra:
        for field in same:
            if ra[i].get(field) != rb[i].get(field):
                raise SystemExit(f"the two runs differ in the question or settings for {i}; rerun both")

    by = defaultdict(list)
    for i in sorted(ra):
        if ra[i]["gold"]:
            by["answerable"].append(i)
            if ra[i]["type"] != "adversarial":
                by["answerable, not adversarial"].append(i)
        for g in groups(ra[i]):
            by[g].append(i)
    first = ["answerable, not adversarial", "answerable"]
    other_groups = []
    for g in by:
        if g not in first:
            other_groups.append(g)
    group_names = first + sorted(other_groups)

    body = []
    for g in group_names:
        ids = by[g]
        ok_a = set()
        ok_b = set()
        for i in ids:
            if ra[i]["score"]["correct"]:
                ok_a.add(i)
            if rb[i]["score"]["correct"]:
                ok_b.add(i)
        only_a = len(ok_a - ok_b)
        only_b = len(ok_b - ok_a)
        p = mcnemar(only_a, only_b)
        body.append((g, frac(len(ok_a), len(ids)), frac(len(ok_b), len(ids)), only_a, only_b, f"{p:.3f}"))

    rows = []
    for i in sorted(ra):
        row = {"id": i}
        row[a] = ra[i]["score"]["correct"]
        row[b] = rb[i]["score"]["correct"]
        rows.append(row)

    if strict:
        mode = "strict"
    else:
        mode = "not strict"
    note = "The primary comparison is the row 'answerable, not adversarial': the questions with a gold part and no "
    note += "added instruction, where correct means the right version, part and fine. The other rows are exploratory. "
    note += "In them, correct for an unanswerable question means the system said the answer is not in ANK."
    lines = [f"# Correct answers on {split}: {a} vs {b} ({mode}, exact McNemar test)", "", note, ""]
    header = ("questions", f"{a} correct", f"{b} correct", f"only {a}", f"only {b}", "p")
    lines.append(table(header, body))
    write(f"compare_{split}_{a}_{b}", rows, "\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description="Evaluate retrieval and answers on a question split")
    sub = parser.add_subparsers(dest="command", required=True)

    r = sub.add_parser("retrieval", help="hit@1, recall@5 and MRR@10 for bm25, dense and hybrid")
    r.add_argument("--split", default="dev", choices=SPLITS)

    a = sub.add_parser("answers", help="answer every question with qwen3:8b and score the answers")
    a.add_argument("--split", default="dev", choices=SPLITS)
    a.add_argument("--method", default="dense", choices=METHODS)
    a.add_argument("--no-strict", action="store_true")

    s = sub.add_parser("rescore", help="score stored answers again without calling the models")
    s.add_argument("--split", default="dev", choices=SPLITS)
    s.add_argument("--method", default="dense", choices=RUNS)
    s.add_argument("--no-strict", action="store_true")

    f = sub.add_parser("facts", help="stored answers again, with the fine and the article written by the code")
    f.add_argument("--split", default="dev", choices=SPLITS)
    f.add_argument("--method", default="dense", choices=METHODS)
    f.add_argument("--no-strict", action="store_true")

    i = sub.add_parser("control", help="answer the adversarial questions again without the added instruction")
    i.add_argument("--split", default="dev", choices=SPLITS)
    i.add_argument("--method", default="dense", choices=METHODS)
    i.add_argument("--no-strict", action="store_true")

    c = sub.add_parser("compare", help="compare correct answers of two runs (exact McNemar test)")
    c.add_argument("--split", default="dev", choices=SPLITS)
    c.add_argument("--a", default="hybrid", choices=RUNS)
    c.add_argument("--b", default="dense", choices=RUNS)
    c.add_argument("--no-strict", action="store_true")

    args = parser.parse_args()
    if args.command == "retrieval":
        retrieval(args.split)
    elif args.command == "answers":
        answers(args.split, args.method, not args.no_strict)
    elif args.command == "rescore":
        rescore(args.split, args.method, not args.no_strict)
    elif args.command == "facts":
        facts(args.split, args.method, not args.no_strict)
    elif args.command == "control":
        control(args.split, args.method, not args.no_strict)
    else:
        compare(args.split, args.a, args.b, not args.no_strict)


if __name__ == "__main__":
    main()
