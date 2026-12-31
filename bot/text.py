"""Only collapse whitespace here. FAQ matching handles punctuation separately."""


def tidy(s):
    return " ".join(s.split())


def too_short(s):
    return len(s) < 4
