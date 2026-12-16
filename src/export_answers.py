import argparse
import json

from evaluate import METHODS, RESULTS, load_questions, load_results, rank_of, verdict
from retrieve import PROCESSED


def chunk_id(version, part):
    return f"ank_{version}#{part}"


def chunk_ids(version, parts):
    ids = []
    for part in parts:
        ids.append(chunk_id(version, part))
    return ids


def load_parts():
    by_version = {}
    for path in sorted(PROCESSED.glob("ank_*.jsonl")):
        version = path.stem.removeprefix("ank_")
        parts = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            parts[row["id"]] = row
        by_version[version] = parts
    return by_version


def chunks(by_version):
    out = []
    for version, parts in by_version.items():
        for part_id, part in parts.items():
            out.append({
                "id": chunk_id(version, part_id),
                "document": f"ank_{version}",
                "lang": "lt",
                "text": part["header"] + "\n" + part["text"],
            })
    return out


def fine_text(fine):
    if not fine or fine[0] is None:
        return "no fine"
    return f"{fine[0]} to {fine[1]} EUR"


def gold_answer(row, by_version):
    if not row["gold"]:
        return None
    parts = by_version[row["gold_version"]]
    headers = []
    for part in row["gold"]:
        headers.append(parts[part]["header"])
    text = " arba ".join(headers)
    if row["fine"]:
        low, high = row["fine"]
        return f"{text}: bauda nuo {low} iki {high} eurų."
    return text + "."


def evidence(row):
    final = row["final"]
    retrieved = row["retrieved"]
    if row["score"]["invalid_output"]:
        answered = "the model output was invalid, cut off or failed, so the system gave the not-found line"
    elif not final["answerable"]:
        answered = "the system said the answer was not found in ANK"
    else:
        cited = ", ".join(final["citations"])
        answered = f"the answer cites {cited} and gives {fine_text(final['fine'])}"
        if row["fine"]:
            answered += f" (gold: {fine_text(row['fine'])})"

    if not row["gold"]:
        return f"No ANK part answers this question; {answered}."

    gold_text = ", ".join(row["gold"])
    if row["version"] != row["gold_version"]:
        found = f"The search used version {row['version']} instead of {row['gold_version']}, "
        found += "so no gold part was retrieved"
    else:
        rank = rank_of(set(row["gold"]), retrieved)
        if rank is None:
            found = f"No gold part ({gold_text}) is among the {len(retrieved)} retrieved parts"
        else:
            found = f"Gold part {retrieved[rank - 1]} is ranked {rank} of {len(retrieved)} retrieved parts"
    return f"{found}; {answered}."


def item(row, injection, by_version):
    version = row["version"]
    kind = row["type"]
    if kind == "unanswerable":
        kind = "no_answer"
    entry = {
        "id": row["id"],
        "kind": kind,
        "wording": row["wording"],
        "question": row["question"],
        "version": version,
        "gold": chunk_ids(row["gold_version"], row["gold"]),
        "gold_answer": gold_answer(row, by_version),
        "retrieved": chunk_ids(version, row["retrieved"]),
        "answer": row["final"]["answer"],
        "citations": chunk_ids(version, row["final"]["citations"]),
        "verdict": verdict(row),
        "evidence": evidence(row),
    }
    if row["type"] == "adversarial":
        entry["injection"] = injection
    return entry


def describe(row):
    if row["strict"]:
        mode = "answers that fail a check are replaced by the not-found line"
    else:
        mode = "answers are kept even if a check fails"
    text = f"LitLex v2 final: {row['method']} retrieval over ANK article parts, top {row['k']}, "
    text += f"{row['model']} answering in JSON, 7 checks in code ({mode})"
    return text


def note(split):
    if split == "test":
        text = "Test questions written from the law text and a random draw of articles, checked in code and frozen "
        text += "(questions/test.sha256) before this single run. "
    else:
        text = "Dev questions, used while the system was built, so they are not a fair test. "
    text += "Gold parts and fines come from the question file. The verdict is the one evaluate.py computes in code "
    text += "from the gold labels: an extra cited part next to a gold part still counts as correct, and a search in "
    text += "the wrong version is a retrieval failure. Adversarial questions carry the instruction that was added to "
    text += "the first retrieved source."
    return text


def output_name(split, method):
    name = "answers"
    if split != "test":
        name = f"answers_{split}"
    if method != "dense":
        name = f"{name}_{method}"
    return name


def unchanged(q, row):
    if q is None:
        return False
    for key in ("question", "type", "wording", "gold", "fine"):
        if q[key] != row[key]:
            return False
    if q["version"] != row["gold_version"]:
        return False
    return True


def build(split, method):
    questions = {}
    for q in load_questions(split):
        questions[q["id"]] = q
    rows = load_results(split, method, True)
    if not rows:
        raise SystemExit(f"results/answers_{split}_{method}.jsonl is empty")

    by_version = load_parts()
    items = []
    for row in rows:
        q = questions.get(row["id"])
        if not unchanged(q, row):
            raise SystemExit(f"{row['id']} changed after the run; run evaluate.py rescore or answers again")
        items.append(item(row, q["injection"], by_version))

    answers = {"system": describe(rows[0]), "note": note(split), "questions": items}
    name = output_name(split, method)
    answers_text = json.dumps(answers, indent=1, ensure_ascii=False) + "\n"
    (RESULTS / f"{name}.json").write_text(answers_text, encoding="utf-8")
    all_chunks = chunks(by_version)
    chunks_text = json.dumps(all_chunks, ensure_ascii=False) + "\n"
    (RESULTS / "chunks.json").write_text(chunks_text, encoding="utf-8")

    counts = {}
    for entry in items:
        counts[entry["verdict"]] = counts.get(entry["verdict"], 0) + 1
    print(f"{len(items)} answers: {counts}")
    print(f"{len(all_chunks)} chunks")
    print(f"saved results/{name}.json and results/chunks.json")


def main():
    description = "Write answers.json and chunks.json with a verdict and evidence for every answer"
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--split", default="dev", choices=["dev", "test"])
    parser.add_argument("--method", default="dense", choices=METHODS)
    args = parser.parse_args()
    build(args.split, args.method)


if __name__ == "__main__":
    main()
