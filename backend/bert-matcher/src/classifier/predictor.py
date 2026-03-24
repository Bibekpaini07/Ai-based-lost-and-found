"""
src/classifier/predictor.py
Full inference pipeline: text → BERT → features → classifier → score
"""

import os
import json
import numpy as np
from typing import List, Dict, Union

from src.preprocessing.text_processor import clean_text
from src.embeddings.bert_embedder     import BertEmbedder
from src.classifier.match_classifier  import MatchClassifier
from src.classifier.feature_builder   import build_feature_vector

MODELS_DIR = 'models'


class Predictor:
    def __init__(self):
        self.embedder   = BertEmbedder()
        self.classifier = MatchClassifier()
        self.ready      = False

    def load(self):
        print('[Predictor] Loading models...')
        self.embedder.load()
        self.classifier.load(MODELS_DIR)
        self.ready = True
        print('[Predictor] Ready!\n')

    def score_pair(self, lost_text: str, found_text: str) -> Dict:
        """Score a single lost/found pair."""
        lost_clean  = clean_text(lost_text)
        found_clean = clean_text(found_text)

        emb1 = self.embedder.embed(lost_clean)
        emb2 = self.embedder.embed(found_clean)

        # Classifier score
        feature          = build_feature_vector(emb1, emb2)
        classifier_score = float(self.classifier.predict(feature))

        # Cosine similarity (both L2-normalized)
        cosine_score = float(np.dot(emb1, emb2))
        cosine_norm  = (max(-1.0, min(1.0, cosine_score)) + 1) / 2

        # Weighted blend
        final = min(1.0, max(0.0, classifier_score * 0.70 + cosine_norm * 0.30))

        return {
            'score':            round(final, 4),
            'classifier_score': round(classifier_score, 4),
            'cosine_score':     round(cosine_norm, 4),
            'is_match':         final >= 0.35,
            'is_strong':        final >= 0.65,
        }

    def find_matches(
        self,
        lost_text: str,
        found_items: List[Union[str, Dict]],
        top_k: int = 5,
        threshold: float = 0.30,
    ) -> List[Dict]:
        """Find top matching found items for a lost item."""
        if not self.ready:
            raise RuntimeError('Models not loaded. Call load() first.')

        results = []
        for item in found_items:
            text   = item if isinstance(item, str) else item.get('description', '')
            scores = self.score_pair(lost_text, text)
            if scores['score'] >= threshold:
                entry = {'description': text, **scores}
                if isinstance(item, dict):
                    entry.update({k: v for k, v in item.items() if k != 'description'})
                results.append(entry)

        return sorted(results, key=lambda x: x['score'], reverse=True)[:top_k]
