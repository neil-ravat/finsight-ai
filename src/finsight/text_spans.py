"""Conservative sentence spans, retaining original character offsets without an NLP dependency."""

import re


def sentence_spans(text: str) -> list[tuple[int, int]]:
    spans = []
    start = 0
    for match in re.finditer(r"""[.!?]["”']?(?=\s|$)""", text):
        token = text[: match.start() + 1].rsplit(None, 1)[-1]
        if re.fullmatch(r"(?:[A-Za-z]\.){2,}", token) or token.lower() in {
            "inc.",
            "corp.",
            "co.",
            "mr.",
            "mrs.",
            "ms.",
            "dr.",
            "e.g.",
            "i.e.",
        }:
            continue
        while start < match.end() and text[start].isspace():
            start += 1
        spans.append((start, match.end()))
        start = match.end()
    while start < len(text) and text[start].isspace():
        start += 1
    if start < len(text.rstrip()):
        spans.append((start, len(text.rstrip())))
    return spans


def is_complete(text: str) -> bool:
    return bool(re.search(r"""[.!?]["”']?$""", text))
