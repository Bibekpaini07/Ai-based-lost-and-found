"""
src/utils/data_loader.py
Supports ALL CSV formats:
  - "id","qid1","qid2","question1","question2","is_duplicate"  ← Quora format
  - lost_text / found_text / label
  - lost_item / found_item / label
  - question1 / question2 / is_duplicate (without id columns)
"""

import pandas as pd
from typing import Tuple


def load_dataset(csv_path: str = 'data/dataset.csv') -> pd.DataFrame:
    # Read CSV — handle both quoted and unquoted values
    df = pd.read_csv(csv_path, dtype=str)
    df = df.dropna()

    # Strip whitespace and quotes from all column names
    df.columns = [c.strip().strip('"').strip("'") for c in df.columns]

    # Strip whitespace and quotes from all values
    df = df.map(lambda x: x.strip().strip('"').strip("'") if isinstance(x, str) else x)

    cols = df.columns.tolist()

    # ── Auto-detect column names ───────────────────────────────
    if 'question1' in cols and 'question2' in cols:
        df = df.rename(columns={
            'question1':    'lost_item',
            'question2':    'found_item',
            'is_duplicate': 'label',
        })
    elif 'lost_text' in cols and 'found_text' in cols:
        df = df.rename(columns={
            'lost_text':  'lost_item',
            'found_text': 'found_item',
        })
    elif 'lost_item' in cols and 'found_item' in cols:
        pass
    elif 'text1' in cols and 'text2' in cols:
        df = df.rename(columns={'text1': 'lost_item', 'text2': 'found_item'})
    else:
        raise ValueError(
            f'Unknown CSV format.\n'
            f'  Found columns: {cols}\n'
            f'  Supported formats:\n'
            f'    Quora  : id, qid1, qid2, question1, question2, is_duplicate\n'
            f'    Custom : lost_text, found_text, label\n'
            f'    Old    : lost_item, found_item, label'
        )

    # Clean text columns
    df['lost_item']  = df['lost_item'].astype(str).str.strip()
    df['found_item'] = df['found_item'].astype(str).str.strip()

    # Convert label to int — handle "0", "1", 0, 1
    df['label'] = df['label'].astype(str).str.strip().str.strip('"').astype(int)

    # Remove empty rows
    df = df[(df['lost_item'].str.len() > 2) & (df['found_item'].str.len() > 2)]
    df = df[['lost_item', 'found_item', 'label']].reset_index(drop=True)

    pos = (df.label == 1).sum()
    neg = (df.label == 0).sum()
    print(f'  Loaded {len(df)} pairs')
    print(f'  Duplicates (1): {pos}  |  Not duplicate (0): {neg}')
    return df


def split_dataset(df: pd.DataFrame, train_ratio: float = 0.8,
                  max_samples: int = None) -> Tuple[pd.DataFrame, pd.DataFrame]:

    if max_samples and len(df) > max_samples:
        pos = df[df.label == 1].sample(
            n=min(max_samples // 2, (df.label == 1).sum()), random_state=42)
        neg = df[df.label == 0].sample(
            n=min(max_samples // 2, (df.label == 0).sum()), random_state=42)
        df  = pd.concat([pos, neg]).sample(frac=1, random_state=42).reset_index(drop=True)
        print(f'  Subsampled to {len(df)} pairs')

    pos = df[df.label == 1].sample(frac=1, random_state=42)
    neg = df[df.label == 0].sample(frac=1, random_state=42)

    def split(data):
        n = int(len(data) * train_ratio)
        return data.iloc[:n], data.iloc[n:]

    pos_tr, pos_v = split(pos)
    neg_tr, neg_v = split(neg)

    train = pd.concat([pos_tr, neg_tr]).sample(frac=1, random_state=42).reset_index(drop=True)
    val   = pd.concat([pos_v,  neg_v ]).sample(frac=1, random_state=42).reset_index(drop=True)

    print(f'  Train: {len(train)} | Val: {len(val)}')
    return train, val


def get_dataset_info(df: pd.DataFrame) -> dict:
    return {
        'total':         len(df),
        'duplicates':    int((df.label == 1).sum()),
        'not_duplicate': int((df.label == 0).sum()),
        'avg_len_q1':    round(df['lost_item'].str.len().mean(), 1),
        'avg_len_q2':    round(df['found_item'].str.len().mean(), 1),
    }