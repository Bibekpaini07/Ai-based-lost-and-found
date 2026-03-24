"""
src/embeddings/bert_embedder.py
──────────────────────────────────────────────────────────────────
Uses a pretrained BERT model (bert-base-uncased) from HuggingFace
to generate 768-dimensional sentence embeddings.

How BERT works here:
  1. Tokenize text using BERT WordPiece tokenizer
  2. Run through 12-layer transformer
  3. Take [CLS] token output as sentence embedding (768 numbers)
  4. L2-normalize for cosine similarity

This replaces Word2Vec + TF-IDF from the previous system.
BERT understands context — "black wallet" and "dark purse"
will have similar embeddings because BERT read millions of texts.
"""

import torch
import numpy as np
from transformers import AutoTokenizer, AutoModel
from typing import List, Union

# Use distilbert-base-uncased by default:
# - Smaller (66M params vs 110M for bert-base)
# - 40% faster, 60% smaller
# - 97% of BERT accuracy
# - Works on normal laptop CPU
DEFAULT_MODEL = 'distilbert-base-uncased'


class BertEmbedder:
    def __init__(self, model_name: str = DEFAULT_MODEL, device: str = None):
        """
        Initialize BERT embedder.
        model_name: HuggingFace model ID
        device: 'cpu', 'cuda', or None (auto-detect)
        """
        self.model_name = model_name
        self.device     = device or ('cuda' if torch.cuda.is_available() else 'cpu')
        self.tokenizer  = None
        self.model      = None
        self.dim        = 768  # DistilBERT hidden size

    def load(self):
        """Download and load the BERT model."""
        print(f'  [BERT] Loading {self.model_name} on {self.device}...')
        self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
        self.model     = AutoModel.from_pretrained(self.model_name)
        self.model.to(self.device)
        self.model.eval()
        print(f'  [BERT] Model loaded. Embedding dim: {self.dim}')

    def embed(self, text: str) -> np.ndarray:
        """
        Generate a 768-dim embedding for a single text.
        Uses mean pooling of all token embeddings (better than just [CLS]).
        """
        if not text or not text.strip():
            return np.zeros(self.dim, dtype=np.float32)

        with torch.no_grad():
            inputs = self.tokenizer(
                text,
                return_tensors='pt',
                truncation=True,
                max_length=128,
                padding=True,
            ).to(self.device)

            outputs      = self.model(**inputs)
            hidden_states = outputs.last_hidden_state  # [1, seq_len, 768]
            attention_mask = inputs['attention_mask']   # [1, seq_len]

            # Mean pooling — average over all non-padding tokens
            mask_expanded = attention_mask.unsqueeze(-1).float()
            sum_hidden    = (hidden_states * mask_expanded).sum(dim=1)
            sum_mask      = mask_expanded.sum(dim=1).clamp(min=1e-9)
            mean_pooled   = sum_hidden / sum_mask        # [1, 768]

            embedding = mean_pooled.squeeze(0).cpu().numpy()

        # L2 normalize
        norm = np.linalg.norm(embedding) + 1e-8
        return (embedding / norm).astype(np.float32)

    def embed_batch(self, texts: List[str], batch_size: int = 32) -> np.ndarray:
        """
        Generate embeddings for a list of texts.
        Returns array of shape [N, 768].
        """
        all_embeddings = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            with torch.no_grad():
                inputs = self.tokenizer(
                    batch,
                    return_tensors='pt',
                    truncation=True,
                    max_length=128,
                    padding=True,
                ).to(self.device)

                outputs       = self.model(**inputs)
                hidden_states  = outputs.last_hidden_state
                attention_mask = inputs['attention_mask']

                mask_expanded = attention_mask.unsqueeze(-1).float()
                sum_hidden    = (hidden_states * mask_expanded).sum(dim=1)
                sum_mask      = mask_expanded.sum(dim=1).clamp(min=1e-9)
                mean_pooled   = (sum_hidden / sum_mask).cpu().numpy()

            # Normalize each embedding
            norms = np.linalg.norm(mean_pooled, axis=1, keepdims=True) + 1e-8
            all_embeddings.append(mean_pooled / norms)

        return np.vstack(all_embeddings)

    def cosine_similarity(self, emb1: np.ndarray, emb2: np.ndarray) -> float:
        """Cosine similarity between two L2-normalized embeddings."""
        return float(np.dot(emb1, emb2))
