"""Trading vocabulary used to surface concepts in reports.

Bilingual list — English + Hindi (Devanagari + common Hinglish romanization).
Match is case-insensitive whole-word for ASCII; substring for Devanagari.
The goal isn't to be exhaustive; it's to give the report 'Concepts mentioned'
sections that are mechanical / explainable, not LLM hallucinated.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass


# (canonical_name, [aliases including Hindi spellings])
CONCEPTS: list[tuple[str, list[str]]] = [
    # --- Price action ---
    ("Support", ["support", "सपोर्ट", "support level"]),
    ("Resistance", ["resistance", "रेजिस्टेंस", "resistance level"]),
    ("Trend", ["trend", "uptrend", "downtrend", "ट्रेंड", "अपट्रेंड", "डाउनट्रेंड"]),
    ("Breakout", ["breakout", "ब्रेकआउट", "break out"]),
    ("Breakdown", ["breakdown", "ब्रेकडाउन"]),
    ("Reversal", ["reversal", "रिवर्सल"]),
    ("Consolidation", ["consolidation", "sideways", "रेंज", "range bound"]),
    ("Volume", ["volume", "वॉल्यूम", "volumes"]),
    ("Liquidity", ["liquidity", "लिक्विडिटी"]),
    ("Gap up", ["gap up", "गैप अप", "gap-up"]),
    ("Gap down", ["gap down", "गैप डाउन", "gap-down"]),

    # --- Candlestick patterns ---
    ("Doji", ["doji", "डोजी"]),
    ("Hammer", ["hammer", "हैमर"]),
    ("Shooting star", ["shooting star", "शूटिंग स्टार"]),
    ("Engulfing", ["engulfing", "bullish engulfing", "bearish engulfing", "एंगल्फिंग"]),
    ("Marubozu", ["marubozu", "मारूबोज़ू", "marubozo"]),
    ("Pin bar", ["pin bar", "pinbar", "पिन बार"]),
    ("Inside bar", ["inside bar", "इनसाइड बार"]),
    ("Three white soldiers", ["three white soldiers"]),
    ("Three black crows", ["three black crows"]),
    ("Morning star", ["morning star", "मॉर्निंग स्टार"]),
    ("Evening star", ["evening star", "इवनिंग स्टार"]),
    ("Harami", ["harami", "हरामी"]),

    # --- Chart patterns ---
    ("Head and shoulders", ["head and shoulders", "h&s", "head & shoulders"]),
    ("Double top", ["double top", "डबल टॉप"]),
    ("Double bottom", ["double bottom", "डबल बॉटम"]),
    ("Triangle", ["triangle", "ascending triangle", "descending triangle", "त्रिकोण"]),
    ("Flag", ["flag pattern", "bull flag", "bear flag", "फ्लैग"]),
    ("Pennant", ["pennant", "पेनेंट"]),
    ("Wedge", ["wedge", "rising wedge", "falling wedge", "वेज"]),
    ("Cup and handle", ["cup and handle", "cup & handle"]),

    # --- Indicators ---
    ("RSI", ["rsi", "relative strength index", "आरएसआई"]),
    ("MACD", ["macd"]),
    ("Moving average", ["moving average", "ma", "sma", "ema", "मूविंग एवरेज", "एमए"]),
    ("Bollinger Bands", ["bollinger band", "bollinger bands", "बोलिंगर"]),
    ("Stochastic", ["stochastic", "स्टोकेस्टिक"]),
    ("ADX", ["adx", "average directional index"]),
    ("ATR", ["atr", "average true range"]),
    ("VWAP", ["vwap"]),
    ("Fibonacci", ["fibonacci", "fib", "fib retracement", "fibonacci retracement", "फिबोनाची"]),
    ("Pivot point", ["pivot point", "pivot points", "पिवट"]),
    ("Ichimoku", ["ichimoku"]),
    ("Supertrend", ["supertrend", "सुपरट्रेंड"]),

    # --- Risk / trade management ---
    ("Stop loss", ["stop loss", "stoploss", "sl", "स्टॉप लॉस"]),
    ("Target", ["target", "तर्गेट", "टार्गेट", "tgt"]),
    ("Risk reward", ["risk reward", "risk-reward", "rr", "risk:reward", "रिस्क रिवॉर्ड"]),
    ("Position sizing", ["position sizing", "position size", "पोज़िशन साइज़"]),
    ("Trailing stop", ["trailing stop", "trailing sl"]),
    ("Hedging", ["hedging", "hedge", "हेज"]),

    # --- Markets / instruments ---
    ("Nifty", ["nifty", "निफ्टी"]),
    ("Bank Nifty", ["bank nifty", "banknifty", "बैंक निफ्टी"]),
    ("Sensex", ["sensex", "सेंसेक्स"]),
    ("Futures", ["futures", "future", "fno", "f&o", "फ्यूचर्स"]),
    ("Options", ["options", "option", "call option", "put option", "ऑप्शन"]),
    ("Call", ["call option", "ce", " call "]),
    ("Put", ["put option", "pe", " put "]),
    ("Strike price", ["strike price", "strike", "स्ट्राइक"]),
    ("Premium", ["premium", "प्रीमियम"]),
    ("Open Interest", ["open interest", "oi", "ओआई"]),
    ("IV", ["implied volatility", " iv "]),

    # --- Strategy concepts ---
    ("Scalping", ["scalping", "scalp", "स्कैल्पिंग"]),
    ("Swing trading", ["swing trading", "swing trade", "स्विंग"]),
    ("Intraday", ["intraday", "इंट्राडे"]),
    ("Positional", ["positional", "पोज़िशनल"]),
    ("Backtesting", ["backtest", "backtesting", "बैकटेस्ट"]),
    ("Order block", ["order block", "ob"]),
    ("FVG", ["fair value gap", "fvg"]),
    ("Liquidity grab", ["liquidity grab", "stop hunt"]),
    ("Smart money", ["smart money", "smc", "smart money concept"]),
    ("Demand zone", ["demand zone", "supply zone"]),

    # --- Hindi-specific market slang ---
    ("Tezi (bullish)", ["तेज़ी", "tezi", "तेजी"]),
    ("Mandi (bearish)", ["मंदी", "mandi"]),
    ("Khareed (buy)", ["खरीद", "khareed", "kharid"]),
    ("Bech (sell)", ["बेच", "bech", "becho"]),
]


@dataclass
class ConceptHit:
    concept: str
    count: int


def detect_concepts(text: str) -> list[ConceptHit]:
    """Return concepts mentioned in `text`, ordered by frequency desc."""
    if not text:
        return []
    lower = text.lower()
    counts: Counter[str] = Counter()
    for canonical, aliases in CONCEPTS:
        c = 0
        for alias in aliases:
            a = alias.lower().strip()
            if not a:
                continue
            if _has_devanagari(a):
                c += lower.count(a)
            else:
                # Whole-word match for ASCII to avoid 'oi' inside 'going'
                c += len(re.findall(rf"(?<![A-Za-z0-9]){re.escape(a)}(?![A-Za-z0-9])", lower))
        if c:
            counts[canonical] = c
    return [ConceptHit(concept=k, count=v) for k, v in counts.most_common()]


def _has_devanagari(s: str) -> bool:
    return any("ऀ" <= ch <= "ॿ" for ch in s)
