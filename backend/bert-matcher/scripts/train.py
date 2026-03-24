"""
scripts/train.py
Full training pipeline with terminal graphs shown after training.
Run: python scripts/train.py
"""

import os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from colorama import init, Fore, Style
init(autoreset=True)

from src.utils.data_loader            import load_dataset, split_dataset
from src.preprocessing.text_processor import clean_text
from src.embeddings.bert_embedder     import BertEmbedder
from src.classifier.feature_builder   import build_feature_matrix
from src.classifier.match_classifier  import MatchClassifier
from src.utils.graph_exporter         import export_learning_graphs, export_metrics_graph

MODELS_DIR = 'models'
GRAPHS_DIR = 'graphs'

# ── Colors ────────────────────────────────────────────────────
B  = Style.BRIGHT
R  = Style.RESET_ALL
BL = Fore.BLUE
GR = Fore.GREEN
YL = Fore.YELLOW
CY = Fore.CYAN
MG = Fore.MAGENTA
RD = Fore.RED
WH = Fore.WHITE
DM = Style.DIM

def hdr(text, color=Fore.BLUE):
    w = 60
    print('\n' + color + B + '█'*w)
    pad = max(0,(w-len(text)-2)//2)
    print(color+B+'█'+' '*pad+Fore.WHITE+B+text+' '*(w-len(text)-pad-2)+color+B+'█')
    print(color+B+'█'*w+R+'\n')

def sec(text):
    print('\n' + BL+B+'═'*60)
    print(f'  {text}')
    print(BL+B+'═'*60+R)

def hr(char='─', color=Fore.WHITE):
    print(color+DM+'  '+char*56+R)

# ── Terminal learning curves ──────────────────────────────────
def show_learning_curves(history):
    hdr('LEARNING CURVES', Fore.CYAN)

    epochs    = history['epochs']
    tl        = history['train_loss']
    vl        = history['val_loss']
    ta        = history['train_acc']
    va        = history['val_acc']
    best_idx  = vl.index(min(vl))

    # ── Loss graph ────────────────────────────────────────────
    print(BL+B+'  ── Loss Curve (lower = better) ──'+R+'\n')

    H, W = 12, 55
    y_min = 0.0
    y_max = round(max(max(tl), max(vl)) + 0.1, 1)

    grid = [[' ']*W for _ in range(H)]

    def to_gx(i):  return int((i / (len(epochs)-1)) * (W-1)) if len(epochs)>1 else 0
    def to_gy(v):  return H-1 - int(((v-y_min)/(y_max-y_min+1e-9)) * (H-1))

    for i in range(len(epochs)):
        gx = to_gx(i); gy = to_gy(tl[i])
        if 0<=gy<H and 0<=gx<W: grid[gy][gx] = BL+B+'●'+R
        gx = to_gx(i); gy = to_gy(vl[i])
        if 0<=gy<H and 0<=gx<W: grid[gy][gx] = RD+B+'◆'+R
        if i > 0:
            for s in range(1, abs(to_gx(i)-to_gx(i-1))):
                ix = to_gx(i-1)+s; iy = to_gy(tl[i-1])+int((to_gy(tl[i])-to_gy(tl[i-1]))*s/max(1,abs(to_gx(i)-to_gx(i-1))))
                if 0<=iy<H and 0<=ix<W and grid[iy][ix]==' ': grid[iy][ix] = BL+DM+'·'+R
                iy2 = to_gy(vl[i-1])+int((to_gy(vl[i])-to_gy(vl[i-1]))*s/max(1,abs(to_gx(i)-to_gx(i-1))))
                if 0<=iy2<H and 0<=ix<W and grid[iy2][ix]==' ': grid[iy2][ix] = RD+DM+'·'+R

    for r in range(H):
        yval = y_max - r*(y_max-y_min)/(H-1)
        sys.stdout.write(f'  {WH+DM}{yval:.3f}{R} {WH+DM}|{R} ')
        for c in range(W): sys.stdout.write(grid[r][c])
        print()
    print('  '+' '*6+WH+DM+'└'+'─'*W+R)

    step = max(1, len(epochs)//6)
    label_row = '  '+' '*7
    for i,ep in enumerate(epochs):
        if i%step==0 or i==len(epochs)-1:
            label_row += WH+DM+str(ep).ljust(max(1,W//(len(epochs)//step+1)))+R
    print(label_row)
    print('  '+' '*7+WH+DM+'Epochs'+R)
    print('')
    print(f'  {BL+B}●─────{R}  Train Loss  (final: {BL+B}{tl[-1]:.4f}{R})')
    print(f'  {RD+B}◆─────{R}  Val Loss    (best:  {RD+B}{min(vl):.4f}{R}  @ epoch {epochs[best_idx]})')
    print('')

    # ── Accuracy graph ────────────────────────────────────────
    print(GR+B+'  ── Accuracy Curve (higher = better) ──'+R+'\n')

    y_min2 = max(0.0, min(min(ta),min(va)) - 0.05)
    y_max2 = 1.0
    grid2  = [[' ']*W for _ in range(H)]

    def to_gy2(v): return H-1 - int(((v-y_min2)/(y_max2-y_min2+1e-9)) * (H-1))

    for i in range(len(epochs)):
        gx = to_gx(i)
        gy = to_gy2(ta[i])
        if 0<=gy<H and 0<=gx<W: grid2[gy][gx] = GR+B+'●'+R
        gy = to_gy2(va[i])
        if 0<=gy<H and 0<=gx<W: grid2[gy][gx] = MG+B+'◆'+R
        if i > 0:
            for s in range(1, abs(to_gx(i)-to_gx(i-1))):
                ix = to_gx(i-1)+s
                iy = to_gy2(ta[i-1])+int((to_gy2(ta[i])-to_gy2(ta[i-1]))*s/max(1,abs(to_gx(i)-to_gx(i-1))))
                if 0<=iy<H and 0<=ix<W and grid2[iy][ix]==' ': grid2[iy][ix] = GR+DM+'·'+R
                iy2 = to_gy2(va[i-1])+int((to_gy2(va[i])-to_gy2(va[i-1]))*s/max(1,abs(to_gx(i)-to_gx(i-1))))
                if 0<=iy2<H and 0<=ix<W and grid2[iy2][ix]==' ': grid2[iy2][ix] = MG+DM+'·'+R

    for r in range(H):
        yval = y_max2 - r*(y_max2-y_min2)/(H-1)
        sys.stdout.write(f'  {WH+DM}{yval:.2f} {R} {WH+DM}|{R} ')
        for c in range(W): sys.stdout.write(grid2[r][c])
        print()
    print('  '+' '*6+WH+DM+'└'+'─'*W+R)
    print(label_row)
    print('  '+' '*7+WH+DM+'Epochs'+R)
    print('')
    print(f'  {GR+B}●─────{R}  Train Accuracy  (final: {GR+B}{ta[-1]*100:.1f}%{R})')
    print(f'  {MG+B}◆─────{R}  Val Accuracy    (best:  {MG+B}{max(va)*100:.1f}%{R})')
    print('')

    # ── History table ─────────────────────────────────────────
    print(CY+B+'  Training History:'+R+'\n')
    print(
        WH+DM+'  Epoch'.ljust(10)+R +
        BL+B+'Train Loss'.ljust(14)+R +
        RD+B+'Val Loss'.ljust(13)+R +
        GR+B+'Train Acc'.ljust(13)+R +
        MG+B+'Val Acc'.ljust(12)+R +
        WH+DM+'Gap'+R
    )
    hr()
    best_vl = min(vl)
    for i, ep in enumerate(epochs):
        gap   = ta[i] - va[i]
        gc    = GR if gap < 0.05 else YL if gap < 0.10 else RD
        best  = YL+B+'  <-- BEST'+R if vl[i] == best_vl else ''
        print(
            WH+DM+f'  {str(ep).ljust(9)}'+R +
            BL+f'{tl[i]:.4f}'.ljust(14)+R +
            RD+f'{vl[i]:.4f}'.ljust(13)+R +
            GR+f'{ta[i]*100:.1f}%'.ljust(13)+R +
            MG+f'{va[i]*100:.1f}%'.ljust(12)+R +
            gc+f'{gap*100:.1f}%'+R + best
        )
    print('')

# ── Terminal evaluation metrics ───────────────────────────────
def show_metrics(metrics):
    hdr('EVALUATION METRICS', Fore.GREEN)

    pairs = [
        ('Accuracy',    metrics['accuracy'],    Fore.BLUE),
        ('Precision',   metrics['precision'],   Fore.GREEN),
        ('Recall',      metrics['recall'],      Fore.YELLOW),
        ('F1 Score',    metrics['f1'],          Fore.MAGENTA),
        ('Specificity', metrics['specificity'], Fore.CYAN),
    ]

    for name, val, clr in pairs:
        pct    = val * 100
        filled = round(val * 40)
        bar    = clr+B+'█'*filled + DM+Fore.WHITE+'░'*(40-filled)+R
        grade  = GR+'A+'+R if val>=0.95 else GR+'A'+R if val>=0.90 else YL+'B+'+R if val>=0.85 else YL+'B'+R if val>=0.80 else RD+'C'+R
        print(f'  {clr+B}{name.ljust(13)}{R} {bar}  {clr+B}{pct:5.1f}%{R}  {grade}')

    print('')

    # Confusion matrix
    tp,tn,fp,fn = metrics['tp'],metrics['tn'],metrics['fp'],metrics['fn']
    print(WH+B+'  Confusion Matrix:'+R+'\n')
    print(WH+DM+'                    Predicted MATCH    Predicted NO MATCH')
    print(WH+DM+'                 ┌──────────────────┬───────────────────┐')
    print(WH+DM+'  Actual MATCH   │'+GR+B+f'   TP = {tp:<11}'+R+WH+DM+'│'+RD+B+f'   FN = {fn:<11}'+R+WH+DM+'│')
    print(WH+DM+'                 ├──────────────────┼───────────────────┤')
    print(WH+DM+'  Actual NOMATCH │'+RD+B+f'   FP = {fp:<11}'+R+WH+DM+'│'+GR+B+f'   TN = {tn:<11}'+R+WH+DM+'│')
    print(WH+DM+'                 └──────────────────┴───────────────────┘'+R)
    print('')
    print(f'  {GR+B}Correct: {tp+tn}{R}  {RD+B}Wrong: {fp+fn}{R}  {WH+DM}Total: {tp+tn+fp+fn}{R}')
    print('')

    # Bar chart
    print(WH+B+'  Metrics Overview:'+R+'\n')
    for name, val, clr in pairs:
        filled = round(val*35)
        bar    = clr+B+'█'*filled+DM+Fore.WHITE+'░'*(35-filled)+R
        print(f'  {clr+B}{name.ljust(13)}{R} {bar}  {clr+B}{val*100:.1f}%{R}')
    print('')

    # Grade
    avg   = (metrics['accuracy']+metrics['precision']+metrics['recall']+metrics['f1'])/4
    grade = GR+B+'A+  EXCELLENT'+R if avg>=0.95 else GR+B+'A   VERY GOOD'+R if avg>=0.90 else YL+B+'B+  GOOD'+R if avg>=0.85 else YL+B+'B   ACCEPTABLE'+R if avg>=0.80 else RD+B+'C   NEEDS MORE DATA'+R
    print(f'  Overall Grade:  {grade}')
    print('')


def main():
    os.makedirs(MODELS_DIR, exist_ok=True)
    os.makedirs(GRAPHS_DIR, exist_ok=True)

    hdr('BERT MATCHER — TRAINING', Fore.BLUE)

    # ── Step 1: Load data ─────────────────────────────────────
    sec('STEP 1 / 5   Loading Dataset')
    df = load_dataset('data/dataset.csv')
    train_df, val_df = split_dataset(df, 0.8)

    # ── Step 2: Load BERT ─────────────────────────────────────
    sec('STEP 2 / 5   Loading BERT Model')
    embedder = BertEmbedder()
    embedder.load()

    # ── Step 3: Generate embeddings ───────────────────────────
    sec('STEP 3 / 5   Generating BERT Embeddings')

    def get_embeddings(dataframe):
        t1s = [clean_text(t) for t in dataframe['lost_item'].tolist()]
        t2s = [clean_text(t) for t in dataframe['found_item'].tolist()]
        print(f'  Embedding {len(t1s)} text1...')
        e1 = embedder.embed_batch(t1s)
        print(f'  Embedding {len(t2s)} text2...')
        e2 = embedder.embed_batch(t2s)
        y  = dataframe['label'].values.astype(np.float32)
        return e1, e2, y

    print('\n  Training set:')
    tr_e1, tr_e2, tr_y = get_embeddings(train_df)
    print('\n  Validation set:')
    vl_e1, vl_e2, vl_y = get_embeddings(val_df)

    # ── Step 4: Build features ────────────────────────────────
    sec('STEP 4 / 5   Building Feature Vectors')
    X_train = build_feature_matrix(tr_e1, tr_e2)
    X_val   = build_feature_matrix(vl_e1, vl_e2)
    print(f'  Feature size : {X_train.shape[1]}')
    print(f'  Train matrix : {X_train.shape}')
    print(f'  Val matrix   : {X_val.shape}')

    # ── Step 5: Train ─────────────────────────────────────────
    sec('STEP 5 / 5   Training Neural Classifier')
    clf     = MatchClassifier()
    history = clf.train(X_train, tr_y, X_val, vl_y,
                        epochs=40, lr=2e-4, batch_size=64, patience=6)
    clf.save(MODELS_DIR)

    # ── Evaluate ──────────────────────────────────────────────
    all_X   = np.vstack([X_train, X_val])
    all_y   = np.concatenate([tr_y, vl_y])
    metrics = clf.evaluate(all_X, all_y)
    with open(os.path.join(MODELS_DIR, 'metrics.json'), 'w', encoding='utf-8') as f:
        json.dump(metrics, f)

    # ══════════════════════════════════════════════════════════
    # SHOW LEARNING GRAPHS IN TERMINAL
    # ══════════════════════════════════════════════════════════
    show_learning_curves(history)

    # ══════════════════════════════════════════════════════════
    # SHOW EVALUATION METRICS IN TERMINAL
    # ══════════════════════════════════════════════════════════
    show_metrics(metrics)

    # ── Export HD graphs ──────────────────────────────────────
    sec('EXPORTING HD GRAPHS')
    print('\n  1. Learning curves...')
    try:
        r = export_learning_graphs(history, GRAPHS_DIR)
        print(f'  {GR}PNG  -> {r["png"]}{R}')
        print(f'  {GR}HTML -> {r["html"]}{R}')
    except Exception as e:
        print(f'  {YL}Warning: {e}{R}')

    print('\n  2. Evaluation metrics...')
    try:
        r = export_metrics_graph(metrics, GRAPHS_DIR)
        print(f'  {GR}PNG  -> {r["png"]}{R}')
        print(f'  {GR}HTML -> {r["html"]}{R}')
    except Exception as e:
        print(f'  {YL}Warning: {e}{R}')

    print(f'\n  {GR+B}Graphs saved to: {GRAPHS_DIR}/{R}')
    print(f'  {WH+DM}Open any .html file in your browser to view in HD.{R}')
    print(f'\n  {CY+B}Next: python scripts/match_tester.py{R}\n')


if __name__ == '__main__':
    main()