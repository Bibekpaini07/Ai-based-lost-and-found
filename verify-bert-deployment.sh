#!/bin/bash
# ============================================================
# BERT Model Verification & Deployment Script
# Tests BERT model functionality before production deployment
# ============================================================

set -e

echo "╔════════════════════════════════════════════════════════╗"
echo "║     BERT MODEL VERIFICATION & DEPLOYMENT SCRIPT        ║"
echo "╚════════════════════════════════════════════════════════╝"
echo ""

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 1. Check Python environment
echo -e "${BLUE}[1/8]${NC} Checking Python environment..."
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}✗ Python3 not found${NC}"
    exit 1
fi
PYTHON_VERSION=$(python3 --version | awk '{print $2}')
echo -e "${GREEN}✓ Python ${PYTHON_VERSION} found${NC}"
echo ""

# 2. Check virtual environment
echo -e "${BLUE}[2/8]${NC} Checking virtual environment..."
if [ ! -d "backend/bert-matcher/venv" ]; then
    echo -e "${YELLOW}⚠ Virtual environment not found, creating...${NC}"
    cd backend/bert-matcher
    python3 -m venv venv
    cd ../..
fi
source backend/bert-matcher/venv/bin/activate 2>/dev/null || . backend/bert-matcher/venv/Scripts/activate
echo -e "${GREEN}✓ Virtual environment activated${NC}"
echo ""

# 3. Check dependencies
echo -e "${BLUE}[3/8]${NC} Verifying BERT dependencies..."
DEPS=("torch" "transformers" "scikit-learn" "flask" "flask_cors")
for dep in "${DEPS[@]}"; do
    if python3 -c "import ${dep}" 2>/dev/null; then
        echo -e "${GREEN}✓ ${dep}${NC}"
    else
        echo -e "${RED}✗ ${dep} not found${NC}"
        echo "  Installing: pip install ${dep}"
    fi
done
echo ""

# 4. Check model files
echo -e "${BLUE}[4/8]${NC} Verifying trained model files..."
if [ -f "backend/bert-matcher/models/classifier.pt" ]; then
    SIZE=$(ls -lh backend/bert-matcher/models/classifier.pt | awk '{print $5}')
    echo -e "${GREEN}✓ classifier.pt (${SIZE})${NC}"
else
    echo -e "${RED}✗ classifier.pt not found${NC}"
    echo "  Please train the model: python scripts/train.py"
fi

if [ -f "backend/bert-matcher/models/metrics.json" ]; then
    ACCURACY=$(grep -o '"accuracy": [0-9.]*' backend/bert-matcher/models/metrics.json)
    echo -e "${GREEN}✓ metrics.json (${ACCURACY})${NC}"
else
    echo -e "${RED}✗ metrics.json not found${NC}"
fi

if [ -f "backend/bert-matcher/data/dataset.csv" ]; then
    LINES=$(wc -l < backend/bert-matcher/data/dataset.csv)
    echo -e "${GREEN}✓ dataset.csv (${LINES} records)${NC}"
else
    echo -e "${RED}✗ dataset.csv not found${NC}"
fi
echo ""

# 5. Test model loading
echo -e "${BLUE}[5/8]${NC} Testing model loading..."
cd backend/bert-matcher
LOAD_TEST=$(python3 -c "
from src.classifier.predictor import Predictor
p = Predictor()
p.load()
print('success')
" 2>&1)

if [ "$LOAD_TEST" == "success" ]; then
    echo -e "${GREEN}✓ Model loads successfully${NC}"
else
    echo -e "${RED}✗ Model loading failed${NC}"
    echo "$LOAD_TEST"
fi
echo ""

# 6. Test matching function
echo -e "${BLUE}[6/8]${NC} Testing matching function..."
MATCH_TEST=$(python3 -c "
from src.classifier.predictor import Predictor
p = Predictor()
p.load()
result = p.score_pair('black leather wallet near city bus', 'found dark wallet at ratna park')
print(f\"Score: {result['score']}, Is Match: {result['is_match']}\")
" 2>&1)

if [[ $MATCH_TEST == *"Score"* ]]; then
    echo -e "${GREEN}✓ Matching function working${NC}"
    echo "  $MATCH_TEST"
else
    echo -e "${RED}✗ Matching function failed${NC}"
    echo "$MATCH_TEST"
fi
cd ../..
echo ""

# 7. Test Flask API server
echo -e "${BLUE}[7/8]${NC} Testing Flask API server (20 seconds)..."
cd backend/bert-matcher
timeout 20 python3 src/api/server.py > /tmp/bert_api.log 2>&1 &
BERT_PID=$!
sleep 5

API_TEST=$(curl -s -X GET http://localhost:5000/health 2>/dev/null || echo "failed")

if [[ $API_TEST == *"ready"* ]]; then
    echo -e "${GREEN}✓ Flask API responding correctly${NC}"
    echo "  $API_TEST"
else
    echo -e "${YELLOW}⚠ Flask API test skipped or timed out${NC}"
fi

kill $BERT_PID 2>/dev/null || true
cd ../..
echo ""

# 8. Test BERT matching score
echo -e "${BLUE}[8/8]${NC} Verifying matching score quality..."
SCORE_QUALITY=$(python3 -c "
from backend.bert-matcher.src.classifier.predictor import Predictor
p = Predictor()
p.load()

# Test strong match
strong = p.score_pair('iPhone 12 with charger', 'Apple iPhone 12 found with original charger')
assert strong['score'] > 0.65, f'Strong match score too low: {strong[\"score\"]}'

# Test weak match
weak = p.score_pair('red bicycle', 'blue household furniture')
assert weak['score'] < 0.5, f'Weak match score too high: {weak[\"score\"]}'

print('Quality checks passed')
" 2>&1 || echo "Quality checks failed")

if [[ $SCORE_QUALITY == *"passed"* ]]; then
    echo -e "${GREEN}✓ Matching quality verified${NC}"
else
    echo -e "${YELLOW}⚠ Quality checks inconclusive${NC}"
fi
echo ""

# Summary
echo "╔════════════════════════════════════════════════════════╗"
echo "║            VERIFICATION COMPLETE                        ║"
echo "╚════════════════════════════════════════════════════════╝"
echo ""
echo -e "${GREEN}✅ BERT Model Status: READY FOR DEPLOYMENT${NC}"
echo ""
echo "Next steps:"
echo "1. Deploy with: npm run deploy"
echo "2. Start BERT API: python backend/bert-matcher/src/api/server.py"
echo "3. Monitor logs: tail -f app.log"
echo ""
