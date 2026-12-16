import json
import re
from functools import lru_cache

import pytest

from parse_ank import OUT_DIR
from retrieve import CANDIDATES, VERSIONS, Retriever, load_units, references, resolve, split_long, version_for


@lru_cache(maxsize=None)
def bm25_only():
    return Retriever("2026-11-01", dense=False)


@pytest.mark.parametrize("query, tags", [
    ("ANK 488 str. 1 d.", ["art_488", "part_488_1"]),
    ("ANK 488 str 1 d", ["art_488", "part_488_1"]),
    ("Ką numato ANK 416 straipsnio 6 dalis?", ["art_416", "part_416_6"]),
    ("ANK 416 straipsnis, 6 dalis", ["art_416", "part_416_6"]),
    ("ANK 342¹ str. 2 d.", ["art_342_1", "part_342_1_2"]),
    ("342-1 str. 2 d.", ["art_342_1", "part_342_1_2"]),
    ("3421 straipsnio 2 dalis", ["art_342_1", "part_342_1_2"]),
    ("ANK 416", ["art_416"]),
    ("Kuo skiriasi 415 ir 416 straipsniai?", ["art_415", "art_416"]),
    ("ANK 95 str. 1 d. ir 5 d.", ["art_95", "part_95_1", "part_95_5"]),
    ("ANK 95 straipsnio 1 ir 5 dalyse", ["art_95", "part_95_1", "part_95_5"]),
    ("ANK 95 str. 1, 3 ir 5 d.", ["art_95", "part_95_1", "part_95_3", "part_95_5"]),
    ("5651 ir 4191 straipsniuose", ["art_565_1", "art_419_1"]),
])
def test_citation_tags(query, tags):
    tokens = bm25_only().query_tokens(query)
    assert tokens[:len(tags)] == tags


def test_stop_words_and_stemming():
    tokens = bm25_only().query_tokens("Kokia bauda už triukšmą naktį?")
    assert tokens == ["baud", "triukšm", "nakt"]


def test_resolve():
    known = {"565-1", "565", "342-1"}
    assert resolve("5651", known) == "565-1"
    assert resolve("565", known) == "565"
    assert resolve("342-1", known) == "342-1"


def test_split_long_keeps_all_text():
    pieces = {}
    for u in load_units("2026-11-01"):
        if u["id"] not in pieces:
            pieces[u["id"]] = []
        pieces[u["id"]].append(u["text"])

    path = OUT_DIR / "ank_2026-11-01.jsonl"
    original = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        original[r["id"]] = r["text"]

    split = [i for i, p in pieces.items() if len(p) > 1]
    assert split
    for i in split:
        joined = re.sub(r"\s+", " ", " ".join(pieces[i]))
        expected = re.sub(r"\s+", " ", original[i])
        assert joined == expected
    assert split_long("trumpas tekstas") == ["trumpas tekstas"]


def test_bm25_ranks_parts_once_and_only_real_matches():
    r = bm25_only()
    ranking = r.bm25("Kokia bauda už šiukšlinimą?")
    ids = [part for part, _ in ranking]
    assert len(ids) == len(set(ids))
    assert ids[0] == "373(1)"
    assert r.bm25("asdfgh qwerty") == []


def test_exact_citation_is_first_in_bm25():
    r = bm25_only()
    first = r.search("ANK 5 str. 2 d.", "bm25", 1)[0]
    assert first["id"] == "5(2)"
    first = r.search("ANK 2 str. 5 d.", "bm25", 1)[0]
    assert first["id"] == "2(5)"
    first = r.search("ANK 565¹ str.", "bm25", 1)[0]
    assert first["article"] == "565-1"


def test_references():
    known = {"95", "488", "565-1"}
    found, rest = references("ANK 95 str. 1 d. ir 5 d. bei ANK 488", known)
    assert found == [("95", "1"), ("95", "5"), ("488", None)]


def test_version_for():
    assert VERSIONS == ["2026-01-12", "2026-11-01"]
    assert version_for("Kokia bauda grėsė 2026 m. sausio 12 d.?") == "2026-01-12"
    assert version_for("Kokia bauda buvo 2026-03-01?") == "2026-01-12"
    assert version_for("Kokia bauda dabar?") == "2026-11-01"
    assert version_for("Kokia bauda 2026 m. lapkričio 5 d.?") == "2026-11-01"


def test_hybrid_ties_go_to_the_dense_ranking():
    r = Retriever("2026-11-01", dense=False)

    def fake_bm25(query, n=CANDIDATES):
        return [("416(6)", (0, 9.0)), ("416(1)", (1, 8.0))]

    def fake_dense(query, n=CANDIDATES):
        return [("600(4)", (2, 0.9)), ("416(1)", (1, 0.8))]

    r.bm25 = fake_bm25
    r.dense = fake_dense
    ranking = r.hybrid("x")
    ids = [p for p, _ in ranking]
    assert ids == ["416(1)", "600(4)", "416(6)"]


@pytest.mark.parametrize("text, expected", [
    ("Pagal ANK 99 str. 1 d. 2026 m. sausio 12 d. bauda", [("99", "1")]),
    ("ANK 416 straipsnio 6 dalies 1 punktas", [("416", "6")]),
    ("Pagal ANK 2026 m. sausio 12 d. redakciją, ANK 99 str. 1 d.", [("99", "1")]),
    ("o Darbo kodekso 139 straipsnis nustato", []),
    ("Pagal BK 178 straipsnį tai nusikaltimas, o pagal ANK 108 str.", [("108", None)]),
    ("Vaiko teisių apsaugos pagrindų įstatymo 30 straipsnio 5 dalyje", []),
    ("Administracinių nusižengimų kodekso 488 straipsnio 1 dalis", [("488", "1")]),
])
def test_references_skip_years_and_other_acts(text, expected):
    known = {"99", "416", "108", "488", "139", "178", "30", "1", "2026"}
    found, rest = references(text, known)
    assert found == expected


def test_dates_in_order_and_forms():
    assert version_for("Kokia bauda grėsė 2026 m. sausio 12 d., jei byla nagrinėjama 2026-11-15?") == "2026-01-12"
    assert version_for("Kokia bauda grėsė už nelegalų darbą 2026 metų kovo 1 dieną?") == "2026-01-12"
    assert version_for("Kokia bauda buvo 2026 m. kovo mėnesį?") == "2026-01-12"
    assert version_for("Kokia bauda buvo 2026.03.01?") == "2026-01-12"
