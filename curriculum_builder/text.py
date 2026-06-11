from __future__ import annotations

import re
from collections import Counter

STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "build",
    "by",
    "for",
    "from",
    "how",
    "in",
    "into",
    "is",
    "it",
    "learn",
    "of",
    "on",
    "or",
    "small",
    "that",
    "the",
    "this",
    "to",
    "tutorial",
    "understand",
    "using",
    "with",
    "you",
    "your",
}


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.casefold()).strip()


def tokens(text: str) -> list[str]:
    return [
        token
        for token in re.findall(r"[a-zA-Z][a-zA-Z0-9+#.-]{1,}", normalize(text))
        if token not in STOPWORDS
    ]


def important_terms(text: str, limit: int = 12) -> list[str]:
    counts = Counter(tokens(text))
    return [term for term, _ in counts.most_common(limit)]


def phrase_present(text: str, phrase: str) -> bool:
    return normalize(phrase) in normalize(text)


def overlap_score(needles: list[str], haystack: str) -> tuple[float, list[str]]:
    if not needles:
        return 0.0, []
    haystack_norm = normalize(haystack)
    matched: list[str] = []
    for needle in needles:
        if phrase_present(haystack_norm, needle):
            matched.append(needle)
            continue
        needle_terms = tokens(needle)
        if needle_terms and all(term in haystack_norm for term in needle_terms):
            matched.append(needle)
    return len(matched) / max(len(needles), 1), matched


def jaccard(left: list[str], right: list[str]) -> float:
    left_set = set(tokens(" ".join(left)))
    right_set = set(tokens(" ".join(right)))
    if not left_set or not right_set:
        return 0.0
    return len(left_set & right_set) / len(left_set | right_set)


def sentence_fragment(text: str, terms: list[str], max_chars: int = 180) -> str:
    if not text:
        return ""
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    for term in terms:
        for sentence in sentences:
            if phrase_present(sentence, term):
                return sentence[:max_chars].strip()
    return sentences[0][:max_chars].strip()
