from __future__ import annotations

import asyncio
import html
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from urllib.parse import quote, urljoin, urlsplit

import httpx

from app.config import settings

# NSE publishes these feeds for RSS readers. BSE's announcement and results
# XML feeds are directly published by BSE. They cover filings, not live quotes.
PUBLIC_FEEDS = (
    ("NSE India", "https://archives.nseindia.com/content/RSS/Online_announcements.xml", "exchange announcements"),
    ("BSE India", "https://www.bseindia.com/data/xml/announcements.xml", "exchange announcements"),
    ("BSE India", "https://www.bseindia.com/Data/XML/FinancialResultsFeed.aspx", "financial results"),
    ("Mint", "https://www.livemint.com/rss/markets", "markets news"),
    ("Economic Times", "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms", "markets news"),
    ("Business Standard", "https://www.business-standard.com/rss/markets-106.rss", "markets news"),
)
POSITIVE_TERMS = {
    "growth", "record", "beat", "profit rises", "profit jumps", "upgrade", "expansion", "surge", "strong",
    "wins order", "bags order", "approval", "buyback", "dividend", "raises guidance", "debt cut", "debt-free",
    "buy rating", "buy call", "overweight", "outperform", "rally", "upside", "beats estimates",
}
NEGATIVE_TERMS = {
    "loss", "decline", "downgrade", "weak", "fraud", "investigation", "penalty", "risk", "falls", "fall",
    "probe", "warning", "default", "misses estimates", "profit falls", "profit drops", "resigns", "recall",
    "sell rating", "sell call", "underweight", "underperform", "cuts target", "target cut", "downside",
}
_cache: dict[str, tuple[float, dict]] = {}

# Common NSE symbols and the names used by publishers. Public RSS headlines
# often use a short brand name (for example, RIL) instead of the full query.
# Unknown symbols still use literal matching below.
STOCK_ALIASES = {
    "RELIANCE": ("reliance industries", "ril", "reliance"),
    "TCS": ("tata consultancy services", "tcs"),
    "INFY": ("infosys", "infy"),
    "HDFCBANK": ("hdfc bank", "hdfc"),
    "ICICIBANK": ("icici bank", "icici"),
    "SBIN": ("state bank of india", "sbi", "sbin"),
    "BHARTIARTL": ("bharti airtel", "airtel"),
    "ITC": ("itc limited", "itc"),
    "LT": ("larsen & toubro", "larsen and toubro", "l&t", "lt"),
    "HINDUNILVR": ("hindustan unilever", "hul"),
    "KOTAKBANK": ("kotak mahindra bank", "kotak bank", "kotak"),
    "AXISBANK": ("axis bank", "axis"),
    "BAJFINANCE": ("bajaj finance",),
    "BAJAJFINSV": ("bajaj finserv",),
    "MARUTI": ("maruti suzuki", "maruti"),
    "TATAMOTORS": ("tata motors",),
    "TATASTEEL": ("tata steel",),
    "TATACONSUM": ("tata consumer products", "tata consumer"),
    "WIPRO": ("wipro",),
    "HCLTECH": ("hcl technologies", "hcl tech"),
    "SUNPHARMA": ("sun pharmaceutical", "sun pharma"),
    "ONGC": ("oil and natural gas corporation", "ongc"),
    "NTPC": ("ntpc",),
    "POWERGRID": ("power grid corporation", "powergrid"),
    "ADANIENT": ("adani enterprises",),
    "ADANIPORTS": ("adani ports",),
    "ASIANPAINT": ("asian paints",),
    "ULTRACEMCO": ("ultratech cement", "ultratech"),
    "TITAN": ("titan company", "titan"),
    "NESTLEIND": ("nestle india",),
    "COALINDIA": ("coal india",),
    "JSWSTEEL": ("jsw steel",),
    "INDUSINDBK": ("indusind bank",),
    "TECHM": ("tech mahindra",),
    "GRASIM": ("grasim industries",),
    "EICHERMOT": ("eicher motors",),
    "HEROMOTOCO": ("hero motocorp", "hero moto corp"),
    "DRREDDY": ("dr reddy", "dr reddy's laboratories", "dr reddys laboratories"),
    "CIPLA": ("cipla",),
    "DIVISLAB": ("divi's laboratories", "divis laboratories"),
    "APOLLOHOSP": ("apollo hospitals", "apollo hospitals enterprise"),
    "BRITANNIA": ("britannia industries",),
    "BPCL": ("bharat petroleum", "bpcl"),
    "M&M": ("mahindra and mahindra", "mahindra & mahindra"),
    "SBILIFE": ("sbi life insurance", "sbi life"),
    "SHRIRAMFIN": ("shriram finance",),
    "HDFCLIFE": ("hdfc life", "hdfc life insurance"),
    "LTIM": ("ltimindtree", "lti mindtree"),
    "JIOFIN": ("jio financial services", "jio finance"),
    "TRENT": ("trent limited",),
    "BEL": ("bharat electronics",),
    "ETERNAL": ("eternal limited", "zomato"),
    "PFC": ("power finance corporation",),
    "RECLTD": ("rec limited", "rural electrification corporation"),
    "IOC": ("indian oil corporation", "indian oil"),
    "GAIL": ("gail india",),
    "DLF": ("dlf limited",),
    "HAL": ("hindustan aeronautics",),
    "VEDL": ("vedanta limited", "vedanta"),
    "IDFCFIRSTB": ("idfc first bank",),
    "MUTHOOTFIN": ("muthoot finance",),
    "CHOLAFIN": ("cholamandalam investment", "chola finance"),
    "DABUR": ("dabur india",),
    "GODREJCP": ("godrej consumer products",),
    "PIDILITIND": ("pidilite industries",),
    "INDIGO": ("interglobe aviation", "indigo airlines"),
    "CANBK": ("canara bank",),
    "BANKBARODA": ("bank of baroda", "bob"),
    "PNB": ("punjab national bank",),
    "UNIONBANK": ("union bank of india",),
    "IRCTC": ("indian railway catering and tourism",),
    "RVNL": ("rail vikas nigam",),
    "ZYDUSLIFE": ("zydus lifesciences", "zydus life sciences"),
    "LUPIN": ("lupin limited",),
    "DMART": ("avenue supermarts",),
    "NAUKRI": ("info edge india", "naukri.com"),
    "PERSISTENT": ("persistent systems",),
    "POLYCAB": ("polycab india",),
    "PAGEIND": ("page industries",),
    "HAVELLS": ("havells india",),
    "COLPAL": ("colgate palmolive india", "colgate-palmolive india"),
    "MARICO": ("marico limited",),
    "BOSCHLTD": ("bosch limited",),
    "CUMMINSIND": ("cummins india",),
    "AUROPHARMA": ("auro pharma", "aurobindo pharma"),
    "TORNTPHARM": ("torrent pharmaceuticals",),
    "MOTHERSON": ("samvardhana motherson", "motherson"),
    "BANDHANBNK": ("bandhan bank",),
    "FEDERALBNK": ("federal bank",),
    "YESBANK": ("yes bank",),
    "IDBI": ("idbi bank",),
    "NMDC": ("nmdc limited",),
    "SAIL": ("steel authority of india",),
    "CONCOR": ("container corporation of india",),
    "BHEL": ("bharat heavy electricals",),
    "ASHOKLEY": ("ashok leyland",),
    "TVSMOTOR": ("tvs motor",),
    "BALKRISIND": ("balkrishna industries",),
    "MOTHERSON": ("samvardhana motherson", "motherson"),
}


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _child_text(node: ET.Element, name: str) -> str:
    for child in node.iter():
        if _local_name(child.tag) == name.lower() and child.text:
            return " ".join(child.text.split())
    return ""


def _clean_text(value: str) -> str:
    value = html.unescape(re.sub(r"<[^>]+>", " ", value))
    for code, char in (("u2018", "‘"), ("u2019", "’"), ("u201c", "“"), ("u201d", "”"), ("u2013", "–"), ("u2014", "—")):
        value = value.replace(code, char)
    return " ".join(value.split())


def _entry_items(xml_text: str) -> list[dict]:
    root = ET.fromstring(xml_text)
    items = [node for node in root.iter() if _local_name(node.tag) in {"item", "entry"}]
    output = []
    for item in items:
        title = _clean_text(_child_text(item, "title"))
        link = _child_text(item, "link")
        if not link:
            for child in item.iter():
                if _local_name(child.tag) == "link" and child.attrib.get("href"):
                    link = child.attrib["href"]
                    break
        description = _clean_text(_child_text(item, "description") or _child_text(item, "summary") or _child_text(item, "content"))
        published = _child_text(item, "pubdate") or _child_text(item, "published") or _child_text(item, "updated")
        if link:
            link = urljoin("https://www.bseindia.com/", link)
        if title and link and urlsplit(link).scheme in {"https", "http"}:
            output.append({"title": title, "url": link, "snippet": description[:400], "published_at": published or None})
    return output


async def _read_feed(client: httpx.AsyncClient, feed: tuple[str, str, str]) -> tuple[tuple[str, str, str], list[dict]]:
    error: Exception | None = None
    for attempt in range(3):
        try:
            response = await client.get(feed[1])
            if response.status_code == 429 or response.status_code >= 500:
                error = httpx.HTTPStatusError(f"HTTP {response.status_code}", request=response.request, response=response)
                if attempt < 2:
                    await asyncio.sleep(0.4 * (attempt + 1))
                    continue
            response.raise_for_status()
            return feed, _entry_items(response.text)
        except (httpx.HTTPError, ET.ParseError) as exc:
            error = exc
            if attempt < 2 and (not isinstance(exc, httpx.HTTPStatusError) or exc.response.status_code >= 500 or exc.response.status_code == 429):
                await asyncio.sleep(0.4 * (attempt + 1))
                continue
            break
    raise RuntimeError(f"{feed[0]} feed unavailable ({type(error).__name__ if error else 'unknown error'}).")


def _title_key(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", title.casefold())


def _match_stock_terms(text: str, query: str, symbol: str | None) -> list[str]:
    normalized_text = f" {re.sub(r'[^a-z0-9]+', ' ', text.casefold()).strip()} "
    normalized_query = query.casefold().strip()
    terms = [normalized_query]
    if symbol:
        terms.extend(STOCK_ALIASES.get(symbol.upper(), ()))
        terms.append(symbol.casefold())
    # Permit a user to search a known alias such as RIL or HUL directly.
    for aliases in STOCK_ALIASES.values():
        if normalized_query in aliases:
            terms.extend(aliases)
            break
    matched = []
    for term in dict.fromkeys(terms):
        normalized_term = re.sub(r"[^a-z0-9]+", " ", term).strip()
        # Don't match very short symbols in the middle of unrelated words.
        if len(normalized_term) >= 3 and f" {normalized_term} " in normalized_text:
            matched.append(term)
    if matched:
        return matched
    # Match all significant words for long company names without requiring a
    # hard-coded list of companies or matching generic suffixes on their own.
    tokens = [t for t in re.findall(r"[a-z0-9]+", normalized_query) if len(t) > 3 and t not in {"limited", "ltd", "company", "corporation"}]
    if len(tokens) >= 2 and all(f" {t} " in normalized_text for t in tokens):
        return tokens
    return []


def _headline_signal(text: str) -> tuple[str, list[str]]:
    normalized = re.sub(r"\s+", " ", text.casefold())
    positive = [term for term in POSITIVE_TERMS if term in normalized]
    negative = [term for term in NEGATIVE_TERMS if term in normalized]
    if positive and not negative:
        return "positive", positive
    if negative and not positive:
        return "negative", negative
    if positive and negative:
        return "mixed", positive + negative
    return "neutral", []


def _recommendation(sources: list[dict]) -> dict:
    directional = [item for item in sources if item["news_signal"] in {"positive", "negative", "mixed"}]
    positive = sum(item["news_signal"] == "positive" for item in directional)
    negative = sum(item["news_signal"] == "negative" for item in directional)
    mixed = sum(item["news_signal"] == "mixed" for item in directional)
    publishers = {item["source_name"] for item in directional}
    score = round(50 + 50 * (positive - negative) / max(1, len(directional)), 1) if directional else None
    if len(directional) < 3 or len(publishers) < 2:
        view, confidence = "INSUFFICIENT NEWS", "low"
    elif positive - negative >= 2 and positive / max(1, len(directional)) >= 0.6:
        view, confidence = "BUY (NEWS SIGNAL)", "moderate" if len(directional) >= 5 else "low"
    elif negative - positive >= 2 and negative / max(1, len(directional)) >= 0.6:
        view, confidence = "SELL (NEWS SIGNAL)", "moderate" if len(directional) >= 5 else "low"
    else:
        view, confidence = "HOLD (MIXED NEWS)", "low"
    return {
        "view": view, "score": score, "confidence": confidence,
        "method": "Explainable keyword tally on public publisher-feed titles and summaries; not a probability or full investment recommendation.",
        "positive_headlines": positive, "negative_headlines": negative, "mixed_headlines": mixed,
        "independent_publishers": len(publishers),
        "note": "A news-only direction is issued only when at least three directional headlines from two publishers agree. Prices, fundamentals, analyst ratings, and personal risk tolerance are not included.",
    }


def _exchange_quote_links(stock: str) -> dict:
    quote_query = quote(stock.strip(), safe="")
    return {
        "status": "link_only", "provider": "NSE India / BSE India",
        "quote_url": f"https://www.nseindia.com/get-quotes/equity?symbol={quote_query}",
        "bse_quote_url": "https://www.bseindia.com/",
        "note": "Open the exchange quote page for the latest displayed price. This app reads exchange filings from RSS; scripted quote extraction is disabled under exchange data and website restrictions.",
    }


async def research_stock(stock: str, refresh: bool = False) -> dict:
    stock = " ".join(stock.strip().split())
    if not stock or len(stock) > 100:
        raise ValueError("Enter a company name or ticker up to 100 characters.")
    cache_key = stock.casefold()
    now = time.time()
    cached = _cache.get(cache_key)
    if not refresh and cached and now - cached[0] < max(0, settings.stock_research_cache_seconds):
        return {**cached[1], "cache_hit": True}

    symbol = stock.upper() if re.fullmatch(r"[A-Za-z0-9&.-]{1,24}", stock) else None
    retrieved = datetime.now(timezone.utc).isoformat()
    feed_failures: list[str] = []
    headers = {"User-Agent": "Advaitra local RSS reader/1.0", "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml"}
    async with httpx.AsyncClient(timeout=httpx.Timeout(12), headers=headers, follow_redirects=True) as client:
        results = await asyncio.gather(*[_read_feed(client, feed) for feed in PUBLIC_FEEDS], return_exceptions=True)

    seen: set[str] = set()
    sources: list[dict] = []
    for index, result in enumerate(results):
        if isinstance(result, Exception):
            feed_failures.append(str(result))
            continue
        feed, items = result
        for item in items:
            matched_terms = _match_stock_terms(f"{item['title']} {item['snippet']}", stock, symbol)
            if not matched_terms:
                continue
            title_key = _title_key(item["title"])
            if title_key in seen:
                continue
            seen.add(title_key)
            signal, terms = _headline_signal(f"{item['title']} {item['snippet']}")
            sources.append({
                "title": item["title"], "url": item["url"], "source_name": feed[0], "snippet": item["snippet"],
                "published_at": item["published_at"], "retrieved_at": retrieved, "information_type": feed[2],
                "data_provider": "Publisher/exchange public RSS feed", "verification_status": "publisher_feed_entry",
                "quality": "Headline and feed summary only; open the original link for the full report.",
                "matched_queries": matched_terms, "extracted_content": None, "news_signal": signal, "matched_terms": terms,
            })
    sources.sort(key=lambda item: item["published_at"] or "", reverse=True)

    successful_feeds = len(PUBLIC_FEEDS) - len(feed_failures)
    market_data = _exchange_quote_links(stock)
    result = {
        "status": "ok" if sources else ("no_results" if successful_feeds else "sources_unavailable"),
        "query": stock, "resolved_company": None, "symbol": symbol, "searched_at": retrieved,
        "provider": "Direct public publisher and exchange feeds",
        "sources_checked": [{"name": name, "url": url, "type": feed_type} for name, url, feed_type in PUBLIC_FEEDS],
        "successful_feed_count": successful_feeds, "feed_errors": feed_failures, "cache_hit": False,
        "sources": sources,
        "news_sentiment": {
            "label": "mixed or neutral" if not sources else ("positive" if sum(s["news_signal"] == "positive" for s in sources) > sum(s["news_signal"] == "negative" for s in sources) else "negative" if sum(s["news_signal"] == "negative" for s in sources) > sum(s["news_signal"] == "positive" for s in sources) else "mixed or neutral"),
            "positive_terms": sum(s["news_signal"] == "positive" for s in sources),
            "negative_terms": sum(s["news_signal"] == "negative" for s in sources),
            "method": "Keyword classification of public publisher RSS titles and summaries; matched terms are shown on each item.",
        },
        "analyst_recommendations": {"status": "not_structured", "items": [], "note": "Structured analyst ratings and targets are not extracted. No rating is inferred from a headline."},
        "market_data": market_data,
        "fundamentals": {"status": "not_collected", "note": "Public news and exchange announcements only; financial ratios are not estimated."},
        "recommendation": _recommendation(sources),
        "valuation": {"status": "not_available", "fair_value": None, "bear_case": None, "base_case": None, "bull_case": None},
        "risk_analysis": {"status": "not_available", "note": "News headlines alone cannot quantify balance-sheet or valuation risk."},
        "coverage_note": "Exchange announcements and financial results are read from NSE and BSE public feeds, alongside publisher market-news feeds. Exchange quote links are provided for the latest displayed price. A zero-result search does not mean the company has no news.",
    }
    _cache[cache_key] = (time.time(), result)
    return result
