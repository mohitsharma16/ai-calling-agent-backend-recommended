import re
from typing import Dict, List, Optional, Tuple
import logging
from sqlalchemy.future import select

from app.db import AsyncSessionLocal
from app.models import FAQ
from app.config import settings

logger = logging.getLogger(__name__)


class NLUService:
    def __init__(self):
        # Enhanced intent keywords with synonyms and variations
        self.intent_patterns = {
            "admission": {
                "keywords": ["admission", "apply", "application", "enroll", "enrollment", "join", "entry", "entrance"],
                "hindi_keywords": ["pravesh", "dakhila", "avedan", "admission", "bharti"],
                "confidence_threshold": 0.65,
            },
            "fees": {
                "keywords": ["fee", "fees", "tuition", "cost", "price", "charges", "payment", "money", "amount"],
                "hindi_keywords": ["fees", "shulk", "paise", "rupaye", "kharch"],
                "confidence_threshold": 0.65,
            },
            "timings": {
                "keywords": ["time", "timings", "hours", "schedule", "when", "open", "close", "timing"],
                "hindi_keywords": ["samay", "time", "ghante", "kab", "khula", "band"],
                "confidence_threshold": 0.7,
            },
            "location": {
                "keywords": ["where", "location", "address", "place", "campus", "building", "directions", "map"],
                "hindi_keywords": ["kahan", "jagah", "pata", "sthan", "campus", "imarat"],
                "confidence_threshold": 0.7,
            },
            "courses": {
                "keywords": ["course", "courses", "program", "programs", "degree", "diploma", "study", "subjects"],
                "hindi_keywords": ["course", "pathyakram", "vishay", "degree", "padhai"],
                "confidence_threshold": 0.65,
            },
            "facilities": {
                "keywords": ["facilities", "facility", "library", "lab", "laboratory", "hostel", "canteen", "sports"],
                "hindi_keywords": ["suvidha", "pustakalay", "lab", "hostel", "khel"],
                "confidence_threshold": 0.65,
            },
            "faculty": {
                "keywords": ["teacher", "teachers", "faculty", "professor", "staff", "instructor"],
                "hindi_keywords": ["shikshak", "professor", "adhyapak", "faculty"],
                "confidence_threshold": 0.65,
            },
            "results": {
                "keywords": ["result", "results", "marks", "grades", "exam", "examination", "score"],
                "hindi_keywords": ["parinam", "result", "number", "ank", "pariksha"],
                "confidence_threshold": 0.7,
            },
            "contact": {
                "keywords": ["contact", "phone", "email", "call", "reach", "connect", "talk"],
                "hindi_keywords": ["sampark", "phone", "baat", "milna"],
                "confidence_threshold": 0.7,
            },
            "complaint": {
                "keywords": ["complaint", "problem", "issue", "trouble", "help", "support"],
                "hindi_keywords": ["shikayat", "samasya", "pareshani", "madad"],
                "confidence_threshold": 0.6,
            },
        }

        self.greeting_patterns = [
            r"\b(hi|hello|hey|good morning|good afternoon|good evening|namaste|namaskar)\b",
        ]

        self.question_patterns = [
            r"\b(what|when|where|how|why|can|could|would|will|is|are)\b",
        ]

    async def predict_intent(self, text: str, language_code: str = "en-US") -> Dict:
        """Predict intent from user text"""
        try:
            text_lower = text.lower().strip()

            if self._is_greeting(text_lower):
                greeting_response = await self._get_greeting_response(language_code)
                return {
                    "intent": "greeting",
                    "confidence": 0.9,
                    "answer": greeting_response,
                    "should_transfer": False,
                    "language_detected": language_code,
                    "raw_response": {"type": "greeting"},
                }

            best_intent, confidence = await self._find_best_intent(text_lower, language_code)

            if confidence >= 0.5:
                answer = await self._get_faq_answer(best_intent, language_code)
                if answer:
                    return {
                        "intent": best_intent,
                        "confidence": confidence,
                        "answer": answer,
                        "should_transfer": False,
                        "language_detected": language_code,
                        "raw_response": {"matched_keywords": self._get_matched_keywords(text_lower, best_intent)},
                    }

            return {
                "intent": "unknown",
                "confidence": 0.0,
                "answer": await self._get_transfer_message(language_code),
                "should_transfer": True,
                "transfer_reason": "Could not understand the query",
                "language_detected": language_code,
                "raw_response": {"original_text": text},
            }

        except Exception as e:
            logger.error(f"Error in NLU prediction: {str(e)}")
            return {
                "intent": "error",
                "confidence": 0.0,
                "answer": "I'm sorry, I encountered an error. Please try again.",
                "should_transfer": True,
                "transfer_reason": "System error",
                "language_detected": language_code,
                "raw_response": {"error": str(e)},
            }

    async def _find_best_intent(self, text: str, language_code: str) -> Tuple[str, float]:
        """Find the best matching intent"""
        best_intent = "unknown"
        best_score = 0.0

        for intent, config in self.intent_patterns.items():
            score = self._calculate_intent_score(text, config, language_code)
            if score > best_score and score >= config["confidence_threshold"]:
                best_score = score
                best_intent = intent

        return best_intent, best_score

    def _calculate_intent_score(self, text: str, config: Dict, language_code: str) -> float:
        """Calculate intent matching score without mutating keyword dictionaries"""
        keywords = list(config["keywords"])  # copy to avoid mutation across calls

        if language_code.startswith("hi") and "hindi_keywords" in config:
            keywords.extend(config["hindi_keywords"])

        matched_keywords = [keyword for keyword in keywords if keyword.lower() in text]
        matches = len(set(matched_keywords))
        if matches == 0:
            return 0.0

        # 1 strong keyword should still classify; more matches raise confidence.
        if matches == 1:
            base_score = 0.7
        elif matches == 2:
            base_score = 0.82
        else:
            base_score = 0.9

        question_boost = 0.1 if self._has_question_pattern(text) else 0
        return min(base_score + question_boost, 1.0)

    def _get_matched_keywords(self, text: str, intent: str) -> List[str]:
        """Get keywords that matched for the intent"""
        if intent not in self.intent_patterns:
            return []

        config = self.intent_patterns[intent]
        keywords = list(config["keywords"]) + list(config.get("hindi_keywords", []))

        matched = []
        for keyword in keywords:
            if keyword.lower() in text:
                matched.append(keyword)

        return matched

    def _is_greeting(self, text: str) -> bool:
        for pattern in self.greeting_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        return False

    def _has_question_pattern(self, text: str) -> bool:
        for pattern in self.question_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        return False

    async def _get_faq_answer(self, intent: str, language_code: str = "en-US") -> Optional[str]:
        """Get FAQ answer from database"""
        try:
            lang = language_code.split("-")[0]

            async with AsyncSessionLocal() as session:
                query = select(FAQ).where(FAQ.intent == intent, FAQ.language == lang, FAQ.is_active == True)
                result = await session.execute(query)
                faq = result.scalars().first()

                if not faq and lang != "en":
                    query = select(FAQ).where(FAQ.intent == intent, FAQ.language == "en", FAQ.is_active == True)
                    result = await session.execute(query)
                    faq = result.scalars().first()

                return faq.answer if faq else None

        except Exception as e:
            logger.error(f"Error fetching FAQ answer: {str(e)}")
            return None

    async def _get_greeting_response(self, language_code: str = "en-US") -> str:
        greetings = {
            "en": f"Hello! Welcome to {settings.COLLEGE_NAME}. How can I help you today?",
            "hi": f"Namaste! {settings.COLLEGE_NAME} mein aapka swagat hai. Main aapki kaise madad kar sakta hoon?",
            "mr": f"Namaskar! {settings.COLLEGE_NAME} madhye aaple swagat aahe. Mi tumchi kashi madat karu shakto?",
        }

        lang = language_code.split("-")[0]
        return greetings.get(lang, greetings["en"])

    async def _get_transfer_message(self, language_code: str = "en-US") -> str:
        messages = {
            "en": "I apologize, but I couldn't understand your query completely. Let me connect you with our staff who can better assist you.",
            "hi": "Mujhe maaf kijiye, main aapki baat poori tarah samajh nahi paaya. Main aapko hamare staff se jodta hoon.",
            "mr": "Maaf kara, mala tumcha prashna purnapane samajla nahi. Mi tumhala aamchya staff shi connect karto.",
        }

        lang = language_code.split("-")[0]
        return messages.get(lang, messages["en"])


# Initialize NLU service
nlu_service = NLUService()
