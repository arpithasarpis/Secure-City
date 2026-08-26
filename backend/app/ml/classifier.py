import re
from typing import Dict, Any, List
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline

from app.ml.dataset import TRAINING_DATA, CATEGORY_KEYWORDS

# Mapping from Category to full metadata including department, type, severity, police flag
CATEGORY_META = {
    # Law & Order → Police
    "Theft": {
        "complaint_type": "Law and Order", "department": "Police",
        "severity": "High", "police_involvement": True
    },
    "Robbery": {
        "complaint_type": "Law and Order", "department": "Police",
        "severity": "Critical", "police_involvement": True
    },
    "Harassment": {
        "complaint_type": "Law and Order", "department": "Police",
        "severity": "High", "police_involvement": True
    },
    "Accident": {
        "complaint_type": "Law and Order", "department": "Police",
        "severity": "High", "police_involvement": True
    },
    "Suspicious Activity": {
        "complaint_type": "Law and Order", "department": "Police",
        "severity": "Medium", "police_involvement": True
    },
    # Civic Issues → Panchayat
    "Street Light": {
        "complaint_type": "Civic", "department": "Panchayat",
        "severity": "Low", "police_involvement": False
    },
    "Water Supply": {
        "complaint_type": "Civic", "department": "Panchayat",
        "severity": "Medium", "police_involvement": False
    },
    "Drainage": {
        "complaint_type": "Civic", "department": "Panchayat",
        "severity": "Medium", "police_involvement": False
    },
    # Infrastructure → PWD
    "Road Damage": {
        "complaint_type": "Infrastructure", "department": "PWD",
        "severity": "High", "police_involvement": False
    },
    "Pothole": {
        "complaint_type": "Infrastructure", "department": "PWD",
        "severity": "Medium", "police_involvement": False
    },
    "Bridge Issue": {
        "complaint_type": "Infrastructure", "department": "PWD",
        "severity": "Critical", "police_involvement": False
    },
    "Flood/Waterlogging": {
        "complaint_type": "Infrastructure", "department": "PWD",
        "severity": "High", "police_involvement": False
    },
    "Infrastructure": {
        "complaint_type": "Infrastructure", "department": "PWD",
        "severity": "Medium", "police_involvement": False
    },
    # Municipal Services → Municipal
    "Garbage Collection": {
        "complaint_type": "Municipal Services", "department": "Municipal",
        "severity": "Low", "police_involvement": False
    },
    "Sewage": {
        "complaint_type": "Municipal Services", "department": "Municipal",
        "severity": "Medium", "police_involvement": False
    },
    "Park Maintenance": {
        "complaint_type": "Municipal Services", "department": "Municipal",
        "severity": "Low", "police_involvement": False
    },
    "Public Toilet": {
        "complaint_type": "Municipal Services", "department": "Municipal",
        "severity": "Low", "police_involvement": False
    },
    "Building Violation": {
        "complaint_type": "Municipal Services", "department": "Municipal",
        "severity": "Medium", "police_involvement": False
    },
    # Legacy Civic (Panchayat) ← kept for backward compat
    "Garbage": {
        "complaint_type": "Civic", "department": "Panchayat",
        "severity": "Low", "police_involvement": False
    },
    "Road Maintenance": {
        "complaint_type": "Infrastructure", "department": "PWD",
        "severity": "Medium", "police_involvement": False
    },
}

# Extended keyword lists for all 4 departments
EXTENDED_KEYWORDS: Dict[str, List[str]] = {
    # Police
    "Theft": ["stolen", "theft", "missing", "pickpocket", "robbed", "vehicle theft", "chain snatching"],
    "Robbery": ["robbery", "robbery at gunpoint", "mugging", "snatching", "armed robbery", "robbery attempt"],
    "Harassment": ["harassment", "molestation", "teasing", "stalking", "abused", "eve teasing", "assault"],
    "Accident": ["accident", "crash", "collision", "hit and run", "vehicle crash", "road accident"],
    "Suspicious Activity": ["suspicious", "suspicious person", "unusual activity", "suspicious vehicle", "spy", "unknown person"],
    # Panchayat
    "Street Light": ["street light", "lamp post", "light not working", "dark road", "streetlight", "lamp"],
    "Water Supply": ["water supply", "no water", "water shortage", "tap dry", "water pipe", "water issue"],
    "Drainage": ["drainage", "drain blocked", "flooded drain", "clogged drain", "water overflow"],
    "Garbage": ["garbage", "trash", "waste", "litter", "dump", "rubbish", "dirty road"],
    # PWD
    "Road Damage": ["road damage", "road broken", "damaged road", "road crack", "bad road"],
    "Pothole": ["pothole", "pit on road", "hole in road", "road hole", "crater"],
    "Bridge Issue": ["bridge", "bridge damage", "broken bridge", "bridge crack"],
    "Flood/Waterlogging": ["waterlogging", "flooding", "flood", "water stagnation", "inundated"],
    "Road Maintenance": ["road maintenance", "road repair", "road work", "road surface"],
    # Municipal
    "Garbage Collection": ["garbage collection", "waste pickup", "trash collection", "bin not emptied", "sanitation"],
    "Sewage": ["sewage", "sewer", "sewer overflow", "manhole", "sewage smell", "sewer blocked"],
    "Park Maintenance": ["park", "garden", "playground", "park bench", "park light", "park maintenance"],
    "Public Toilet": ["toilet", "public toilet", "washroom", "restroom", "urinal"],
    "Building Violation": ["illegal construction", "building violation", "encroachment", "unauthorized building", "illegal structure"],
}

# Severity keyword overrides (these bump severity up)
SEVERITY_KEYWORDS = {
    "Critical": ["fire", "explosion", "bomb", "death", "killed", "murder", "armed", "gun", "knife", "bridge collapse"],
    "High": ["robbery", "rape", "assault", "attack", "critical", "urgent", "emergency", "danger", "major accident"],
    "Medium": ["stolen", "broken", "damage", "pothole", "flood", "waterlogging", "harassment"],
    "Low": ["light", "garbage", "bin", "park", "toilet", "noise"],
}


class ComplaintClassifier:
    """
    Enhanced ML + Rule-based Complaint Classification Engine.
    Classifies complaint into category, department, complaint type, severity, and police-involvement.
    """

    def __init__(self):
        self.pipeline = Pipeline([
            ('tfidf', TfidfVectorizer(ngram_range=(1, 2), stop_words='english', lowercase=True)),
            ('clf', MultinomialNB(alpha=0.1))
        ])
        self._train()

    def _train(self):
        """Train classifier with curated complaint corpus, augmented for PWD and Municipal."""
        # Base training data
        texts = [item[0] for item in TRAINING_DATA]
        labels = [item[1] for item in TRAINING_DATA]

        # Augment with PWD and Municipal training examples
        augmented = [
            # PWD
            ("Huge pothole on NH road causing accidents", "Pothole"),
            ("Road badly damaged after rains, vehicles sinking", "Road Damage"),
            ("Bridge near village is cracked and dangerous", "Bridge Issue"),
            ("Waterlogging on main road after heavy rain", "Flood/Waterlogging"),
            ("Road surface broken and uneven on city bypass", "Road Damage"),
            ("Large pothole near hospital entrance causing accidents", "Pothole"),
            ("Road repair work pending for 3 months", "Road Maintenance"),
            ("Water stagnating on road near school", "Flood/Waterlogging"),
            # Municipal
            ("Garbage not collected for a week near apartments", "Garbage Collection"),
            ("Sewage pipe burst on main road, foul smell", "Sewage"),
            ("Park benches broken, children playing area damaged", "Park Maintenance"),
            ("Public toilet filthy, not cleaned for days", "Public Toilet"),
            ("Illegal construction happening next to my house", "Building Violation"),
            ("Manhole open on footpath, dangerous for pedestrians", "Sewage"),
            ("Trash overflowing from bins on market street", "Garbage Collection"),
            ("Garden lights not working in municipal park", "Park Maintenance"),
        ]
        for text, label in augmented:
            texts.append(text)
            labels.append(label)

        self.pipeline.fit(texts, labels)

    def extract_keywords(self, text: str) -> List[str]:
        """Extract matching domain keywords from input text."""
        text_lower = text.lower()
        matched = []
        for cat, keywords in EXTENDED_KEYWORDS.items():
            for kw in keywords:
                if re.search(r'\b' + re.escape(kw) + r'\b', text_lower):
                    if kw not in matched:
                        matched.append(kw)
        return matched

    def detect_severity(self, text: str, base_severity: str) -> str:
        """Override base severity based on critical/high/medium/low keywords in text."""
        text_lower = text.lower()
        for sev, keywords in SEVERITY_KEYWORDS.items():
            for kw in keywords:
                if re.search(r'\b' + re.escape(kw) + r'\b', text_lower):
                    # Only upgrade, never downgrade from base
                    sev_rank = {"Low": 0, "Medium": 1, "High": 2, "Critical": 3}
                    if sev_rank.get(sev, 0) > sev_rank.get(base_severity, 0):
                        return sev
        return base_severity

    def classify(self, text: str) -> Dict[str, Any]:
        """
        Classify a complaint description.

        Returns:
        {
            "department": "PWD",
            "category": "Pothole",
            "complaint_type": "Infrastructure",
            "severity": "High",
            "police_involvement": False,
            "confidence": 0.90,
            "matched_keywords": ["pothole"],
            "ai_summary": "..."
        }
        """
        if not text or not text.strip():
            return {
                "department": "Municipal",
                "category": "Garbage Collection",
                "complaint_type": "Municipal Services",
                "severity": "Low",
                "police_involvement": False,
                "confidence": 0.50,
                "matched_keywords": [],
                "ai_summary": "No description provided. Defaulted to Municipal department."
            }

        cleaned_text = text.strip()
        matched_keywords = self.extract_keywords(cleaned_text)

        # ML Model Probabilities
        probs = self.pipeline.predict_proba([cleaned_text])[0]
        classes = self.pipeline.classes_
        best_ml_idx = probs.argmax()
        best_ml_cat = classes[best_ml_idx]
        ml_confidence = float(probs[best_ml_idx])

        # Rule-Based Keyword Scoring
        keyword_scores: Dict[str, int] = {}
        for cat, keywords in EXTENDED_KEYWORDS.items():
            count = sum(1 for kw in matched_keywords if kw in keywords)
            if count > 0:
                keyword_scores[cat] = count

        # Hybrid decision
        if keyword_scores:
            top_rule_cat = max(keyword_scores, key=keyword_scores.get)
            if top_rule_cat == best_ml_cat:
                final_category = best_ml_cat
                confidence = min(0.98, max(0.92, ml_confidence + 0.15))
            else:
                if keyword_scores[top_rule_cat] >= 2 or ml_confidence < 0.60:
                    final_category = top_rule_cat
                    confidence = 0.90
                else:
                    final_category = best_ml_cat
                    confidence = max(0.75, ml_confidence)
        else:
            final_category = best_ml_cat
            confidence = max(0.65, round(ml_confidence, 2))

        meta = CATEGORY_META.get(final_category, {
            "complaint_type": "Civic",
            "department": "Panchayat",
            "severity": "Medium",
            "police_involvement": False
        })

        # Severity override based on text content
        final_severity = self.detect_severity(cleaned_text, meta["severity"])
        police_flag = meta["police_involvement"]

        # Generate structured AI summary
        dept = meta["department"]
        ctype = meta["complaint_type"]
        ai_summary = (
            f"Complaint Type: {ctype} | Category: {final_category} | "
            f"Department: {dept} | Severity: {final_severity} | "
            f"Police Involvement Required: {'Yes' if police_flag else 'No'} | "
            f"Confidence: {round(confidence * 100, 1)}% | "
            f"Keywords Detected: {', '.join(matched_keywords[:5]) if matched_keywords else 'None'}"
        )

        return {
            "department": dept,
            "category": final_category,
            "complaint_type": ctype,
            "severity": final_severity,
            "police_involvement": police_flag,
            "confidence": round(confidence, 2),
            "matched_keywords": matched_keywords,
            "ai_summary": ai_summary
        }


# Global singleton instance
classifier_engine = ComplaintClassifier()


def classify_complaint(text: str) -> Dict[str, Any]:
    """Convenience wrapper to classify complaint text."""
    return classifier_engine.classify(text)
