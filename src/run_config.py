import argparse
import datetime as dt
import inspect
import json
import platform
import subprocess

import requests

from answer import LLM_MODEL, MIN_QUOTE, NUM_CTX, NUM_PREDICT, SEED, SYSTEM, TEMPERATURE, THINK, Answerer, verify
from evaluate import DEPTH, K, QUESTIONS, RESULTS, ROOT, digest_of, frozen_digest, sha256
from reference import BASE_MODEL, CLOSED, MAX_NEW_TOKENS, V1_MODEL
from retrieve import BM25, CANDIDATES, DEFAULT_VERSION, EMBED_MODEL, MAX_CHARS, OLLAMA, PROCESSED, RRF_K, VERSIONS

MODELS = (LLM_MODEL, EMBED_MODEL, BASE_MODEL, V1_MODEL)


def default(function, name):
    return inspect.signature(function).parameters[name].default


def check_names():
    names = []
    for name in verify({}, [], set()):
        if name != "verified":
            names.append(name)
    return names


def settings():
    return {
        "llm_model": LLM_MODEL,
        "embed_model": EMBED_MODEL,
        "top_k": K,
        "retrieval_depth": DEPTH,
        "num_ctx": NUM_CTX,
        "num_predict": NUM_PREDICT,
        "seed": SEED,
        "temperature": TEMPERATURE,
        "thinking": THINK,
        "strict": default(Answerer, "strict"),
        "checks": check_names(),
        "min_quote_letters": MIN_QUOTE,
        "rrf_k": RRF_K,
        "candidates": CANDIDATES,
        "max_chars": MAX_CHARS,
        "bm25_k1": default(BM25, "k1"),
        "bm25_b": default(BM25, "b"),
        "versions": VERSIONS,
        "default_version": DEFAULT_VERSION,
        "prompt_sha256": sha256(SYSTEM),
        "closed_book_prompt_sha256": sha256(CLOSED),
        "reference_max_new_tokens": MAX_NEW_TOKENS,
    }


def pinned(text):
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if "==" in line and not line.startswith("#"):
            lines.append(line)
    return lines


def changed_files(status):
    lines = []
    for line in status.splitlines():
        if line.strip():
            lines.append(line.rstrip())
    return lines


def model_digests(tags):
    digests = {}
    for wanted in MODELS:
        for m in tags:
            if m["name"] == wanted or m["name"] == f"{wanted}:latest":
                digests[wanted] = m["digest"]
    return digests


def git(*args):
    try:
        done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    except OSError:
        return None
    if done.returncode != 0:
        return None
    return done.stdout


def git_state():
    commit = git("rev-parse", "HEAD")
    if commit is not None:
        commit = commit.strip()
    status = git("--no-optional-locks", "status", "--porcelain")
    if status is None:
        return commit, None
    return commit, changed_files(status)


def sysctl(name):
    try:
        done = subprocess.run(["sysctl", "-n", name], capture_output=True, text=True)
    except OSError:
        return None
    if done.returncode != 0:
        return None
    return done.stdout.strip()


def hardware():
    cpu = sysctl("machdep.cpu.brand_string")
    if not cpu:
        cpu = platform.processor()
    memory = sysctl("hw.memsize")
    if memory:
        memory = f"{int(memory) // 2 ** 30} GB"
    return {"machine": platform.machine(), "cpu": cpu, "memory": memory, "os": platform.platform()}


def code_digests():
    paths = sorted((ROOT / "src").glob("*.py"))
    paths.append(ROOT / "questions" / "draw.py")
    digests = {}
    for path in paths:
        digests[str(path.relative_to(ROOT))] = digest_of(path)
    return digests


def ollama():
    try:
        version = requests.get(f"{OLLAMA}/api/version", timeout=10)
        version.raise_for_status()
        tags = requests.get(f"{OLLAMA}/api/tags", timeout=10)
        tags.raise_for_status()
    except requests.RequestException:
        return None, None
    return version.json().get("version"), model_digests(tags.json()["models"])


def config(split):
    commit, changes = git_state()
    if changes is None:
        dirty = None
    else:
        dirty = bool(changes)

    frozen = None
    matches = None
    if split != "dev":
        frozen = frozen_digest(split)
        if frozen is not None:
            matches = frozen == digest_of(QUESTIONS / f"{split}.jsonl")

    ollama_version, models = ollama()

    chunks = {}
    for path in sorted(PROCESSED.glob("ank_*.jsonl")):
        chunks[path.name] = digest_of(path)

    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    return {
        "split": split,
        "date": dt.datetime.now().isoformat(timespec="seconds"),
        "git_commit": commit,
        "git_dirty": dirty,
        "git_changes": changes,
        "code_sha256": code_digests(),
        "questions_sha256": digest_of(QUESTIONS / f"{split}.jsonl"),
        "test_sha256_frozen": frozen,
        "test_sha256_matches": matches,
        "ollama_version": ollama_version,
        "model_digests": models,
        "hardware": hardware(),
        "python": platform.python_version(),
        "requirements": pinned(requirements),
        "chunks_sha256": chunks,
        "settings": settings(),
    }


def save(split):
    record = config(split)
    RESULTS.mkdir(parents=True, exist_ok=True)
    path = RESULTS / f"run_config_{split}.json"
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"git commit: {record['git_commit']}, uncommitted changes: {record['git_dirty']}")
    if split != "dev":
        if record["test_sha256_frozen"] is None:
            print(f"warning: questions/{split}.sha256 does not exist; the test set is not frozen")
        elif not record["test_sha256_matches"]:
            print(f"warning: questions/{split}.jsonl does not match questions/{split}.sha256")
        else:
            print(f"test set frozen and unchanged, sha256 {record['test_sha256_frozen']}")
    if record["ollama_version"] is None:
        print(f"Ollama is not reachable at {OLLAMA}; the Ollama version and the model digests are null")
    else:
        print(f"Ollama {record['ollama_version']}, models: {', '.join(record['model_digests'])}")
    print(f"saved results/{path.name}")
    return record


def main():
    parser = argparse.ArgumentParser(description="Record the commit, test set digest, models and settings of a run")
    parser.add_argument("--split", default="dev", choices=["dev", "test", "test2"])
    args = parser.parse_args()
    save(args.split)


if __name__ == "__main__":
    main()
