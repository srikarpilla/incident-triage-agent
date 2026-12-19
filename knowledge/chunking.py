import re

from knowledge.embedders import TfidfEmbedder


def fixed_chunks(text, size=400, overlap=50):
    chunks = []
    start = 0
    while start < len(text):
        piece = text[start:start + size].strip()
        if piece:
            chunks.append(piece)
        start += size - overlap
    return chunks


SEPARATORS = ["\n## ", "\n\n", "\n", ". "]


def recursive_chunks(text, size=400, separators=SEPARATORS):
    """Split on headings first, then paragraphs, lines and sentences. Small pieces get merged back."""
    if len(text) <= size:
        return [text.strip()] if text.strip() else []
    if not separators:
        return fixed_chunks(text, size, 0)

    sep, rest = separators[0], separators[1:]
    chunks = []
    current = ""
    for part in text.split(sep):
        joined = part if not current else current + sep + part
        if len(joined) <= size:
            current = joined
            continue
        if current:
            chunks.append(current)
        if len(part) > size:
            chunks.extend(recursive_chunks(part, size, rest))
            current = ""
        else:
            current = part
    if current:
        chunks.append(current)
    return [c.strip() for c in chunks if c.strip()]


def semantic_chunks(text, size=500, threshold=0.1):
    """Start a new chunk when the next sentence is not similar to the previous one."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]
    if len(sentences) < 2:
        return sentences
    embedder = TfidfEmbedder("word")
    embedder.fit(sentences)
    vectors = embedder.embed(sentences)
    chunks = []
    current = sentences[0]
    for i in range(1, len(sentences)):
        similarity = float(vectors[i - 1] @ vectors[i])
        if similarity < threshold or len(current) + len(sentences[i]) > size:
            chunks.append(current)
            current = sentences[i]
        else:
            current += " " + sentences[i]
    chunks.append(current)
    return chunks


CHUNKERS = {
    "fixed": fixed_chunks,
    "recursive": recursive_chunks,
    "semantic": semantic_chunks,
}
