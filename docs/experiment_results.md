# Chunking and embedding comparison

46 golden incidents, chunk size 400 characters.

| chunker | embedder | chunks | hit@1 | hit@3 | MRR |
|---|---|---|---|---|---|
| fixed | tfidf | 22 | 0.83 | 0.96 | 0.88 |
| fixed | tfidf-char | 22 | 0.85 | 0.98 | 0.91 |
| fixed | hash | 22 | 0.61 | 0.80 | 0.69 |
| recursive | tfidf | 28 | 0.83 | 0.93 | 0.88 |
| recursive | tfidf-char | 28 | 0.87 | 0.96 | 0.91 |
| recursive | hash | 28 | 0.46 | 0.80 | 0.61 |
| semantic | tfidf | 169 | 0.65 | 0.96 | 0.80 |
| semantic | tfidf-char | 169 | 0.74 | 0.96 | 0.84 |
| semantic | hash | 169 | 0.37 | 0.80 | 0.55 |
