"""The 54 weekly parashot, in Torah order, with Hebrew names and common spellings.

lookup("Vayechi"), lookup("Vayehi"), lookup("Vayakhel-Pekudei") all work.
"""

import difflib
import re

BOOKS = [
    ("Bereshit", "בְּרֵאשִׁית"),
    ("Shemot", "שְׁמוֹת"),
    ("Vayikra", "וַיִּקְרָא"),
    ("Bamidbar", "בְּמִדְבַּר"),
    ("Devarim", "דְּבָרִים"),
]

# (name, hebrew, book, other spellings)
PARASHOT = [
    ("Bereshit", "בְּרֵאשִׁית", "Bereshit", ["Bereishit", "Breishit", "Bereishis", "Bereshis"]),
    ("Noach", "נֹחַ", "Bereshit", ["Noah"]),
    ("Lech Lecha", "לֶךְ־לְךָ", "Bereshit", ["Lekh Lekha", "Lech Lcha"]),
    ("Vayera", "וַיֵּרָא", "Bereshit", ["Vayeira", "Vayeirah"]),
    ("Chayei Sarah", "חַיֵּי שָׂרָה", "Bereshit", ["Chayei Sara", "Chaye Sarah", "Hayei Sarah", "Chayei Soroh"]),
    ("Toldot", "תּוֹלְדֹת", "Bereshit", ["Toledot", "Toldos", "Toldoth"]),
    ("Vayetzei", "וַיֵּצֵא", "Bereshit", ["Vayeitzei", "Vayetze", "Vayeitzei", "Vayetse"]),
    ("Vayishlach", "וַיִּשְׁלַח", "Bereshit", ["Vayishlah"]),
    ("Vayeshev", "וַיֵּשֶׁב", "Bereshit", ["Vayeishev", "Vayeshv"]),
    ("Miketz", "מִקֵּץ", "Bereshit", ["Mikeitz", "Mikketz", "Mikets"]),
    ("Vayigash", "וַיִּגַּשׁ", "Bereshit", ["Vayiggash"]),
    ("Vayechi", "וַיְחִי", "Bereshit", ["Vayehi", "Vaychi", "Vayhi", "Vayechee"]),
    ("Shemot", "שְׁמוֹת", "Shemot", ["Shemos", "Shmot", "Shmos"]),
    ("Vaera", "וָאֵרָא", "Shemot", ["Va'era", "Vaeira", "Va'eira"]),
    ("Bo", "בֹּא", "Shemot", []),
    ("Beshalach", "בְּשַׁלַּח", "Shemot", ["Beshallach", "B'shalach", "Beshalah"]),
    ("Yitro", "יִתְרוֹ", "Shemot", ["Yisro", "Jethro"]),
    ("Mishpatim", "מִשְׁפָּטִים", "Shemot", []),
    ("Terumah", "תְּרוּמָה", "Shemot", ["Trumah", "Teruma"]),
    ("Tetzaveh", "תְּצַוֶּה", "Shemot", ["Tetzave", "Tetsaveh"]),
    ("Ki Tisa", "כִּי תִשָּׂא", "Shemot", ["Ki Sisa", "Ki Tissa", "Ki Thisa"]),
    ("Vayakhel", "וַיַּקְהֵל", "Shemot", ["Vayakheil", "Vayak'hel"]),
    ("Pekudei", "פְקוּדֵי", "Shemot", ["Pekude", "Pekudey"]),
    ("Vayikra", "וַיִּקְרָא", "Vayikra", []),
    ("Tzav", "צַו", "Vayikra", ["Tsav"]),
    ("Shemini", "שְׁמִינִי", "Vayikra", ["Shmini", "Sh'mini"]),
    ("Tazria", "תַזְרִיעַ", "Vayikra", ["Sazria", "Tazriya"]),
    ("Metzora", "מְצֹרָע", "Vayikra", ["Metzorah", "Metsora"]),
    ("Acharei Mot", "אַחֲרֵי מוֹת", "Vayikra", ["Achrei Mot", "Acharei", "Acharei Mos"]),
    ("Kedoshim", "קְדֹשִׁים", "Vayikra", ["K'doshim"]),
    ("Emor", "אֱמֹר", "Vayikra", []),
    ("Behar", "בְּהַר", "Vayikra", ["B'har"]),
    ("Bechukotai", "בְּחֻקֹּתַי", "Vayikra", ["Bechukosai", "Bechukotay", "B'chukotai"]),
    ("Bamidbar", "בְּמִדְבַּר", "Bamidbar", ["Bemidbar", "B'midbar"]),
    ("Nasso", "נָשֹׂא", "Bamidbar", ["Naso", "Nasa"]),
    ("Behaalotecha", "בְּהַעֲלֹתְךָ", "Bamidbar", ["Beha'alotcha", "Behaalotcha", "Behaaloscha", "Beha'alotecha"]),
    ("Shelach", "שְׁלַח־לְךָ", "Bamidbar", ["Shlach", "Sh'lach", "Shelach Lecha"]),
    ("Korach", "קֹרַח", "Bamidbar", ["Korah"]),
    ("Chukat", "חֻקַּת", "Bamidbar", ["Chukas", "Hukat", "Chukkat"]),
    ("Balak", "בָּלָק", "Bamidbar", []),
    ("Pinchas", "פִּינְחָס", "Bamidbar", ["Pinhas", "Pinchos"]),
    ("Matot", "מַטּוֹת", "Bamidbar", ["Mattot", "Matos"]),
    ("Masei", "מַסְעֵי", "Bamidbar", ["Massei", "Maasei", "Masey"]),
    ("Devarim", "דְּבָרִים", "Devarim", ["D'varim", "Dvarim"]),
    ("Vaetchanan", "וָאֶתְחַנַּן", "Devarim", ["Va'etchanan", "Vaeschanan"]),
    ("Eikev", "עֵקֶב", "Devarim", ["Ekev", "Eikev"]),
    ("Re'eh", "רְאֵה", "Devarim", ["Reeh", "Re'e", "Reei"]),
    ("Shoftim", "שֹׁפְטִים", "Devarim", ["Shofetim", "Shoftim"]),
    ("Ki Teitzei", "כִּי־תֵצֵא", "Devarim", ["Ki Tetzei", "Ki Seitzei", "Ki Teitze", "Ki Tetze"]),
    ("Ki Tavo", "כִּי־תָבוֹא", "Devarim", ["Ki Savo", "Ki Thavo"]),
    ("Nitzavim", "נִצָּבִים", "Devarim", ["Nitsavim"]),
    ("Vayelech", "וַיֵּלֶךְ", "Devarim", ["Vayeilech", "Vayelekh"]),
    ("Haazinu", "הַאֲזִינוּ", "Devarim", ["Ha'azinu", "Ha'azinu"]),
    ("V'Zot HaBerachah", "וְזֹאת הַבְּרָכָה", "Devarim", ["Vezot Haberakhah", "Vezot Haberachah", "Zot Haberachah"]),
]


def _norm(s: str) -> str:
    return re.sub(r"[^a-z]", "", s.lower())


_INDEX = {}
for _i, (_name, _he, _book, _alts) in enumerate(PARASHOT, start=1):
    for _variant in [_name, *_alts]:
        _INDEX[_norm(_variant)] = _i


def book_hebrew(book: str) -> str:
    return dict(BOOKS).get(book, "")


def book_order(book: str) -> int:
    names = [b for b, _ in BOOKS]
    return names.index(book) if book in names else len(names)


def _single(name: str):
    key = _norm(name)
    if not key:
        return None
    if key in _INDEX:
        return _INDEX[key]
    close = difflib.get_close_matches(key, _INDEX.keys(), n=1, cutoff=0.82)
    return _INDEX[close[0]] if close else None


def lookup(name: str):
    """Return dict(name, hebrew, book, order, numbers) or None.

    Handles combined weeks such as "Vayakhel-Pekudei" (but keeps "Lech-Lecha" whole).
    """
    numbers = []
    whole = _single(name)
    if whole:
        numbers = [whole]
    else:
        for part in re.split(r"\s*[-–—/&+]\s*|\s+and\s+", name):
            n = _single(part)
            if n and n not in numbers:
                numbers.append(n)
    if not numbers:
        return None
    entries = [PARASHOT[n - 1] for n in numbers]
    return {
        "name": "-".join(e[0] for e in entries),
        "hebrew": "־".join(e[1] for e in entries) if len(entries) > 1 else entries[0][1],
        "book": entries[0][2],
        "order": numbers[0],
        "numbers": numbers,
    }


def slugify(text: str) -> str:
    s = text.lower().replace("'", "").replace("’", "")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "parasha"
