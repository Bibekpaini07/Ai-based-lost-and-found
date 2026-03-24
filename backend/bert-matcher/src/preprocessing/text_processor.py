"""
src/preprocessing/text_processor.py
Stronger text cleaning for question pairs.
"""

import re


def clean_text(text: str) -> str:
    if not text or not isinstance(text, str):
        return ''

    # Remove [math] LaTeX blocks entirely
    text = re.sub(r'\[math\].*?\[/math\]', '', text, flags=re.DOTALL)

    # Remove URLs
    text = re.sub(r'http\S+|www\S+', '', text)

    # Remove HTML tags
    text = re.sub(r'<[^>]+>', '', text)

    # Lowercase
    text = text.lower().strip()

    # Normalize quotes
    text = text.replace('"', '"').replace('"', '"').replace("'", "'").replace("'", "'")

    # Remove special characters but keep letters, digits, spaces, basic punctuation
    text = re.sub(r'[^\w\s\?\!\.\,\-\']', ' ', text)

    # Remove standalone single characters (noise)
    text = re.sub(r'\b\w\b', ' ', text)

    # Collapse multiple spaces
    text = re.sub(r'\s+', ' ', text).strip()

    # Minimum length check
    if len(text) < 3:
        return ''

    return text


def prepare_pair(text1: str, text2: str) -> dict:
    return {
        'text1': clean_text(text1),
        'text2': clean_text(text2),
    }