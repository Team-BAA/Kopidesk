"""Recognize comparable quantities and calendar expressions in cited desk text."""

import re
import unicodedata
from collections.abc import Iterator
from fractions import Fraction


def aliases(groups: dict) -> dict:
    return {alias: key for key, names in groups.items() for alias in names.split("|")}


def choices(names) -> str:
    return "(?:" + "|".join(map(re.escape, sorted(names, key=len, reverse=True))) + ")"


MONTHS = aliases(dict(enumerate((
    "january|januari|jan", "february|februari|feb", "march|mac|mar", "april|apr",
    "may|mei", "june|jun", "july|julai|jul", "august|ogos|aug", "september|sep|sept",
    "october|oktober|oct|okt", "november|nov", "december|disember|dec|dis",
), 1)))
MONTH = choices(MONTHS) + r"\.?(?![a-z])"
WEEKDAYS = aliases(dict(enumerate((
    "monday|isnin|星期1|周1", "tuesday|selasa|星期2|周2", "wednesday|rabu|星期3|周3",
    "thursday|khamis|星期4|周4", "friday|jumaat|星期5|周5", "saturday|sabtu|星期6|周6",
    "sunday|ahad|星期日|星期天|周日",
), 1)))
YEAR = r"[0-9]{4}(?![0-9])"
DAY = r"(?:0?[1-9]|[12][0-9]|3[01])(?![0-9])"
MONTH_NUM = r"(?:0?[1-9]|1[0-2])(?![0-9])"
DAY_SUFFIX = r"(?:st|nd|rd|th)?"

# Each alternative consumes the whole date before the quantity scanner sees any
# of its digits. A year or day elsewhere cannot complete a mismatching date.
DATES = {
    "iso": rf"(?P<y>{YEAR})-(?P<m>{MONTH_NUM})-(?P<d>{DAY})",
    "chinese": rf"(?:(?P<y>{YEAR})年)?(?P<m>{MONTH_NUM})月(?:(?P<d>{DAY})[日号號])?",
    "day_first": rf"(?P<d>{DAY}){DAY_SUFFIX}\s+(?P<m>{MONTH})(?:,?\s+(?P<y>{YEAR}))?",
    "month_first": rf"(?P<m>{MONTH})\s+(?P<d>{DAY}){DAY_SUFFIX}(?:,?\s+(?P<y>{YEAR}))?",
    "month_year": rf"(?P<m>{MONTH})\s+(?P<y>{YEAR})",
    # Bare "may" is often a verb. Require calendar context or capitalization.
    "month": rf"(?P<m>(?:(?!may\b){MONTH}|(?-i:May)\b|(?<=in )may\b|(?<=by )may\b))",
    "weekday": choices(WEEKDAYS) + r"(?![a-z0-9])",
    "quarter": rf"(?:q\s*(?P<q>[1-4])|(?P<ord>first|second|third|fourth)\s+quarter)"
               rf"(?:\s*(?:of\s+)?(?P<y>{YEAR}))?",
    "zh_quarter": rf"(?:(?P<y>{YEAR})年)?第?(?P<q>[1-4])季度",
    "half": rf"(?:(?P<h>[12])h|h(?P<h_after>[12])|(?P<ord>first|second)\s+half"
            rf"|separuh\s+(?P<ms>pertama|kedua))(?:\s*(?:of\s+)?(?P<y>{YEAR}))?",
    "zh_year": rf"(?P<y>{YEAR})年",
    # Keep locale-ambiguous numeric dates intact.
    "slash": r"[0-9]{1,4}/[0-9]{1,2}/[0-9]{2,4}",
}
ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "pertama": 1, "kedua": 2}

SCALES = aliases({
    100: "hundred|ratus|百", 1000: "thousand|ribu|千", 10_000: "万|萬",
    10**6: "million|mil|juta", 10**8: "亿|億",
    10**9: "billion|bil|bn|bilion", 10**12: "trillion|trilion|万亿|萬億",
})
CURRENCIES = aliases({
    "MYR": "rm|myr|ringgit|令吉", "USD": "us$|usd|as$|美元", "AUD": "a$|au$|aud|澳元",
    "SGD": "s$|sgd|新元", "CNY": "rmb|cny|人民币|人民幣|元", "EUR": "€|eur",
    "GBP": "£|gbp", "JPY": "jpy|日元", "$": "$", "¥": "¥",
    "CAD": "cad|c$|ca$", "NZD": "nzd|nz$", "HKD": "hkd|hk$", "INR": "inr|₹",
    "IDR": "idr|rp", "THB": "thb|฿", "KRW": "krw|₩", "TWD": "twd|nt$",
})
UNITS = aliases({
    "%": "%|per cent|percent|peratus|巴仙", "MW": "mw|megawatts|megawatt|兆瓦|百万瓦",
    "MWh": "mwh|megawatt-hours|megawatt-hour|兆瓦时|兆瓦時", "MVA": "mva",
    "GW": "gw|gigawatts|gigawatt|吉瓦", "GWh": "gwh", "kW": "kw|kilowatts|kilowatt|千瓦",
    "kWh": "kwh|千瓦时|千瓦時", "W": "w|watts|watt|瓦", "Wh": "wh",
    "years": "years|year|tahun|年", "hectares": "hectares|hectare|hektar|公顷|公頃",
    "m2": "m2|square metres|square meters|square metre|square meter|平方米",
    "pp": "percentage points|percentage point|mata peratusan|个百分点|個百分點",
    "kg": "kg|kilograms|kilogram", "ms": "ms|milliseconds|millisecond",
    "h": "h|hour|hours|jam|小时|小時",
})
NUMBER = r"[+-]?(?:(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?|\.[0-9]+)"
# ASCII word boundaries prevent 'mil' in 'milestones' while allowing Chinese
# prose to touch its figures. Project identifiers such as JHR2 are not counts.
END_WORD = r"(?![a-z])"
SCALE = choices(SCALES) + END_WORD + r"(?!瓦)"
CURRENCY = choices(CURRENCIES)
UNIT = choices(UNITS) + END_WORD
QUANTITY = (
    rf"(?:(?P<money_sign>[+-])?(?P<prefix>{CURRENCY})\s*)?(?P<n>{NUMBER})"
    rf"(?:\s*(?P<scale>{SCALE}))?"
    rf"(?:\s*(?P<suffix>{CURRENCY}){END_WORD})?"
    # Also retain unfamiliar attached units and uppercase unit codes verbatim.
    rf"(?:[\s-]*(?P<unit>{UNIT})|(?P<attached>[a-z]+)|\s+(?P<code>(?-i:[A-Z]{{2,}})\b))?"
    rf"(?:\s*(?:/|\bper\s+)(?P<per>{UNIT}|[a-z]+))?"
)

EN_SMALL = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
MS_SMALL = "sifar satu dua tiga empat lima enam tujuh lapan sembilan sepuluh sebelas".split()
CARDINALS = {word: n for words in (EN_SMALL, MS_SMALL) for n, word in enumerate(words)}
for i, tens in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2):
    CARDINALS[tens] = 10 * i
    for n in range(1, 10):
        CARDINALS[tens + " " + EN_SMALL[n]] = 10 * i + n
        CARDINALS[tens + "-" + EN_SMALL[n]] = 10 * i + n
for n in range(2, 10):
    CARDINALS[MS_SMALL[n] + " belas"] = 10 + n
    CARDINALS[MS_SMALL[n] + " puluh"] = 10 * n
    for i in range(1, 10):
        CARDINALS[MS_SMALL[n] + " puluh " + MS_SMALL[i]] = 10 * n + i
CARDINALS.update({"seratus": 100, "seribu": 1000, "sejuta": 10**6})
WORD_NUMBER = re.compile(r"(?<![a-z0-9])" + choices(CARDINALS) + r"(?![a-z0-9])", re.I)
IMPLIED_ONE = re.compile(r"\b(?:(?P<half>half)\s+)?a\s+(?=hundred\b|thousand\b|million\b|billion\b|trillion\b)", re.I)
HUNDREDS = re.compile(r"\b([1-9])\s+(?:hundred|ratus)\s+(?:(?:and|dan)\s+)?([1-9][0-9]?)\b", re.I)

ZH_DIGITS = {c: str(i) for i, c in enumerate("零一二三四五六七八九")}
ZH_DIGITS.update({"〇": "0", "两": "2", "兩": "2"})
ZH_SMALL = {"十": 10, "百": 100, "千": 1000}
ZH_LARGE = {"万": 10**4, "萬": 10**4, "亿": 10**8, "億": 10**8}
ZH_NUMBER = re.compile(r"[零〇一二三四五六七八九两兩十](?:(?!千瓦|百万瓦)[零〇一二三四五六七八九两兩十百千万萬亿億])*")
ZH_FRACTION = re.compile("[点點]([" + "".join(ZH_DIGITS) + "]+)")


def chinese_cardinal(text: str) -> int:
    # Larger place values bind last: 一万亿 is (one ten-thousand) hundred-million.
    for scale in ("亿", "億", "万", "萬"):
        if scale in text:
            left, right = text.split(scale, 1)
            return chinese_cardinal(left) * ZH_LARGE[scale] + chinese_cardinal(right)
    group = 0
    digits = ""
    for char in text:
        if char in ZH_DIGITS:
            digits += ZH_DIGITS[char]
        elif char in ZH_SMALL:
            group += int(digits or "1") * ZH_SMALL[char]
            digits = ""
    return group + int(digits or "0")


PATTERNS = {kind: re.compile(r"(?<![a-z0-9])" + pattern, re.I)
            for kind, pattern in {**DATES, "quantity": QUANTITY}.items()}


def date_key(kind: str, token: re.Match) -> tuple:
    parts = token.groupdict()
    year = int(parts["y"]) if parts.get("y") else None
    if kind == "weekday":
        return ("weekday", WEEKDAYS[token[0].lower()])
    if kind == "zh_year":
        return ("quantity", year, (), "", "")
    if kind in {"quarter", "zh_quarter"}:
        quarter = int(parts["q"]) if parts["q"] else ORDINALS[parts["ord"].lower()]
        return ("quarter", year, quarter)
    if kind == "half":
        half = parts["h"] or parts["h_after"]
        return ("half", year, int(half) if half else ORDINALS[(parts["ord"] or parts["ms"]).lower()])
    if kind == "slash":
        return ("numeric date", token[0])
    month = parts["m"].lower().rstrip(".")
    return ("date", year, int(month) if month.isdecimal() else MONTHS[month],
            int(parts["d"]) if parts.get("d") else None)


def quantity_key(token: re.Match) -> tuple:
    value = Fraction(token["n"].replace(",", ""))
    if token["money_sign"] == "-":
        value = -value
    if token["scale"]:
        value *= SCALES[token["scale"].lower()]
    currency = tuple(CURRENCIES[c.lower()] for c in (token["prefix"], token["suffix"]) if c)
    unit = token["unit"] or token["attached"] or token["code"] or ""
    return ("quantity", value, currency, canonical_unit(unit), canonical_unit(token["per"] or ""))


def canonical_unit(unit: str) -> str:
    # The lowercase SI prefix in mW / mWh means milli, not mega.
    return unit if unit in {"mW", "mWh"} else UNITS.get(unit.lower(), unit)


def figures(text: str, *, cited: bool = False) -> Iterator[tuple[tuple, str]]:
    text = unicodedata.normalize("NFKC", text).replace("−", "-")
    text = IMPLIED_ONE.sub(lambda m: "0.5 " if m["half"] else "1 ", text)
    text = WORD_NUMBER.sub(lambda m: str(CARDINALS[m[0].lower()]), text)
    text = HUNDREDS.sub(lambda m: str(100 * int(m[1]) + int(m[2])), text)
    text = ZH_FRACTION.sub(lambda m: "." + "".join(ZH_DIGITS[c] for c in m[1]), text)
    text = ZH_NUMBER.sub(lambda m: str(chinese_cardinal(m[0])), text)
    text = re.sub(r"百分之(" + NUMBER + ")", r"\1%", text)
    # Longest at each start wins, e.g. a quarter with its year over a single
    # quantity. Dates win exact ties by pattern order.
    matches = [(kind, m) for kind, rx in PATTERNS.items() for m in rx.finditer(text)]
    end = 0
    for kind, token in sorted(matches, key=lambda item: (item[1].start(), -item[1].end())):
        if token.start() < end:
            continue
        end = token.end()
        key = quantity_key(token) if kind == "quantity" else date_key(kind, token)
        yield key, token[0]
        if cited and key[0] in {"date", "quarter", "half"} and key[1] is not None:
            yield ("quantity", key[1], (), "", ""), token[0]
            yield (key[0], None, *key[2:]), token[0]
            if key[0] == "date":
                yield ("date", key[1], key[2], None), token[0]
        if cited and key[0] == "date":
            yield ("date", None, key[2], None), token[0]
