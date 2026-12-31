import json
import re
import unicodedata
from functools import cache
from pathlib import Path


def clean(q):
    text = unicodedata.normalize("NFKC", q).casefold()
    text = re.sub("['‘’]", "", text)
    return " ".join(re.findall(r"[^\W_]+", text))


@cache
def entries():
    return json.loads(Path(__file__).with_name("faq.json").read_text(encoding="utf8"))


def questions(item):
    return [item["question"], *item.get("aliases", [])]


@cache
def _index():
    return {clean(q): item for item in entries() for q in questions(item)}


def match(q):
    return _index().get(clean(q))


_STOP_WORDS = set("a an and are can do does for how i in is it of on or the to what whats with you".split())


def related(text, limit=3):
    terms = set(clean(text).split()) - _STOP_WORDS
    ranked = []
    for item in entries():
        words = set(clean(" ".join(questions(item))).split())
        score = len(terms & words)
        if score:
            ranked.append((score, item["question"]))
    ranked.sort(key=lambda pair: pair[0], reverse=True)
    return [question for _, question in ranked[:limit]]
