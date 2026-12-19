import math
import re
import zlib
from collections import Counter

import numpy as np


def word_terms(text):
    """Lowercase words plus pairs of neighbouring words."""
    words = re.findall(r"\b\w\w+\b", text.lower())
    return words + [a + " " + b for a, b in zip(words, words[1:])]


def char_terms(text, sizes=(3, 4, 5)):
    """Character n-grams taken inside each word, padded with spaces."""
    terms = []
    for word in text.lower().split():
        padded = f" {word} "
        for n in sizes:
            terms += [padded[i:i + n] for i in range(len(padded) - n + 1)]
    return terms


def normalize(matrix):
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1
    return matrix / norms


class TfidfEmbedder:
    def __init__(self, analyzer="word"):
        self.terms = word_terms if analyzer == "word" else char_terms
        self.vocab = {}
        self.idf = None

    def fit(self, texts):
        doc_freq = Counter()
        for text in texts:
            doc_freq.update(set(self.terms(text)))
        self.vocab = {term: i for i, term in enumerate(sorted(doc_freq))}
        n = len(texts)
        self.idf = np.array([math.log((1 + n) / (1 + doc_freq[t])) + 1 for t in self.vocab])

    def embed(self, texts):
        matrix = np.zeros((len(texts), len(self.vocab)))
        for row, text in enumerate(texts):
            for term, count in Counter(self.terms(text)).items():
                col = self.vocab.get(term)
                if col is not None:
                    matrix[row, col] = (1 + math.log(count)) * self.idf[col]
        return normalize(matrix)


class HashEmbedder:
    """No fitting needed: every term is hashed into one of 512 buckets."""

    def __init__(self, size=512):
        self.size = size

    def fit(self, texts):
        pass

    def embed(self, texts):
        matrix = np.zeros((len(texts), self.size))
        for row, text in enumerate(texts):
            for term in word_terms(text):
                matrix[row, zlib.crc32(term.encode()) % self.size] += 1
        return normalize(matrix)


class MiniLMEmbedder:
    """Needs `pip install sentence-transformers` and an internet connection for the first download."""

    def __init__(self):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer("all-MiniLM-L6-v2")

    def fit(self, texts):
        pass

    def embed(self, texts):
        return np.array(self.model.encode(texts, normalize_embeddings=True))


def get_embedder(name):
    if name == "tfidf":
        return TfidfEmbedder("word")
    if name == "tfidf-char":
        return TfidfEmbedder("char")
    if name == "hash":
        return HashEmbedder()
    if name == "minilm":
        return MiniLMEmbedder()
    raise ValueError(f"unknown embedder: {name}")


def available_embedders():
    names = ["tfidf", "tfidf-char", "hash"]
    try:
        import sentence_transformers  # noqa: F401
        names.append("minilm")
    except ImportError:
        pass
    return names
