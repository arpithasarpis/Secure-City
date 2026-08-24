import re
from typing import Dict, Any, List, Tuple
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline

from app.ml.dataset import TRAINING_DATA, CATEGORY_KEYWORDS

# Mapping from Category to metadata
CATEGORY_META = {
    # Law & Order
    "Theft": {"complaint_type": "Law and Order", "department": "Police"},
    "Robbery": {"complaint_type": "Law and Order", "department": "Police"},
    "Harassment": {"complaint_type": "Law and Order", "department": "Police"},
    "Accident": {"complaint_type": "Law and Order", "department": "Police"},
    "Suspicious Activity": {"complaint_type": "Law and Order", "department": "Police"},
    # Civic Issues
    "Street Light": {"complaint_type": "Civic", "department": "Panchayat"},
    "Garbage": {"complaint_type": "Civic", "department": "Panchayat"},
    "Water Supply": {"complaint_type": "Civic", "department": "Panchayat"},
    "Road Maintenance": {"complaint_type": "Civic", "department": "Panchayat"},
    "Drainage": {"complaint_type": "Civic", "department": "Panchayat"},
}


class ComplaintClassifier:
    """
    Hybrid Machine Learning + Rule-Enhanced NLP Classification Engine.
    Uses TF-IDF + Multinomial Naive Bayes probabilistic model boosted by domain keyword matching.
    """

    def __init__(self):
        self.pipeline = Pipeline([
            ('tfidf', TfidfVectorizer(ngram_range=(1, 2), stop_words='english', lowercase=True)),
            ('clf', MultinomialNB(alpha=0.1))
        ])
        self._train()

    def _train(self):
        """Train classifier with curated civic and law-and-order complaint corpus."""
        texts = [item[0] for item in TRAINING_DATA]
        labels = [item[1] for item in TRAINING_DATA]
        self.pipeline.fit(texts, labels)

    def extract_keywords(self, text: str) -> List[str]:
        """Extract matching domain keywords found in the input text."""
        text_lower = text.lower()
        matched = []
        for cat, keywords in CATEGORY_KEYWORDS.items():
            for kw in keywords:
                if re.search(r'\b' + re.escape(kw) + r'\b', text_lower):
                    if kw not in matched:
                        matched.append(kw)
        return matched

    def classify(self, text: str) -> Dict[str, Any]:
        """
        Classify a complaint description into category, department, and complaint type with confidence.
        
        Example Output:
        {
            "department": "Panchayat",
            "category": "Street Light",
            "complaint_type": "Civic",
            "confidence": 0.95,
            "matched_keywords": ["street light", "working"]
        }
        """
        if not text or not text.strip():
            return {
                "department": "Panchayat",
                "category": "General Civic Issue",
                "complaint_type": "Civic",
                "confidence": 0.50,
                "matched_keywords": []
            }

        cleaned_text = text.strip()
        matched_keywords = self.extract_keywords(cleaned_text)

        # 1. ML Model Probabilities
        probs = self.pipeline.predict_proba([cleaned_text])[0]
        classes = self.pipeline.classes_
        
        best_ml_idx = probs.argmax()
        best_ml_cat = classes[best_ml_idx]
        ml_confidence = float(probs[best_ml_idx])

        # 2. Rule-Based Keyword Scoring
        keyword_scores: Dict[str, int] = {}
        for cat, keywords in CATEGORY_KEYWORDS.items():
            count = sum(1 for kw in matched_keywords if kw in keywords)
            if count > 0:
                keyword_scores[cat] = count

        # 3. Hybrid decision logic
        if keyword_scores:
            top_rule_cat = max(keyword_scores, key=keyword_scores.get)
            if top_rule_cat == best_ml_cat:
                # Both rule and ML agree -> high confidence
                final_category = best_ml_cat
                confidence = min(0.98, max(0.92, ml_confidence + 0.15))
            else:
                # Strong keyword match takes precedence if count >= 2
                if keyword_scores[top_rule_cat] >= 2 or ml_confidence < 0.60:
                    final_category = top_rule_cat
                    confidence = 0.90
                else:
                    final_category = best_ml_cat
                    confidence = max(0.75, ml_confidence)
        else:
            final_category = best_ml_cat
            confidence = max(0.65, round(ml_confidence, 2))

        # Retrieve metadata
        meta = CATEGORY_META.get(final_category, {"complaint_type": "Civic", "department": "Panchayat"})

        return {
            "department": meta["department"],
            "category": final_category,
            "complaint_type": meta["complaint_type"],
            "confidence": round(confidence, 2),
            "matched_keywords": matched_keywords
        }


# Global singleton instance
classifier_engine = ComplaintClassifier()


def classify_complaint(text: str) -> Dict[str, Any]:
    """Convenience wrapper to classify complaint text."""
    return classifier_engine.classify(text)
