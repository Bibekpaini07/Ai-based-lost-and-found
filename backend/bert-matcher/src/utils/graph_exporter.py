"""
src/utils/graph_exporter.py
──────────────────────────────────────────────────────────────────
Exports HD matplotlib graphs:
  - Learning curves (loss + accuracy)
  - Evaluation metrics bar chart
  - Confusion matrix heatmap
  - Single match result graph
All saved as PNG (high DPI) and HTML (interactive).
"""

import os
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')  # non-interactive backend
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.gridspec import GridSpec
from typing import Dict, Optional

# ── Style ──────────────────────────────────────────────────────
plt.rcParams.update({
    'figure.facecolor':  '#fafafa',
    'axes.facecolor':    '#ffffff',
    'axes.grid':         True,
    'grid.alpha':        0.3,
    'grid.linestyle':    '--',
    'font.family':       'DejaVu Sans',
    'axes.spines.top':   False,
    'axes.spines.right': False,
})

PALETTE = {
    'navy':   '#1a237e',
    'blue':   '#1565c0',
    'teal':   '#00695c',
    'green':  '#2e7d32',
    'orange': '#e65100',
    'red':    '#c62828',
    'purple': '#6a1b9a',
    'yellow': '#f9a825',
    'gray':   '#546e7a',
}


def ensure_dir(d: str):
    os.makedirs(d, exist_ok=True)


# ════════════════════════════════════════════════════════════
# LEARNING CURVES
# ════════════════════════════════════════════════════════════

def export_learning_graphs(history: Dict, output_dir: str = 'graphs') -> Dict:
    ensure_dir(output_dir)

    epochs     = history['epochs']
    train_loss = history['train_loss']
    val_loss   = history['val_loss']
    train_acc  = history['train_acc']
    val_acc    = history['val_acc']

    best_idx   = val_loss.index(min(val_loss))

    fig = plt.figure(figsize=(16, 12), facecolor='#f8f9fa')
    fig.suptitle('BERT Lost & Found Matcher — Learning Curves',
                 fontsize=18, fontweight='bold', color=PALETTE['navy'], y=0.98)

    gs = GridSpec(2, 2, figure=fig, hspace=0.4, wspace=0.35)

    # ── Loss curve ─────────────────────────────────────────────
    ax1 = fig.add_subplot(gs[0, :])
    ax1.fill_between(epochs, train_loss, alpha=0.15, color=PALETTE['blue'])
    ax1.fill_between(epochs, val_loss,   alpha=0.15, color=PALETTE['red'])
    ax1.plot(epochs, train_loss, color=PALETTE['blue'],   linewidth=2.5,
             marker='o', markersize=4, label='Train Loss')
    ax1.plot(epochs, val_loss,   color=PALETTE['red'],    linewidth=2.5,
             marker='s', markersize=4, label='Val Loss',  linestyle='--')
    ax1.axvline(x=epochs[best_idx], color=PALETTE['yellow'], linewidth=2,
                linestyle=':', label=f'Best Epoch {epochs[best_idx]}')
    ax1.set_title('Training & Validation Loss', fontweight='bold', pad=12)
    ax1.set_xlabel('Epochs')
    ax1.set_ylabel('Loss (Binary Cross-Entropy)')
    ax1.legend(framealpha=0.9)
    ax1.set_ylim(bottom=0)
    # Annotate best
    ax1.annotate(f'Best: {min(val_loss):.4f}',
                 xy=(epochs[best_idx], min(val_loss)),
                 xytext=(epochs[best_idx] + 1, min(val_loss) + 0.05),
                 arrowprops=dict(arrowstyle='->', color=PALETTE['yellow']),
                 fontsize=10, color=PALETTE['yellow'], fontweight='bold')

    # ── Accuracy curve ─────────────────────────────────────────
    ax2 = fig.add_subplot(gs[1, :])
    ax2.fill_between(epochs, [a*100 for a in train_acc], alpha=0.15, color=PALETTE['green'])
    ax2.fill_between(epochs, [a*100 for a in val_acc],   alpha=0.15, color=PALETTE['purple'])
    ax2.plot(epochs, [a*100 for a in train_acc], color=PALETTE['green'],
             linewidth=2.5, marker='o', markersize=4, label='Train Accuracy')
    ax2.plot(epochs, [a*100 for a in val_acc],   color=PALETTE['purple'],
             linewidth=2.5, marker='s', markersize=4, label='Val Accuracy', linestyle='--')
    best_val_acc = max(val_acc)
    best_acc_idx = val_acc.index(best_val_acc)
    ax2.axvline(x=epochs[best_acc_idx], color=PALETTE['yellow'], linewidth=2,
                linestyle=':', label=f'Best Epoch {epochs[best_acc_idx]}')
    ax2.set_title('Training & Validation Accuracy', fontweight='bold', pad=12)
    ax2.set_xlabel('Epochs')
    ax2.set_ylabel('Accuracy (%)')
    ax2.legend(framealpha=0.9)
    ax2.set_ylim([max(0, min([a*100 for a in train_acc+val_acc])-5), 102])
    ax2.annotate(f'Best: {best_val_acc*100:.1f}%',
                 xy=(epochs[best_acc_idx], best_val_acc*100),
                 xytext=(epochs[best_acc_idx]+1, best_val_acc*100-3),
                 arrowprops=dict(arrowstyle='->', color=PALETTE['yellow']),
                 fontsize=10, color=PALETTE['yellow'], fontweight='bold')

    plt.tight_layout(rect=[0, 0, 1, 0.96])

    png_path  = os.path.join(output_dir, 'learning_curves.png')
    html_path = os.path.join(output_dir, 'learning_curves.html')
    fig.savefig(png_path, dpi=150, bbox_inches='tight', facecolor='#f8f9fa')
    plt.close(fig)

    _save_html(png_path, html_path, 'Learning Curves — BERT Matcher')
    print(f'  ✅ PNG  → {png_path}')
    print(f'  ✅ HTML → {html_path}')
    return {'png': png_path, 'html': html_path}


# ════════════════════════════════════════════════════════════
# EVALUATION METRICS
# ════════════════════════════════════════════════════════════

def export_metrics_graph(metrics: Dict, output_dir: str = 'graphs') -> Dict:
    ensure_dir(output_dir)

    fig = plt.figure(figsize=(16, 10), facecolor='#f8f9fa')
    fig.suptitle('BERT Lost & Found Matcher — Evaluation Metrics',
                 fontsize=18, fontweight='bold', color=PALETTE['navy'], y=0.98)

    gs = GridSpec(1, 2, figure=fig, wspace=0.4)

    # ── Bar chart ───────────────────────────────────────────────
    ax1 = fig.add_subplot(gs[0, 0])
    names  = ['Accuracy', 'Precision', 'Recall', 'F1 Score', 'Specificity']
    values = [
        metrics['accuracy']    * 100,
        metrics['precision']   * 100,
        metrics['recall']      * 100,
        metrics['f1']          * 100,
        metrics['specificity'] * 100,
    ]
    colors = [PALETTE['blue'], PALETTE['teal'],
              PALETTE['orange'], PALETTE['purple'], PALETTE['green']]
    bars = ax1.bar(names, values, color=colors, width=0.55,
                   edgecolor='white', linewidth=1.5)
    for bar, val in zip(bars, values):
        ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5,
                 f'{val:.1f}%', ha='center', va='bottom',
                 fontweight='bold', fontsize=11)
    ax1.set_ylim([0, 110])
    ax1.set_title('Evaluation Metrics', fontweight='bold', pad=12)
    ax1.set_ylabel('Score (%)')
    ax1.axhline(y=90, color=PALETTE['green'], linewidth=1.5,
                linestyle='--', alpha=0.5, label='90% threshold')
    ax1.legend()
    ax1.tick_params(axis='x', rotation=15)

    # ── Confusion matrix ────────────────────────────────────────
    ax2  = fig.add_subplot(gs[0, 1])
    tp, tn, fp, fn = metrics['tp'], metrics['tn'], metrics['fp'], metrics['fn']
    cm   = np.array([[tp, fn], [fp, tn]])
    im   = ax2.imshow(cm, interpolation='nearest',
                      cmap=plt.cm.Blues, vmin=0, vmax=max(tp, tn, fp, fn) + 5)
    plt.colorbar(im, ax=ax2, shrink=0.8)

    classes    = ['MATCH', 'NO MATCH']
    tick_marks = [0, 1]
    ax2.set_xticks(tick_marks)
    ax2.set_yticks(tick_marks)
    ax2.set_xticklabels(['Predicted\nMATCH', 'Predicted\nNO MATCH'], fontsize=10)
    ax2.set_yticklabels(['Actual MATCH', 'Actual NO MATCH'], fontsize=10)

    labels = [[f'TP\n{tp}', f'FN\n{fn}'], [f'FP\n{fp}', f'TN\n{tn}']]
    thresh = cm.max() / 2
    for i in range(2):
        for j in range(2):
            ax2.text(j, i, labels[i][j], ha='center', va='center',
                     fontsize=14, fontweight='bold',
                     color='white' if cm[i, j] > thresh else 'black')

    ax2.set_title('Confusion Matrix', fontweight='bold', pad=12)

    # Stats text
    total = tp + tn + fp + fn
    stats = (f'Total: {total} | Correct: {tp+tn} | Wrong: {fp+fn}\n'
             f'F1: {metrics["f1"]*100:.1f}%  Precision: {metrics["precision"]*100:.1f}%'
             f'  Recall: {metrics["recall"]*100:.1f}%')
    fig.text(0.5, 0.02, stats, ha='center', fontsize=10,
             color=PALETTE['gray'], style='italic')

    plt.tight_layout(rect=[0, 0.05, 1, 0.96])

    png_path  = os.path.join(output_dir, 'evaluation_metrics.png')
    html_path = os.path.join(output_dir, 'evaluation_metrics.html')
    fig.savefig(png_path, dpi=150, bbox_inches='tight', facecolor='#f8f9fa')
    plt.close(fig)

    _save_html(png_path, html_path, 'Evaluation Metrics — BERT Matcher')
    print(f'  ✅ PNG  → {png_path}')
    print(f'  ✅ HTML → {html_path}')
    return {'png': png_path, 'html': html_path}


# ════════════════════════════════════════════════════════════
# MATCH RESULT GRAPH
# ════════════════════════════════════════════════════════════

def export_match_graph(lost_text: str, found_text: str,
                       result: Dict, output_dir: str = 'graphs') -> Dict:
    ensure_dir(output_dir)

    score     = result['score']
    cls_score = result['classifier_score']
    cos_score = result['cosine_score']
    is_match  = score >= 0.35
    is_strong = score >= 0.65
    color     = PALETTE['green'] if is_strong else (PALETTE['orange'] if is_match else PALETTE['red'])
    label     = '✓ STRONG MATCH' if is_strong else ('? POSSIBLE MATCH' if is_match else '✗ NO MATCH')

    fig, axes = plt.subplots(1, 2, figsize=(16, 6), facecolor='#f8f9fa')
    fig.suptitle(f'Match Analysis — {label}',
                 fontsize=16, fontweight='bold', color=color, y=0.98)

    # ── Score bars ──────────────────────────────────────────────
    ax1 = axes[0]
    signals = ['Final Score', 'Neural Net (×60%)', 'Cosine (×25%)']
    values  = [score, cls_score, cos_score]
    clrs    = [color, PALETTE['blue'], PALETTE['purple']]

    bars = ax1.barh(signals, [v*100 for v in values], color=clrs,
                    height=0.45, edgecolor='white', linewidth=1.5)
    for bar, val in zip(bars, values):
        ax1.text(val*100 + 1, bar.get_y() + bar.get_height()/2,
                 f'{val*100:.1f}%', va='center', fontweight='bold', fontsize=12)
    ax1.axvline(x=35, color=PALETTE['yellow'], linewidth=2,
                linestyle='--', alpha=0.7, label='Threshold (35%)')
    ax1.set_xlim([0, 115])
    ax1.set_xlabel('Score (%)')
    ax1.set_title('Similarity Scores', fontweight='bold')
    ax1.legend()

    # ── Item details ────────────────────────────────────────────
    ax2 = axes[1]
    ax2.axis('off')

    lost_short  = lost_text  if len(lost_text)  < 60 else lost_text[:60]  + '...'
    found_short = found_text if len(found_text) < 60 else found_text[:60] + '...'

    details = [
        ('Lost Item:',   lost_short,  PALETTE['blue']),
        ('Found Item:',  found_short, PALETTE['teal']),
        ('Final Score:', f'{score*100:.1f}%', color),
        ('Verdict:',     label,       color),
        ('Neural Net:',  f'{cls_score*100:.1f}%', PALETTE['blue']),
        ('Cosine Sim:',  f'{cos_score*100:.1f}%', PALETTE['purple']),
    ]

    # Calculation box
    calc = (f'({cls_score*100:.1f}% × 0.60) + ({cos_score*100:.1f}% × 0.25)'
            f' = {score*100:.1f}%')
    ax2.text(0.5, 0.95, 'Calculation', ha='center', va='top',
             fontsize=13, fontweight='bold', color=PALETTE['navy'],
             transform=ax2.transAxes)
    ax2.text(0.5, 0.87, calc, ha='center', va='top', fontsize=11,
             color=PALETTE['gray'], transform=ax2.transAxes,
             bbox=dict(boxstyle='round,pad=0.4', facecolor='#e3f2fd', edgecolor=PALETTE['blue']))

    for i, (label_txt, val, clr) in enumerate(details):
        y = 0.73 - i * 0.11
        ax2.text(0.05, y, label_txt, ha='left', va='top', fontsize=11,
                 fontweight='bold', color=PALETTE['gray'], transform=ax2.transAxes)
        ax2.text(0.38, y, val, ha='left', va='top', fontsize=11,
                 color=clr, transform=ax2.transAxes)

    plt.tight_layout(rect=[0, 0, 1, 0.94])

    import time
    ts        = int(time.time())
    png_path  = os.path.join(output_dir, f'match_result_{ts}.png')
    html_path = os.path.join(output_dir, f'match_result_{ts}.html')
    fig.savefig(png_path, dpi=150, bbox_inches='tight', facecolor='#f8f9fa')
    plt.close(fig)

    _save_html(png_path, html_path, 'Match Result — BERT Matcher')
    return {'png': png_path, 'html': html_path}


# ── HTML wrapper with download button ─────────────────────────
def _save_html(png_path: str, html_path: str, title: str):
    import base64
    with open(png_path, 'rb') as f:
        img_b64 = base64.b64encode(f.read()).decode()

    html = f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>{title}</title>
  <style>
    body {{ background:#f0f4f8; display:flex; flex-direction:column;
            align-items:center; padding:20px; font-family:Arial,sans-serif; }}
    h1 {{ color:#1a237e; margin-bottom:16px; }}
    .container {{ background:white; border-radius:12px;
                  box-shadow:0 4px 20px rgba(0,0,0,0.12); padding:16px;
                  max-width:1200px; width:100%; }}
    img {{ width:100%; height:auto; display:block; }}
    .actions {{ margin-top:16px; display:flex; gap:12px; }}
    button {{ background:#1a237e; color:white; border:none;
              padding:10px 24px; border-radius:6px;
              cursor:pointer; font-size:14px; font-weight:600; }}
    button:hover {{ background:#1565c0; }}
  </style>
</head>
<body>
  <h1>{title}</h1>
  <div class="container">
    <img src="data:image/png;base64,{img_b64}" alt="{title}"/>
  </div>
  <div class="actions">
    <button onclick="download()">⬇ Download PNG (HD)</button>
    <button onclick="window.print()">🖨 Print / Save PDF</button>
  </div>
  <script>
    function download() {{
      const a = document.createElement('a');
      a.href = 'data:image/png;base64,{img_b64}';
      a.download = '{os.path.basename(png_path)}';
      a.click();
    }}
  </script>
</body>
</html>'''
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(html)
