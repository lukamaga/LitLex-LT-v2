import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from ltnum import ranges

SEED = 2026


def load(version):
    rows = []
    path = ROOT / "data" / "processed" / f"ank_{version}.jsonl"
    for line in path.read_text(encoding="utf-8").splitlines():
        rows.append(json.loads(line))
    return rows


def fine_part(row):
    text = row["text"]
    if row["repealed"] or "juridinių asmenų" in text or "užtraukia" not in text:
        return False
    return len(ranges(text)) == 1


def main():
    dev_articles = set()
    for line in (ROOT / "questions" / "dev.jsonl").read_text(encoding="utf-8").splitlines():
        for g in json.loads(line)["gold"]:
            dev_articles.add(g.split("(")[0])

    new = load("2026-11-01")
    new_by_id = {}
    for r in new:
        new_by_id[r["id"]] = r
    old_by_id = {}
    for r in load("2026-01-12"):
        old_by_id[r["id"]] = r

    changes_path = ROOT / "data" / "processed" / "changes_2026-01-12_2026-11-01.jsonl"
    version_pool = []
    for line in changes_path.read_text(encoding="utf-8").splitlines():
        c = json.loads(line)
        if c["kind"] != "changed" or c["old_id"] not in old_by_id or c["id"] not in new_by_id:
            continue
        now = new_by_id[c["id"]]
        if fine_part(now) and fine_part(old_by_id[c["old_id"]]) and now["article"] not in dev_articles:
            version_pool.append(c["id"])
    version_pool.sort()

    pool = []
    for r in new:
        if fine_part(r) and r["article"] not in dev_articles and r["id"] not in version_pool:
            pool.append(r["id"])
    pool.sort()

    rng = random.Random(SEED)
    shuffled = version_pool[:]
    rng.shuffle(shuffled)
    version_pick = []
    per_article = {}
    for p in shuffled:
        article = p.split("(")[0]
        if per_article.get(article, 0) < 2:
            per_article[article] = per_article.get(article, 0) + 1
            version_pick.append(p)
        if len(version_pick) == 8:
            break

    used = set()
    for p in version_pick:
        used.add(p.split("(")[0])
    order = pool[:]
    rng.shuffle(order)
    picked = []
    for p in order:
        article = p.split("(")[0]
        if article in used:
            continue
        used.add(article)
        picked.append(p)
        if len(picked) == 24:
            break

    print(f"pool: {len(pool)} parts, {len(version_pool)} changed parts")
    print("ordinary pairs:", ", ".join(picked[:12]))
    print("exact_reference:", ", ".join(picked[12:18]))
    print("adversarial:", ", ".join(picked[18:24]))
    print("version:", ", ".join(version_pick))


if __name__ == "__main__":
    main()
