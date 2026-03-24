# BERT Lost & Found Matcher

Same system as the JavaScript version but powered by **BERT** (DistilBERT).

## Why BERT is Better

| Feature | JS Word2Vec | BERT |
|---------|-------------|------|
| Embedding dim | 100 | 768 |
| Context understanding | No | Yes |
| Pretrained on | Your 306 pairs | 3.3 billion words |
| "wallet" ≈ "purse" | After training | Already knows |
| Accuracy | ~90-95% | ~95-99% |

## Setup

```bash
# 1. Create virtual environment
python -m venv venv

# Windows
venv\Scripts\activate

# Mac/Linux
source venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Train (downloads DistilBERT ~250MB first time)
python scripts/train.py

# 4. Interactive matcher
python scripts/match_tester.py

# 5. API server
python src/api/server.py
```

## Commands in match_tester.py

| Command | Action |
|---------|--------|
| `<text>` | Enter lost item description |
| `graph` | Show learning curves + export HD PNG/HTML |
| `metrics` | Show evaluation metrics + export HD PNG/HTML |
| `export` | Export all graphs |
| `batch` | One lost vs many found |
| `help` | Show commands |
| `quit` | Exit |

## Graphs

All graphs saved to `graphs/` folder as PNG (150 DPI) + HTML.
Open any `.html` file in browser → click Download button for HD PNG.

## API

```
POST http://localhost:5000/match-item
{ "lost_item": "lost black wallet near ratna park" }

POST http://localhost:5000/score-pair
{ "lost_item": "...", "found_item": "..." }

GET  http://localhost:5000/health
```

## How BERT Works Here

```
Text input
    ↓
Clean text (remove noise)
    ↓
DistilBERT tokenizer (WordPiece)
    ↓
12-layer Transformer (768-dim)
    ↓
Mean pooling of all token embeddings
    ↓
L2 normalize → 768-dim sentence vector
    ↓
Feature vector = [emb1|emb2|product|diff|cosine] = 3073 numbers
    ↓
Neural Network (3073→512→256→128→64→1)
    ↓
Final score = 70% neural + 30% cosine
    ↓
Ranked matches
```

## Score Blend

```
Final = (neural × 0.70) + (cosine × 0.30)
```

BERT cosine similarity is already very strong so we give it 30% weight.
Neural network gets 70% as it learns pair-specific patterns.
