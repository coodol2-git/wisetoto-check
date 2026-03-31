import re
from typing import Dict, List

import requests
from bs4 import BeautifulSoup


DEFAULT_WISETOTO_URL = "https://www.wisetoto.com/gameinfo/proto/proto_list.htm"


def _to_float(text: str):
    cleaned = text.strip().replace(",", "")
    if re.fullmatch(r"\d+(\.\d+)?", cleaned):
        return float(cleaned)
    return None


def fetch_proto_odds(url: str = DEFAULT_WISETOTO_URL, timeout: int = 15) -> List[Dict]:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Referer": "https://www.wisetoto.com/",
    }

    response = requests.get(url, headers=headers, timeout=timeout)
    response.raise_for_status()

    if response.encoding is None:
        response.encoding = response.apparent_encoding or "utf-8"

    soup = BeautifulSoup(response.text, "html.parser")
    rows = soup.select("tr")

    matches: List[Dict] = []
    seen = set()

    for row in rows:
        cells = row.find_all(["td", "th"])
        if not cells:
            continue

        cell_texts = [c.get_text(" ", strip=True) for c in cells]
        numeric_values = []
        for txt in cell_texts:
            value = _to_float(txt)
            if value is not None:
                numeric_values.append(value)

        # 승/무/패에 해당하는 3개 배당값이 없는 행은 건너뜀
        if len(numeric_values) < 3:
            continue

        win, draw, lose = numeric_values[:3]
        non_numeric_text = [t for t in cell_texts if _to_float(t) is None]
        match_name = " / ".join(non_numeric_text[:3]).strip(" /")
        if not match_name:
            continue

        key = (match_name, win, draw, lose)
        if key in seen:
            continue
        seen.add(key)

        matches.append(
            {
                "match": match_name,
                "win": win,
                "draw": draw,
                "lose": lose,
            }
        )

    return matches
