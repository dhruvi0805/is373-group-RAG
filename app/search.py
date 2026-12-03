"""Search over approved entries (#8): keyword baseline vs. vector.

Both run on every query so the page can show the two rankings side by side,
which is the comparison in the evaluation set (E1, E2, E5).

Vectors come from all-MiniLM-L6-v2 (Chroma's default ONNX model, runs on the
server, no API call). ``SEARCH_EMBEDDER=hash`` swaps in a word-hashing embedder
for tests; it only matches shared words and says nothing about real quality.
"""

import hashlib
import os
import re

NO_MATCH = "No matching entry in the course reference"
TOP = 3  # the plan's pass rule: the expected entry is in the top three
VECTOR_FLOOR = 0.30  # below this cosine score a result is treated as no match (see #8)
MAX_QUERY = 200

STOP = {
    "a",
    "an",
    "and",
    "the",
    "to",
    "of",
    "in",
    "on",
    "for",
    "is",
    "it",
    "my",
    "i",
    "do",
    "how",
    "what",
    "with",
    "does",
    "have",
    "you",
    "your",
    "can",
}


def words(text):
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def entry_text(entry):
    return " ".join(
        part
        for part in (entry["title"], entry["what"], entry["why"], entry["related"])
        if part
    )


def keyword_search(entries, query):
    """Rank by how many query words appear in the entry; title matches count double."""
    wanted = set(words(query))
    scored = []
    for entry in entries:
        title, body = set(words(entry["title"])), set(words(entry_text(entry)))
        score = 2 * len(wanted & title) + len(wanted & body)
        if score:
            scored.append((score, entry))
    scored.sort(key=lambda pair: -pair[0])
    return [entry for _, entry in scored[:TOP]]


class HashEmbedder:
    dimensions = 256

    def __call__(self, texts):
        vectors = []
        for text in texts:
            vector = [0.0] * self.dimensions
            for word in words(text):
                slot = int(hashlib.md5(word.encode()).hexdigest(), 16) % self.dimensions
                vector[slot] += 1.0
            norm = sum(v * v for v in vector) ** 0.5 or 1.0
            vectors.append([v / norm for v in vector])
        return vectors


def default_embedder():
    if os.environ.get("SEARCH_EMBEDDER") == "hash":
        return HashEmbedder()
    from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

    return DefaultEmbeddingFunction()


def meaning_text(entry):
    """What vector search compares against.

    A command's literal text (quotes, flags, issue numbers) pulled a real
    paraphrase below the floor: "How do I save my changes with a message?"
    scored 0.30 against the full git commit entry and 0.51 without the command
    text (checked Dec 3). So commands are matched on what they do; terms keep
    their name, which carries the meaning.
    """
    if entry["kind"] == "command":
        parts = (entry["what"], entry["why"])
    else:
        parts = (entry["title"], entry["what"], entry["related"])
    return " ".join(part for part in parts if part)


class VectorIndex:
    """Embeds each approved entry once and caches it by its text."""

    def __init__(self, embedder):
        self.embed = embedder
        self.cache = {}

    def vector(self, text):
        if text not in self.cache:
            self.cache[text] = [float(v) for v in self.embed([text])[0]]
        return self.cache[text]

    def search(self, entries, query):
        if not words(query):
            return []
        q = self.vector(query)
        scored = []
        for entry in entries:
            v = self.vector(meaning_text(entry))
            score = sum(a * b for a, b in zip(q, v))
            if score >= VECTOR_FLOOR:
                scored.append((score, entry))
        scored.sort(key=lambda pair: -pair[0])
        return [entry for _, entry in scored[:TOP]]
