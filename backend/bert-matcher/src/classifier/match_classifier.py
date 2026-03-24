"""
match_classifier.py — Tuned for 9000 pairs dataset.
Target: val_acc 82-88%, healthy curves, no overfitting.
"""

import os, json
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset
from typing import Dict

from src.classifier.feature_builder import FEATURE_SIZE


class MatchNet(nn.Module):
    def __init__(self, input_size: int = FEATURE_SIZE):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_size, 256),
            nn.BatchNorm1d(256),
            nn.ReLU(),
            nn.Dropout(0.4),

            nn.Linear(256, 128),
            nn.BatchNorm1d(128),
            nn.ReLU(),
            nn.Dropout(0.4),

            nn.Linear(128, 64),
            nn.ReLU(),
            nn.Dropout(0.3),

            nn.Linear(64, 1),
            nn.Sigmoid(),
        )
        for m in self.modules():
            if isinstance(m, nn.Linear):
                nn.init.kaiming_normal_(m.weight)
                nn.init.zeros_(m.bias)

    def forward(self, x):
        return self.net(x).squeeze(1)


class MatchClassifier:
    def __init__(self, device: str = None):
        self.device  = device or ('cuda' if torch.cuda.is_available() else 'cpu')
        self.model   = MatchNet().to(self.device)
        self.history = {
            'epochs':[], 'train_loss':[], 'val_loss':[],
            'train_acc':[], 'val_acc':[]
        }

    def _tensor(self, X, y=None):
        Xt = torch.tensor(X, dtype=torch.float32).to(self.device)
        if y is not None:
            return Xt, torch.tensor(y, dtype=torch.float32).to(self.device)
        return Xt

    def train(self, X_tr, y_tr, X_v, y_v,
              epochs=40, lr=2e-4, batch_size=64, patience=6):
        print(f'\n  [Classifier] Train:{len(X_tr)} | Val:{len(X_v)} | '
              f'Epochs:{epochs} | LR:{lr} | Device:{self.device}')
        print(f'  Network: {FEATURE_SIZE}→256→128→64→1')
        print(f'  Dropout:0.4 | WeightDecay:0.02 | Patience:{patience}\n')

        Xtr, ytr = self._tensor(X_tr, y_tr)
        Xv,  yv  = self._tensor(X_v,  y_v)

        loader = DataLoader(
            TensorDataset(Xtr, ytr),
            batch_size=batch_size, shuffle=True
        )

        opt = torch.optim.AdamW(
            self.model.parameters(),
            lr=lr,
            weight_decay=0.02
        )
        sched = torch.optim.lr_scheduler.ReduceLROnPlateau(
            opt, patience=3, factor=0.5, min_lr=1e-6
        )
        crit = nn.BCELoss()

        best_vl = float('inf')
        best_st = None
        pat_cnt = 0

        for ep in range(epochs):
            self.model.train()
            tl = 0.0
            for xb, yb in loader:
                opt.zero_grad()
                loss = crit(self.model(xb), yb)
                loss.backward()
                nn.utils.clip_grad_norm_(self.model.parameters(), 1.0)
                opt.step()
                tl += loss.item() * len(xb)
            tl /= len(X_tr)

            self.model.eval()
            with torch.no_grad():
                vl = crit(self.model(Xv), yv).item()
                ta = self._acc(self.model(Xtr), ytr)
                va = self._acc(self.model(Xv),  yv)

            sched.step(vl)

            self.history['epochs'].append(ep + 1)
            self.history['train_loss'].append(round(tl, 4))
            self.history['val_loss'].append(round(vl, 4))
            self.history['train_acc'].append(round(ta, 4))
            self.history['val_acc'].append(round(va, 4))

            lr_now = opt.param_groups[0]['lr']
            print(f'  Epoch {ep+1:3d}/{epochs} | '
                  f'loss:{tl:.4f} | val_loss:{vl:.4f} | '
                  f'acc:{ta*100:.1f}% | val_acc:{va*100:.1f}% | '
                  f'lr:{lr_now:.6f}')

            if vl < best_vl:
                best_vl = vl
                best_st = {k: v.clone() for k, v in self.model.state_dict().items()}
                pat_cnt = 0
            else:
                pat_cnt += 1
                if pat_cnt >= patience:
                    print(f'\n  Early stopping at epoch {ep+1} '
                          f'(best val_loss: {best_vl:.4f})')
                    break

        if best_st:
            self.model.load_state_dict(best_st)
            print('  Best weights restored')
        print('  Training complete!\n')
        return self.history

    def _acc(self, preds, labels):
        return ((preds >= 0.5).float() == labels).float().mean().item()

    def predict(self, features: np.ndarray) -> float:
        self.model.eval()
        with torch.no_grad():
            x = torch.tensor(features, dtype=torch.float32).unsqueeze(0).to(self.device)
            return self.model(x).item()

    def predict_batch(self, X: np.ndarray) -> np.ndarray:
        self.model.eval()
        with torch.no_grad():
            x = torch.tensor(X, dtype=torch.float32).to(self.device)
            return self.model(x).cpu().numpy()

    def evaluate(self, X: np.ndarray, y: np.ndarray) -> Dict:
        preds = (self.predict_batch(X) >= 0.5).astype(int)
        tp = int(((preds==1)&(y==1)).sum())
        tn = int(((preds==0)&(y==0)).sum())
        fp = int(((preds==1)&(y==0)).sum())
        fn = int(((preds==0)&(y==1)).sum())
        total = tp+tn+fp+fn
        acc   = (tp+tn)/total
        prec  = tp/(tp+fp) if (tp+fp)>0 else 0
        rec   = tp/(tp+fn) if (tp+fn)>0 else 0
        f1    = 2*prec*rec/(prec+rec) if (prec+rec)>0 else 0
        spec  = tn/(tn+fp) if (tn+fp)>0 else 0
        return {
            'accuracy':round(acc,4), 'precision':round(prec,4),
            'recall':round(rec,4),   'f1':round(f1,4),
            'specificity':round(spec,4),
            'tp':tp,'tn':tn,'fp':fp,'fn':fn,'total':total
        }

    def save(self, d: str):
        os.makedirs(d, exist_ok=True)
        torch.save(self.model.state_dict(), os.path.join(d, 'classifier.pt'))
        with open(os.path.join(d, 'training_history.json'), 'w', encoding='utf-8') as f:
            json.dump(self.history, f)
        print(f'  Classifier saved to {d}')

    def load(self, d: str):
        self.model.load_state_dict(torch.load(
            os.path.join(d, 'classifier.pt'),
            map_location=self.device, weights_only=True
        ))
        self.model.eval()
        hp = os.path.join(d, 'training_history.json')
        if os.path.exists(hp):
            with open(hp, encoding='utf-8') as f:
                self.history = json.load(f)
        print('  Classifier loaded')