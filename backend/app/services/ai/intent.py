"""Intent detection for RAILSETU AI.

A deterministic, offline rule layer. It runs before any AI call so that
railway questions can be answered from real data services, and so the model
receives a clear hint about which tools to use.

It also detects the language of the question, so the answer stays in the same
language unless the user asks for another one.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional


TRAIN_NUMBER = re.compile(r"\b(1[0-9]{4}|2[0-9]{4})\b")
PNR_NUMBER = re.compile(r"\b\d{10}\b")
STATION_CODE = re.compile(r"\b[A-Z]{2,5}\b")
FROM_TO = re.compile(
    r"(?:from|between)\s+([A-Za-z][A-Za-z\s]{2,30}?)\s+(?:to|and|→|-)\s+([A-Za-z][A-Za-z\s]{2,30})",
    re.IGNORECASE,
)
HI_FROM_TO = re.compile(r"([\u0900-\u097F]{2,20})\s+se\s+([\u0900-\u097F]{2,20})", re.IGNORECASE)
THEFT_WORD = re.compile(
    r"\b(chori|stolen|stole|theft|snatched|lost|kho gaya|gum ho)\b", re.IGNORECASE
)
LOST_ITEM = re.compile(
    r"\b(bag|luggage|baggage|saman|mobile|phone|wallet|purse)\b", re.IGNORECASE
)
# "Ticket status" is a PNR question in every supported language. It must not
# fall to live_status through the generic word "status"/"nilai"/"sthiti".
TICKET_STATUS_PHRASE = re.compile(
    r"(?:ticket|booking)\s+status|"
    r"टिकट\s*स्थिति|டிக்கெட்\s*நிலை|ಟಿಕೆಟ್\s*ಸ್ಥಿತಿ|టికెట్\s*స్థితి",
    re.IGNORECASE,
)
EMERGENCY_WORD = re.compile(
    r"\b(fire|smoke|unconscious|bleeding|accident|emergency|harass\w*|assault|"
    r"threat|evacuat\w*|electrocut\w*)\b",
    re.IGNORECASE,
)

# Keyword sets per intent, across the five supported languages.
INTENT_KEYWORDS: dict[str, set[str]] = {
    "live_status": {
        "where is", "running status", "live status", "current status", "now",
        "kahan", "kaha", "chal rahi", "live", "kitni der", "late", "delayed",
        "delay", "epdi", "engae", "nilai", "elli", "एतत", "कहां", "कहाँ",
        "चल रही", "विलंब", "எங்கே", "நிலை", "எಲ್ಲಿ", "ಸ್ಥಿತಿ", "ಎಲ್ಲಿ",
        "ఎక్కడ", "స్థితి", "ఆలస్యం",
    },
    "pnr": {"pnr", "pnr status", "booking status", "ticket status", "seat status",
            "पीएनआर", "பி.என்.ஆர்", "पीएनआर स्थिति"},
    "train_info": {"train", "train details", "schedule", "route", "timetable", "stops",
                   "गाड़ी", "ट्रेन", "ரயில்", "ರೈಲು", "రైలు", "रूट", "मार्ग"},
    "train_search": {"find trains", "search trains", "trains from", "trains between",
                     "available trains", "which trains", "list trains"},
    "journey_plan": {"plan my journey", "journey", "how do i reach", "how to go",
                     "travel from", "trip", "connect", "connection", "itinerary",
                     "यात्रा", "कैसे पहुंच", "பயணம்", "ಪ್ರಯಾಣ", "ప్రయాణం"},
    "station_info": {"station", "platform", "which platform", "station code",
                     "waiting room", "waiting hall", "cloak room", "clook room",
                     "retiring room", "toilet", "restroom", "amenities", "facility",
                     "facilities", "स्टेशन", "प्लेटफॉर्म", "நிலையம்", "ನಿಲ್ದಾಣ",
                     "స్టేషన్"},
    "railway_rules": {"rac", "waiting list", "wl", "tatkal", "cancellation", "cancel",
                      "refund", "rules", "fare", "charge", "quota", "berth",
                      "coach", "irctc", "नियम", "रद्द", "விதி", "నియమం", "ನಿಯಮ"},
    "news": {"news", "latest", "announcement", "update", "खबर", "समाचार", "செய்தி",
             "ಸುದ್ದಿ", "వార్తలు"},
    "safety": {"emergency", "safety", "safe", "help", "police", "medical",
               "accident", "unsafe", "security", "fire", "smoke", "harassment",
               "alone at night", "night travel", "medical help", "आपातकाल",
               "सुरक्षा", "आग", "ಅಗ್ನಿ", "అగ్ని"},
    "recommendation": {"recommend", "best train", "suggest", "cheapest", "fastest",
                       "advice", "should i", "सुझाव", "सलाह"},
    "complaint": {"complaint", "grievance", "file a complaint", "rail madad",
                  "shikayat", "lost baggage", "lost luggage", "stolen", "no refund",
                  "dirty coach", "not clean", "rude staff", "chori", "चोरी",
                  "புகார்", "திருட்டு", "ದೂರು", "ಕಳ್ಳತನ", "ఫిర్యాదు", "దొంగతనం"},
    "accessibility": {"wheelchair", "divyang", "disability", "disabled", "handicapped",
                      "ramp", "wheel chair", "व्हीलचेयर", "दिव्यांग",
                      "சக்கர நாற்காலி", "ವೀಲ್ಚೇರ್", "వీల్‌చైర్"},
}

LANGUAGE_MARKERS = {
    "hi": ["क", "ख", "ग", "घ", "है", "क्या", "मेरी", "ट्रेन", "कहां", "कृपया"],
    "ta": ["எ", "ட", "ண", "ரயில்", "என்ன", "எங்கே", "நிலை"],
    "kn": ["ರ", "ನ", "ಕ", "ರೈಲು", "ಎಲ್ಲಿ", "ಸ್ಥಿತಿ"],
    "te": ["ఎ", "క", "రైలు", "ఎక్కడ", "స్థితి"],
}

# Romanized (Latin-script) Indian-language words. Two or more mean the user
# wrote a code-mixed sentence, so the answer must use the same mix instead of
# being forced into formal English. Matching is whole-word only.
ROMANIZED_MARKERS = {
    "hi": {
        "kahan", "kaha", "hai", "kya", "meri", "mera", "kitna", "kitni",
        "milega", "milegi", "nahi", "kripya", "chahiye", "batao", "karo",
        "hoga", "kaise", "abhi", "kal", "aaj", "jaldi", "khoya", "chori",
    },
    "ta": {"sollu", "iruku", "illa", "enna", "eppadi", "venum", "vanakkam", "pothu"},
    "kn": {"beku", "illi", "hege", "madbeku", "nanu", "ideya"},
    "te": {"cheppu", "ekkada", "undha", "kavali", "ela", "undhi"},
}
ROMANIZED_WORD_RE = re.compile(r"[a-z]+")

LANGUAGE_NAMES = {
    "en": "English",
    "hi": "Hindi",
    "ta": "Tamil",
    "kn": "Kannada",
    "te": "Telugu",
    "code-mixed": "the same mix of English and an Indian language",
}

RAILWAY_INTENTS = {
    "live_status",
    "pnr",
    "train_info",
    "train_search",
    "journey_plan",
    "station_info",
}

# Intents that must use real railway data and may never be answered by the model
# from memory alone.
DATA_REQUIRED_INTENTS = {"live_status", "pnr", "train_info", "train_search",
                         "journey_plan", "station_info", "news"}


@dataclass
class Intent:
    name: str
    language: str
    confidence: float
    train_number: Optional[str] = None
    pnr: Optional[str] = None
    from_station: Optional[str] = None
    to_station: Optional[str] = None
    station_codes: list[str] = field(default_factory=list)
    requires_live_data: bool = False
    matched_keywords: list[str] = field(default_factory=list)

    @property
    def is_railway(self) -> bool:
        return self.name in RAILWAY_INTENTS

    @property
    def needs_data(self) -> bool:
        return self.requires_live_data or self.name in DATA_REQUIRED_INTENTS

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "language": self.language,
            "confidence": self.confidence,
            "entities": {
                "train_number": self.train_number,
                "pnr": self.pnr,
                "from": self.from_station,
                "to": self.to_station,
                "station_codes": self.station_codes,
            },
            "requires_live_data": self.requires_live_data,
            "matched_keywords": self.matched_keywords,
        }


def detect_language(text: str) -> str:
    scores = {code: 0 for code in LANGUAGE_MARKERS}
    for code, markers in LANGUAGE_MARKERS.items():
        scores[code] += sum(1 for marker in markers if marker in text)
    # Devanagari letters are also used by Marathi; RAILSETU answers in Hindi.
    best = max(scores, key=lambda code: scores[code])
    if scores[best] > 0:
        return best
    words = set(ROMANIZED_WORD_RE.findall((text or "").lower()))
    for markers in ROMANIZED_MARKERS.values():
        if len(words & markers) >= 2:
            return "code-mixed"
    return "en"


class IntentDetector:
    """Rule-based intent detector. Deterministic and cheap."""

    def detect(self, text: str) -> Intent:
        raw = text or ""
        lowered = raw.lower()
        language = detect_language(raw)

        train_matches = TRAIN_NUMBER.findall(raw)
        pnr_matches = PNR_NUMBER.findall(raw)
        # A 10 digit PNR also matches the 5 digit train pattern twice; drop it.
        if pnr_matches:
            train_matches = [t for t in train_matches if t not in pnr_matches]

        from_station, to_station = self._from_to(raw)

        best_intent = "general"
        best_score = 0
        matched: list[str] = []
        for intent, keywords in INTENT_KEYWORDS.items():
            hits = [kw for kw in keywords if kw in lowered]
            score = len(hits)
            if score > best_score:
                best_intent = intent
                best_score = score
                matched = hits

        # Entity-driven overrides: a bare train number with a status question is
        # live status, even if no keyword matched.
        station_codes = self._station_codes(raw)
        if pnr_matches:
            best_intent = "pnr"
            best_score = max(best_score, 3)
        elif TICKET_STATUS_PHRASE.search(raw) and not EMERGENCY_WORD.search(raw):
            # A ticket-status question is a PNR question even when the generic
            # word "status" also matched live_status (Tamil: டிக்கெட் நிலை).
            best_intent = "pnr"
            best_score = max(best_score, 2)
            matched = matched + ["ticket_status"]
        elif EMERGENCY_WORD.search(raw):
            # Safety outranks an ordinary explanation when the words describe an
            # incident. A live/PNR request is handled above.
            best_intent = "safety"
            best_score = max(best_score, 2)
            matched = matched + ["emergency"]
        elif THEFT_WORD.search(raw) and LOST_ITEM.search(raw):
            # A lost or stolen bag is a complaint, even when the word "train"
            # would otherwise win as train_info.
            best_intent = "complaint"
            best_score = max(best_score, 2)
            matched = matched + ["lost_item"]
        elif train_matches and best_intent == "general":
            best_intent = "train_info"
            best_score = max(best_score, 2)
        elif station_codes and best_intent == "general":
            # "Does NDLS have a waiting room?" names a station and no other
            # intent. Route it to the station tool instead of a generic answer.
            best_intent = "station_info"
            best_score = max(best_score, 2)

        if best_intent == "live_status" and not train_matches:
            # "Where is my train" still needs a number; the follow-up flow or a
            # clarification question handles it.
            pass

        confidence = min(0.95, 0.45 + 0.12 * best_score) if best_intent != "general" else 0.3
        requires_live = best_intent in {"live_status", "pnr"}

        return Intent(
            name=best_intent,
            language=language,
            confidence=round(confidence, 2),
            train_number=train_matches[0] if train_matches else None,
            pnr=pnr_matches[0] if pnr_matches else None,
            from_station=from_station,
            to_station=to_station,
            station_codes=station_codes,
            requires_live_data=requires_live,
            matched_keywords=matched,
        )

    @staticmethod
    def _from_to(text: str) -> tuple[Optional[str], Optional[str]]:
        match = FROM_TO.search(text)
        if match:
            return match.group(1).strip(), match.group(2).strip()
        match = HI_FROM_TO.search(text)
        if match:
            return match.group(1).strip(), match.group(2).strip()
        return None, None

    @staticmethod
    def _station_codes(text: str) -> list[str]:
        """Upper-case 2 to 5 letter words. The tool layer resolves them."""
        candidates = STATION_CODE.findall(text)
        stop_words = {"PNR", "RAC", "WL", "IRCTC", "AI", "OK", "FROM", "TO", "HELP"}
        return [code for code in candidates if code not in stop_words][:4]


_detector: Optional[IntentDetector] = None


def detect_intent(text: str) -> Intent:
    global _detector
    if _detector is None:
        _detector = IntentDetector()
    return _detector.detect(text)
