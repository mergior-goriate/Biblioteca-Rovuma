"""Local extractive retrieval. No network, persistent embeddings or query cache."""
from collections import Counter
from itertools import chain
import re
import unicodedata

import numpy as np

STOP = set("""que com uma sao por aos para pelo pela das dos seus sua suas seu como mais este esta
esse essa entre tem quando sobre qual quais onde porque explicar explique significa defina
definicao conceito documento texto segundo existe fale indique pode ser foi nao nas nos
tambem isto isso mas cada muito forma apenas pelo meu minha favor gostaria saber fala diz descreva""".split())
GROUPS = ["ensino educacao aprendizagem", "pesquisa investigacao estudo", "ambiente ambiental ecologia",
          "docente professor", "aluno estudante discente", "doenca enfermidade patologia",
          "agua hidrico hidrica", "livro obra", "planta vegetal", "celula celular"]
ALIASES = {w: group.split()[0] for group in GROUPS for w in group.split()}


def words(value):
    for raw in re.findall(r"[^\W\d_]{3,}", value.lower()):
        key = unicodedata.normalize("NFD", raw).encode("ascii", "ignore").decode()
        if key and key not in STOP:
            root = key[:-1] if len(key) > 4 and key.endswith("s") else key
            yield ALIASES.get(root, root), raw


def excerpts(text):
    for n, page in enumerate(text.split("\f"), 1):
        for sentence in re.split(r"(?<=[.!?])\s+|\n\s*\n", page):
            sentence = " ".join(sentence.split())
            while sentence:
                end = len(sentence) if len(sentence) <= 450 else sentence.rfind(" ", 1, 451)
                if end < 1:
                    end = 450
                yield n if "\f" in text else None, sentence[:end]
                sentence = sentence[end:].strip()


def rank(rows, query):
    """Cosine TF-IDF blended with latent semantic analysis of the passage matrix."""
    vocab = {k: i for i, k in enumerate(Counter(chain.from_iterable(rows)).most_common(1800))}
    matrix = np.zeros((len(rows), len(vocab)))
    for i, row in enumerate(rows):
        for term, count in row.items():
            if term in vocab:
                matrix[i, vocab[term]] = 1 + np.log(count)
    idf = 1 + np.log((1 + len(rows)) / (1 + (matrix > 0).sum(axis=0)))
    matrix *= idf
    matrix /= np.maximum(1, np.linalg.norm(matrix, axis=1, keepdims=True))
    vector = np.array([float(k in query) for k in vocab]) * idf if query else matrix.mean(axis=0)
    direct = matrix @ vector
    values, axes = np.linalg.eigh(matrix @ matrix.T)
    latent = axes[:, -min(12, max(1, len(rows)//2)):]
    return direct * .7 + .3 * latent @ (latent.T @ direct)


def analyse(docs, mode, question):
    terms = dict(words(question))
    rows = []
    for doc in docs:
        candidates = []
        for pos, (page, sentence) in enumerate(excerpts(doc.pop("text"))):
            tokens = list(words(sentence))
            counts = Counter(k for k, raw in tokens)
            overlap = terms.keys() & counts.keys()
            if not counts or (terms and not overlap and mode != "search"):
                continue
            if mode in ("ask", "explain") and len(overlap) < len(terms):
                continue
            candidates.append((len(overlap), pos, page, sentence, counts, tokens))
        candidates.sort(key=lambda row: -row[0])
        rows.extend((doc, *row) for row in candidates[:160 // len(docs)])
    if not rows or (not terms and mode not in ("summary", "compare", "concepts", "keywords")):
        return [], ""
    if terms and not any(row[1] for row in rows):
        return [], ""
    scores = rank([r[5] for r in rows], terms)
    if mode == "explain":
        for i, row in enumerate(rows):
            if re.search(r"\b(é|são|consiste|designa|significa|define-se|refere-se)\b", row[4], re.I):
                scores[i] += 2
    cards = {}
    for i in np.argsort(-scores):
        doc, hits, pos, page, sentence, counts, tokens = rows[i]
        if not hits and terms and scores[i] < .08:
            continue
        if doc["key"] not in cards and len(cards) >= 5:
            continue
        card = cards.setdefault(doc["key"], dict(doc, quotes=[], labels=Counter(), pairs=Counter()))
        quotes = card["quotes"]
        if len(quotes) >= (3 if mode in ("summary", "concepts", "keywords") else 2):
            continue
        quotes.append((pos+1, page, sentence))
        card["labels"].update(raw for k, raw in tokens if raw not in {"biblioteca", "rovuma", "demonstração"})
        card["pairs"].update(s for s in re.findall(r"[^\W\d_]{3,}\s+[^\W\d_]{3,}", sentence.lower())
                             if len(list(words(s))) == 2)
    results = list(cards.values())
    for card in results:
        card["quotes"].sort()
        labels = card.pop("labels")
        pairs = card.pop("pairs")
        card["keywords"] = list(dict(labels.most_common(7)))
        card["concepts"] = list(dict(pairs.most_common(4)))
    note = ""
    if mode == "compare":
        if len(results) != 2:
            return [], ""
        a, b = [set(r["keywords"]) for r in results]
        note = "Termos comuns nos excertos · " + (", ".join(sorted(a & b)) or "nenhum")
        for card, diff in zip(results, (a-b, b-a)):
            card["distinct"] = ", ".join(sorted(diff))
    if mode == "strategy":
        extra = [w for w in results[0]["keywords"] if w not in terms.values()]
        note = " AND ".join(terms.values())
        if extra:
            note += " AND (" + " OR ".join(extra[:3]) + ")"
    return results, note
