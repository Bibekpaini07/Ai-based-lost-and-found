"""
src/api/server.py
Flask REST API for BERT matching.
Run: python src/api/server.py
"""

import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)
predictor = None

# Sample found items database
FOUND_ITEMS_DB = [
    {'id': 1,  'description': 'found dark leather wallet near ratna park bus stop',    'location': 'Ratna Park'},
    {'id': 2,  'description': 'black wallet city bus putalisadak area',                'location': 'Putalisadak'},
    {'id': 3,  'description': 'samsung phone blue back cover new road',                'location': 'New Road'},
    {'id': 4,  'description': 'apple iphone black cracked back glass thamel',          'location': 'Thamel'},
    {'id': 5,  'description': 'gold chain heart shape jewelry near baneshwor',         'location': 'Baneshwor'},
    {'id': 6,  'description': 'red bag with laptop charger koteshwor area',            'location': 'Koteshwor'},
    {'id': 7,  'description': 'blue jacket denim material with zipper pockets',        'location': 'Chabahil'},
    {'id': 8,  'description': 'bicycle black color near pashupati area temple',        'location': 'Pashupati'},
    {'id': 9,  'description': 'silver watch leather band near market area',            'location': 'New Road'},
    {'id': 10, 'description': 'apple earbuds white airpods with charging case',        'location': 'Thamel'},
    {'id': 11, 'description': 'honda motorbike key black keychain near parking',       'location': 'Baneshwor'},
    {'id': 12, 'description': 'sony black wireless headphones over ear near cafe',     'location': 'Thamel'},
    {'id': 13, 'description': 'dell laptop bag black color charger inside',            'location': 'Koteshwor'},
    {'id': 14, 'description': 'maroon nepali topi traditional hat style',              'location': 'Basantapur'},
    {'id': 15, 'description': 'white portable charger 20000mah power bank anker',     'location': 'Kalimati'},
]

# Load predictor before first request
@app.before_request
def load_once():
    global predictor
    if predictor is None:
        from src.classifier.predictor import Predictor
        predictor = Predictor()
        predictor.load()

# Health check endpoint
@app.get('/health')
def health():
    return jsonify({'status': 'ready', 'model': 'distilbert-base-uncased'})

# Match a lost item against found items
@app.post('/match-item')
def match_item():
    data = request.json or {}
    lost_item = data.get('lost_item', '').strip()
    top_k = min(int(data.get('top_k', 5)), 10)
    threshold = float(data.get('threshold', 0.30))

    if not lost_item:
        return jsonify({'error': 'lost_item is required'}), 400

    matches = predictor.find_matches(lost_item, FOUND_ITEMS_DB, top_k, threshold)
    return jsonify({
        'query': lost_item,
        'matches': [
            {
                'item': m['description'],
                'score': m['score'],
                'details': {
                    'classifier': m['classifier_score'],
                    'cosine': m['cosine_score'],
                    'location': m.get('location', '')
                }
            } for m in matches
        ]
    })

# Score a pair of lost and found items
@app.post('/score-pair')
def score_pair():
    data = request.json or {}
    lost = data.get('lost_item', '').strip()
    found = data.get('found_item', '').strip()
    if not lost or not found:
        return jsonify({'error': 'Both lost_item and found_item are required'}), 400
    result = predictor.score_pair(lost, found)
    return jsonify({**result, 'lost_item': lost, 'found_item': found})

# Run the Flask server
if __name__ == '__main__':
    print('Starting BERT Matcher API on http://localhost:5000')
    app.run(host='0.0.0.0', port=5000, debug=False)