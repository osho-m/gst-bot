import datetime
import re
from decimal import Decimal, ROUND_HALF_UP


def r2(x):
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def money(x):
    return f"{x:.2f}"


def calc_round_off(amount):
    return amount.quantize(Decimal(1), rounding=ROUND_HALF_UP) - amount


def parse_date(s):
    if not isinstance(s, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", s):
        return None
    try:
        return datetime.date.fromisoformat(s)
    except ValueError:
        return None


def to_num(value):
    if type(value) is int:
        return Decimal(value)
    if isinstance(value, str) and re.fullmatch(r"[+-]?(?:[0-9]+(?:[.][0-9]*)?|[.][0-9]+)", value.strip()):
        return Decimal(value.strip())
    raise ValueError("expected an integer or decimal string")
