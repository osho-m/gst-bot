"""Keep the input types for validation and sum the amounts printed on each line."""
import datetime
from decimal import Decimal, localcontext

from bot.gstin import validate_gstin
from bot.states import STATES
from bot.utils import calc_round_off, money, parse_date, r2, to_num

COMMON_RATES = {0, Decimal("0.25"), 3, 5, 18}
NEW_RATES_FROM = datetime.date(2025, 9, 22)
COMPONENTS = ("cgst", "sgst", "utgst", "igst")


def _line(row, index, rates, errors):
    prefix = f"lines[{index}]"
    if not isinstance(row, dict):
        errors.append(f"{prefix} must be an object")
        return None
    fields = {}
    for key in ("quantity", "unit_price", "rate", "discount"):
        try:
            fields[key] = to_num(row.get(key, 0 if key == "discount" else None))
        except ValueError:
            errors.append(f"{prefix}.{key} must be an integer or decimal string")
    if len(fields) != 4:
        return None

    qty, price = fields["quantity"], fields["unit_price"]
    rate, discount = fields["rate"], fields["discount"]
    if qty <= 0:
        errors.append(f"{prefix}.quantity must be positive")
    if price < 0:
        errors.append(f"{prefix}.unit_price must not be negative")
    gross = qty * price
    if discount < 0 or discount > gross:
        errors.append(f"{prefix}.discount must be between 0 and quantity x unit_price")
    if rate not in rates:
        errors.append(f"{prefix}.rate is not allowed on this invoice date")
    taxable = r2(gross - discount)
    return row.get("description", ""), rate, taxable or Decimal(0)


def calculate(data):
    if not isinstance(data, dict):
        return None, ["body must be a JSON object"]
    errors = []
    supplier = data.get("supplier_gstin")
    buyer = data.get("buyer_gstin")
    if isinstance(supplier, str):
        supplier = supplier.strip()
    if isinstance(buyer, str):
        buyer = buyer.strip()
    pos = data.get("place_of_supply")
    sez = data.get("sez", False)
    if not validate_gstin(supplier):
        errors.append("supplier_gstin is not a valid GSTIN")
    if "buyer_gstin" in data and not validate_gstin(buyer):
        errors.append("buyer_gstin is not a valid GSTIN")
    if "place_of_supply" in data and (not isinstance(pos, str) or pos not in STATES):
        errors.append("place_of_supply is not a valid state code")
    if not isinstance(sez, bool):
        errors.append("sez must be a boolean")
    date = parse_date(data.get("invoice_date"))
    if date is None:
        errors.append("invoice_date must be YYYY-MM-DD")
    rates = COMMON_RATES | ({40} if date and date >= NEW_RATES_FROM else {12, 28})
    rows = data.get("lines")
    if not isinstance(rows, list) or not rows:
        return None, errors + ["lines must contain at least one line"]

    # Allow extra digits for multiplication and for carries when adding lines.
    with localcontext() as ctx:
        width = max((len(str(v)) for row in rows if isinstance(row, dict)
                     for k, v in row.items() if k in ("quantity", "unit_price", "discount")
                     and type(v) in (int, str)), default=0)
        ctx.prec = max(ctx.prec, 3 * width + len(str(len(rows))) + 8)
        lines = [_line(row, i, rates, errors) for i, row in enumerate(rows)]
        if errors:
            return None, errors
        destination = pos or (buyer or supplier)[:2]
        return _invoice(lines, supplier[:2], destination, sez), []


def _invoice(lines, origin, destination, sez):
    inter = sez or origin != destination
    local_tax = "utgst" if STATES[destination][1] else "sgst"
    totals = dict.fromkeys(("taxable_value", *COMPONENTS), Decimal(0))
    output = []
    for description, rate, taxable in lines:
        amounts = dict.fromkeys(COMPONENTS, Decimal(0))
        amounts["taxable_value"] = taxable
        if inter:
            amounts["igst"] = r2(taxable * rate / 100)
        else:
            amounts["cgst"] = amounts[local_tax] = r2(taxable * rate / 200)
        for key, amount in amounts.items():
            totals[key] += amount
        output.append({
            "description": description,
            "rate": format(rate.normalize(), "f") if rate else "0",
            **{key: money(value) for key, value in amounts.items()},
        })

    totals["tax"] = sum(totals[k] for k in COMPONENTS)
    totals["invoice_value"] = totals["taxable_value"] + totals["tax"]
    totals["round_off"] = calc_round_off(totals["invoice_value"])
    totals["grand_total"] = totals["invoice_value"] + totals["round_off"]
    return {
        "supply_type": "inter_state" if inter else "intra_state",
        "supplier_state": origin,
        "place_of_supply": destination,
        "lines": output,
        "totals": {key: money(value) for key, value in totals.items()},
    }
