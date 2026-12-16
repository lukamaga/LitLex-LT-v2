import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from ltnum import ranges

SEED = 2027


def main():
    used = set()
    for split in ("dev", "test"):
        for line in (ROOT / "questions" / f"{split}.jsonl").read_text(encoding="utf-8").splitlines():
            for part in json.loads(line)["gold"]:
                used.add(part.split("(")[0])

    one_fine = []
    several_fines = []
    for line in (ROOT / "data" / "processed" / "ank_2026-11-01.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["repealed"] or row["article"] in used:
            continue
        if "užtraukia" not in row["text"] or "juridinių asmenų" in row["text"]:
            continue
        fines = set(ranges(row["text"]))
        if len(fines) == 1:
            one_fine.append(row["id"])
        if len(fines) > 1:
            several_fines.append(row["id"])

    rng = random.Random(SEED)
    rng.shuffle(one_fine)
    rng.shuffle(several_fines)

    picked_several = []
    for part in several_fines:
        article = part.split("(")[0]
        if article not in used and len(picked_several) < 8:
            used.add(article)
            picked_several.append(part)

    picked = []
    for part in one_fine:
        article = part.split("(")[0]
        if article not in used and len(picked) < 21:
            used.add(article)
            picked.append(part)

    print(f"one fine: {len(one_fine)} parts, several fines: {len(several_fines)} parts")
    print("pairs:", ", ".join(picked[:15]))
    print("exact_reference:", ", ".join(picked[15:]))
    print("several fines:", ", ".join(picked_several))


if __name__ == "__main__":
    main()
