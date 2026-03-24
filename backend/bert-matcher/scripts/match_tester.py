"""
scripts/match_tester.py
──────────────────────────────────────────────────────────────────
Interactive terminal tool for BERT-based match testing.

Commands:
  <text>   → type lost item description
  graph    → show + export learning curves (HD PNG + HTML)
  metrics  → show + export evaluation metrics (HD PNG + HTML)
  export   → export all graphs at once
  batch    → one lost vs many found items
  help     → show all commands
  quit     → exit

Run: python scripts/match_tester.py
"""

import os
import sys
import json
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from colorama import init, Fore, Back, Style
init(autoreset=True)

from src.classifier.predictor     import Predictor
from src.utils.data_loader         import load_dataset
from src.classifier.feature_builder import build_feature_vector
from src.utils.graph_exporter      import (
    export_learning_graphs,
    export_metrics_graph,
    export_match_graph,
)

MODELS_DIR = 'models'
GRAPHS_DIR = 'graphs'

os.makedirs(GRAPHS_DIR, exist_ok=True)


# ── Terminal helpers ──────────────────────────────────────────
def header(text):
    w = 62
    print('\n' + Fore.BLUE + Style.BRIGHT + '█' * w)
    pad = max(0, (w - len(text) - 2) // 2)
    print(Fore.BLUE + Style.BRIGHT + '█' + ' ' * pad + Fore.WHITE + Style.BRIGHT + text + ' ' * (w - len(text) - pad - 2) + Fore.BLUE + '█')
    print(Fore.BLUE + Style.BRIGHT + '█' * w + Style.RESET_ALL + '\n')

def box(text, color=Fore.CYAN):
    print(color + Style.BRIGHT + f'  ┌── {text} ──┐' + Style.RESET_ALL)

def hr(char='─', color=Fore.WHITE):
    print(color + Style.DIM + '  ' + char * 56 + Style.RESET_ALL)

def show_result(lost_text, found_text, result):
    score    = result['score']
    cls_s    = result['classifier_score']
    cos_s    = result['cosine_score']
    is_strong = score >= 0.65
    is_match  = score >= 0.35

    color = Fore.GREEN if is_strong else (Fore.YELLOW if is_match else Fore.RED)
    verdict = '✅  STRONG MATCH DETECTED' if is_strong else \
              '🔍  POSSIBLE MATCH' if is_match else \
              '❌  NO MATCH'

    print('')
    print(color + Style.BRIGHT + f'  ╔{"═"*50}╗')
    print(color + Style.BRIGHT + f'  ║  {verdict:<48}║')
    print(color + Style.BRIGHT + f'  ╚{"═"*50}╝' + Style.RESET_ALL)
    print('')
    print(Fore.WHITE + Style.DIM + '  📋 Lost  : ' + Style.RESET_ALL +
          Fore.CYAN  + Style.BRIGHT + f'"{lost_text}"')
    print(Fore.WHITE + Style.DIM + '  📦 Found : ' + Style.RESET_ALL +
          Fore.GREEN + Style.BRIGHT + f'"{found_text}"')
    print('')

    # Score bar
    filled = round(score * 40)
    bar    = color + Style.BRIGHT + '█' * filled + Style.DIM + Fore.WHITE + '░' * (40 - filled)
    print(f'  {Style.BRIGHT}FINAL SCORE{Style.RESET_ALL}   {bar}{Style.RESET_ALL}  {color + Style.BRIGHT}{score*100:.1f}%{Style.RESET_ALL}')
    print('')

    # Signal breakdown
    hr()
    print(Style.BRIGHT + Fore.WHITE + '  Signal Breakdown:' + Style.RESET_ALL)
    print('')
    signals = [
        ('Neural Network', cls_s, Fore.BLUE,    '×70%'),
        ('Cosine Sim',     cos_s, Fore.MAGENTA, '×30%'),
    ]
    for name, val, clr, weight in signals:
        f2  = round(val * 30)
        b2  = clr + Style.BRIGHT + '█' * f2 + Style.DIM + Fore.WHITE + '░' * (30 - f2)
        print(f'  {clr + Style.BRIGHT}{name.ljust(18)}{Style.RESET_ALL} '
              f'[{b2}{Style.RESET_ALL}] '
              f'{clr + Style.BRIGHT}{val*100:5.1f}%{Style.RESET_ALL}  '
              f'{Fore.WHITE + Style.DIM}{weight}{Style.RESET_ALL}')

    print('')
    hr()
    c1   = cls_s * 0.70 * 100
    c2   = cos_s * 0.30 * 100
    print(Style.BRIGHT + '  Calculation:' + Style.RESET_ALL)
    print(Fore.WHITE + Style.DIM +
          f'  ({cls_s*100:.1f}% × 0.70) + ({cos_s*100:.1f}% × 0.30) = '
          f'{c1:.1f} + {c2:.1f} = ' + color + Style.BRIGHT + f'{score*100:.1f}%' + Style.RESET_ALL)
    print('')

    hr()
    verdicts = [
        (0.75, Fore.GREEN  + '✅  STRONG MATCH   — Very likely same item.'),
        (0.50, Fore.GREEN  + '🔍  GOOD MATCH     — Probably same item.'),
        (0.35, Fore.YELLOW + '⚠️   POSSIBLE MATCH — Manual check recommended.'),
        (0.25, Fore.YELLOW + '🔸  WEAK MATCH     — Low similarity.'),
        (0.00, Fore.RED    + '❌  NO MATCH       — Different items.'),
    ]
    for t, v in verdicts:
        if score >= t:
            print('  ' + v + Style.RESET_ALL)
            break
    print('')


def show_graphs():
    hist_path = os.path.join(MODELS_DIR, 'training_history.json')
    if not os.path.exists(hist_path):
        print(Fore.YELLOW + '  ⚠️  No training history. Run: python scripts/train.py first.\n')
        return

    with open(hist_path) as f:
        h = json.load(f)

    if not h.get('epochs') or len(h['epochs']) < 2:
        print(Fore.YELLOW + '  ⚠️  Not enough training history.\n')
        return

    header('LEARNING CURVES')

    # Terminal mini-chart
    epochs = h['epochs']
    for label, data, clr in [('Train Loss', h['train_loss'], Fore.BLUE),
                               ('Val Loss',   h['val_loss'],   Fore.RED)]:
        mn, mx = min(data), max(data)
        rng    = mx - mn or 1
        chart  = ''.join(['█' if v > mn + rng*0.6 else '▄' if v > mn + rng*0.3 else '▁'
                          for v in data])
        print(f'  {clr + Style.BRIGHT}{label.ljust(12)}{Style.RESET_ALL} {clr}{chart}{Style.RESET_ALL}  '
              f'{Fore.WHITE + Style.DIM}min:{min(data):.4f}  max:{max(data):.4f}{Style.RESET_ALL}')

    print('')
    for label, data, clr in [('Train Acc', h['train_acc'], Fore.GREEN),
                               ('Val Acc',   h['val_acc'],   Fore.MAGENTA)]:
        chart = ''.join(['█' if v > 0.9 else '▄' if v > 0.7 else '▁' for v in data])
        print(f'  {clr + Style.BRIGHT}{label.ljust(12)}{Style.RESET_ALL} {clr}{chart}{Style.RESET_ALL}  '
              f'{Fore.WHITE + Style.DIM}best:{max(data)*100:.1f}%  final:{data[-1]*100:.1f}%{Style.RESET_ALL}')

    print('')
    best_val = min(h['val_loss'])
    best_ep  = h['epochs'][h['val_loss'].index(best_val)]
    print(Fore.YELLOW + Style.BRIGHT + f'  ◀ Best epoch: {best_ep}  |  Best val_loss: {best_val:.4f}' + Style.RESET_ALL)
    print('')

    # Export HD graphs
    print(Fore.WHITE + Style.DIM + '  Exporting HD graphs...' + Style.RESET_ALL)
    r = export_learning_graphs(h, GRAPHS_DIR)
    print(Fore.GREEN + f'  ✅ PNG  → {r["png"]}')
    print(Fore.GREEN + f'  ✅ HTML → {r["html"]}')
    print(Fore.WHITE + Style.DIM + '  Open the HTML in browser to view + download.\n' + Style.RESET_ALL)


def show_metrics(predictor):
    header('EVALUATION METRICS')

    metrics_path = os.path.join(MODELS_DIR, 'metrics.json')
    if os.path.exists(metrics_path):
        with open(metrics_path) as f:
            metrics = json.load(f)
    else:
        print(Fore.WHITE + Style.DIM + '  Computing metrics on dataset...' + Style.RESET_ALL)
        df   = load_dataset('data/dataset.csv')
        from src.preprocessing.text_processor import clean_text
        from src.embeddings.bert_embedder import BertEmbedder
        from src.classifier.feature_builder import build_feature_matrix
        import numpy as np

        lost_embs  = predictor.embedder.embed_batch([clean_text(t) for t in df['lost_item']])
        found_embs = predictor.embedder.embed_batch([clean_text(t) for t in df['found_item']])
        X          = build_feature_matrix(lost_embs, found_embs)
        y          = df['label'].values.astype(np.float32)
        metrics    = predictor.classifier.evaluate(X, y)
        with open(metrics_path, 'w') as f:
            json.dump(metrics, f)

    # Print metrics
    pairs = [('Accuracy', metrics['accuracy'], Fore.BLUE),
             ('Precision', metrics['precision'], Fore.GREEN),
             ('Recall', metrics['recall'], Fore.YELLOW),
             ('F1 Score', metrics['f1'], Fore.MAGENTA),
             ('Specificity', metrics['specificity'], Fore.CYAN)]

    for name, val, clr in pairs:
        pct    = val * 100
        filled = round(val * 40)
        bar    = clr + Style.BRIGHT + '█' * filled + Style.DIM + Fore.WHITE + '░' * (40 - filled)
        grade  = '🟢' if val >= 0.90 else '🟡' if val >= 0.80 else '🔴'
        print(f'  {clr + Style.BRIGHT}{name.ljust(13)}{Style.RESET_ALL} '
              f'{bar}{Style.RESET_ALL}  {clr + Style.BRIGHT}{pct:5.1f}%{Style.RESET_ALL} {grade}')

    print('')
    tp, tn, fp, fn = metrics['tp'], metrics['tn'], metrics['fp'], metrics['fn']
    print(Fore.WHITE + Style.DIM + '  Confusion Matrix:' + Style.RESET_ALL)
    print(Fore.WHITE + Style.DIM + '                   Pred MATCH    Pred NO MATCH')
    print(Fore.WHITE + Style.DIM + '                ┌──────────────┬──────────────┐')
    print(Fore.WHITE + Style.DIM + '  Actual MATCH  │' + Fore.GREEN + Style.BRIGHT + f'  TP = {tp:<8}' + Fore.WHITE + Style.DIM + '│' + Fore.RED + f'  FN = {fn:<8}' + Fore.WHITE + Style.DIM + '│')
    print(Fore.WHITE + Style.DIM + '  Actual NOMATCH│' + Fore.RED + f'  FP = {fp:<8}' + Fore.WHITE + Style.DIM + '│' + Fore.GREEN + Style.BRIGHT + f'  TN = {tn:<8}' + Fore.WHITE + Style.DIM + '│')
    print(Fore.WHITE + Style.DIM + '                └──────────────┴──────────────┘' + Style.RESET_ALL)
    print('')

    # Export
    print(Fore.WHITE + Style.DIM + '  Exporting HD metrics graph...' + Style.RESET_ALL)
    r = export_metrics_graph(metrics, GRAPHS_DIR)
    print(Fore.GREEN + f'  ✅ PNG  → {r["png"]}')
    print(Fore.GREEN + f'  ✅ HTML → {r["html"]}')
    print(Fore.WHITE + Style.DIM + '  Open the HTML in browser to view + download.\n' + Style.RESET_ALL)


def export_all(predictor):
    box(' EXPORTING ALL GRAPHS ', Fore.MAGENTA)
    print('')
    show_graphs()
    show_metrics(predictor)
    print(Fore.GREEN + Style.BRIGHT + f'  📁 All graphs saved to: {GRAPHS_DIR}/\n' + Style.RESET_ALL)


def show_help():
    print('')
    box(' COMMANDS ', Fore.CYAN)
    print('')
    cmds = [
        ('<description>', 'Type your lost item description to start matching'),
        ('graph',         'Show learning curves + export HD PNG & HTML'),
        ('metrics',       'Show evaluation metrics + export HD PNG & HTML'),
        ('export',        'Export ALL graphs to graphs/ folder'),
        ('batch',         'Test one lost item against many found items'),
        ('help',          'Show this help menu'),
        ('quit',          'Exit'),
    ]
    for cmd, desc in cmds:
        print(f'  {Fore.CYAN + Style.BRIGHT}{cmd.ljust(14)}{Style.RESET_ALL}  {Fore.WHITE + Style.DIM}{desc}{Style.RESET_ALL}')
    print('')


async def batch_mode(predictor):
    print('')
    box(' BATCH MODE ', Fore.MAGENTA)
    print(Fore.WHITE + Style.DIM + '\n  One lost vs many found. Blank line to finish.\n' + Style.RESET_ALL)

    lost = input(Fore.BLUE + Style.BRIGHT + '  📋 Lost Item : ' + Style.RESET_ALL).strip()
    if not lost:
        return

    found_items, idx = [], 1
    while True:
        fi = input(Fore.CYAN + f'  📦 Found {idx}  : ' + Style.RESET_ALL).strip()
        if not fi:
            break
        found_items.append(fi)
        idx += 1

    if not found_items:
        return

    print('')
    header('BATCH RESULTS')
    print(Fore.BLUE + Style.BRIGHT + f'  Lost: "{lost}"\n' + Style.RESET_ALL)

    results = sorted(
        [{'item': fi, **predictor.score_pair(lost, fi)} for fi in found_items],
        key=lambda x: x['score'], reverse=True
    )

    print(Fore.WHITE + Style.DIM + '  # ' + '  Score   ' + 'Bar              ' + 'Result         ' + 'Found Item')
    hr()
    for i, r in enumerate(results):
        sc  = Fore.GREEN if r['score'] >= 0.65 else Fore.YELLOW if r['score'] >= 0.35 else Fore.RED
        v   = '✅ STRONG' if r['score'] >= 0.65 else '🔍 POSSIBLE' if r['score'] >= 0.35 else '❌ NO MATCH'
        f   = round(r['score'] * 15)
        mb  = sc + Style.BRIGHT + '█' * f + Style.DIM + Fore.WHITE + '░' * (15 - f)
        print(f'  {Fore.WHITE + Style.DIM}{i+1:<4}{Style.RESET_ALL}'
              f'{sc + Style.BRIGHT}{r["score"]*100:5.1f}%{Style.RESET_ALL}  '
              f'{mb}{Style.RESET_ALL}  {sc}{v.ljust(12)}{Style.RESET_ALL}  '
              f'{Fore.WHITE + Style.DIM}{r["item"][:40]}{Style.RESET_ALL}')

    print('')
    top = results[0]
    if top['score'] >= 0.35:
        show_result(lost, top['item'], top)
        do_export_match(lost, top['item'], top)


def do_export_match(lost, found, result):
    sys.stdout.write(Fore.WHITE + Style.DIM + '  📊 Exporting match graph... ' + Style.RESET_ALL)
    sys.stdout.flush()
    try:
        r = export_match_graph(lost, found, result, GRAPHS_DIR)
        print(Fore.GREEN + 'done!')
        print(Fore.GREEN + f'  ✅ PNG  → {r["png"]}')
        print(Fore.GREEN + f'  ✅ HTML → {r["html"]}')
        print(Fore.WHITE + Style.DIM + '  Open the HTML in browser to view + download.\n')
    except Exception as e:
        print(Fore.RED + f'failed: {e}')


def main():
    os.system('cls' if os.name == 'nt' else 'clear')
    header('BERT MATCH TESTER — INTERACTIVE MODE')

    if not os.path.exists(os.path.join(MODELS_DIR, 'classifier.pt')):
        print(Fore.RED + Style.BRIGHT + '  ❌ Models not found! Train first:')
        print(Fore.YELLOW + '     python scripts/train.py\n')
        return

    predictor = Predictor()
    predictor.load()

    show_help()

    import asyncio
    round_n = 1

    while True:
        box(f' Round {round_n} ', Fore.CYAN)
        print('')

        lost_input = input(Fore.BLUE + Style.BRIGHT + '  📋 Lost Item Description  : ' + Style.RESET_ALL).strip()
        cmd        = lost_input.lower()

        if cmd in ('quit', 'exit', 'q'):
            break
        if cmd == 'graph':
            show_graphs()
            round_n += 1
            continue
        if cmd == 'metrics':
            show_metrics(predictor)
            round_n += 1
            continue
        if cmd == 'export':
            export_all(predictor)
            round_n += 1
            continue
        if cmd == 'batch':
            asyncio.run(batch_mode(predictor))
            round_n += 1
            continue
        if cmd == 'help':
            show_help()
            continue
        if not lost_input:
            print(Fore.YELLOW + '  ⚠️  Enter a description or type "help".\n')
            continue

        found_input = input(Fore.CYAN + Style.BRIGHT + '  📦 Found Item Description : ' + Style.RESET_ALL).strip()
        if found_input.lower() in ('quit', 'exit', 'q'):
            break
        if not found_input:
            print(Fore.YELLOW + '  ⚠️  Enter a found item description.\n')
            continue

        result = predictor.score_pair(lost_input, found_input)
        show_result(lost_input, found_input, result)
        do_export_match(lost_input, found_input, result)

        nxt = input(Fore.WHITE + Style.DIM + '  ─── Press Enter to continue (or: graph / metrics / export): ' + Style.RESET_ALL).strip().lower()
        if nxt in ('quit', 'exit', 'q'):
            break
        if nxt == 'graph':
            show_graphs()
        if nxt == 'metrics':
            show_metrics(predictor)
        if nxt == 'export':
            export_all(predictor)
        print('')
        round_n += 1

    print('\n' + Fore.GREEN + Style.BRIGHT + '  👋 Goodbye!\n' + Style.RESET_ALL)


if __name__ == '__main__':
    main()
