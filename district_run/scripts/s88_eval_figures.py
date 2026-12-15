"""Figures for the Ernakulam plain Branch A / Branch B evaluation report (black-and-white research style).
Out: ernakulam/PDF_Reports/7_DW_Pilot/eval_fig/F1..F8.png"""
import json, csv
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon as MPoly
from PIL import Image

ROOT = Path('/Users/karan/Desktop/Kerala'); E = ROOT / 'district_run/ernakulam'; C = E / 'combined_plain'; P = E / 'dw_pilot'
O = E / 'PDF_Reports/7_DW_Pilot/eval_fig'; O.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({'font.family': 'Helvetica', 'font.size': 8.5, 'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.edgecolor': '#222', 'axes.linewidth': 0.6, 'xtick.major.width': 0.6, 'ytick.major.width': 0.6,
                     'savefig.dpi': 220, 'savefig.bbox': 'tight'})
K, G1, G2, G3 = '#111111', '#555555', '#999999', '#d9d9d9'

S = pd.read_csv(C / 'branchA_scored_v2.csv'); V = pd.read_csv(C / 'branchA_scored_v3.csv').merge(S[['id', 'set']], on='id')
d = V[V.lab.notna() & (V.lab != 'UNSURE')].copy(); d['y'] = d.lab.isin(['NEW', 'CLR'])
pil = d[d.set.str.startswith('Pilot')]

# ---------------- F1 map ----------------
vil = json.load(open(ROOT / 'combined_pipeline/data/kerala_villages.geojson'))['features']
ter = {r['VILLAGE_CODE']: r['terrain'] for r in csv.DictReader(open(E / 'village_terrain.csv'))}
PILOT = {'627965', '627964', '627966', '627981', '627995', '627951'}
def rings(g):
    polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
    return [np.array(p[0]) for p in polys]
fig, ax = plt.subplots(figsize=(7.2, 6.2))
for f in vil:
    if f['properties'].get('DISTRICT_NAME') != 'Ernakulam': continue
    c = f['properties']['VILLAGE_CODE']; t = ter.get(c)
    fc = '#bdbdbd' if c in PILOT else ('#ececec' if t == 'plain' else 'white')
    for r in rings(f['geometry']): ax.add_patch(MPoly(r, closed=True, fc=fc, ec='#8a8a8a', lw=0.25))
pt = json.load(open(C / 'dw_patches.geojson'))['features']; sc = V.set_index('id').score_v3.to_dict()
xy = {f['properties']['id']: np.array(rings(f['geometry'])[0]).mean(0) for f in pt}
keep = np.array([xy[i] for i in xy if sc.get(i, 0) >= 0.5]); drop = np.array([xy[i] for i in xy if sc.get(i, 0) < 0.5])
ax.scatter(drop[:, 0], drop[:, 1], s=2.5, c=G2, lw=0, label=f'Branch A patch, score < 0.50 ({len(drop):,})')
ax.scatter(keep[:, 0], keep[:, 1], s=3.5, c=K, lw=0, label=f'Branch A patch, score ≥ 0.50 ({len(keep):,})')
ax.add_patch(plt.Rectangle((0, 0), 0, 0, fc='#bdbdbd', ec='#8a8a8a', lw=0.4, label='Pilot villages (6)'))
ax.add_patch(plt.Rectangle((0, 0), 0, 0, fc='#ececec', ec='#8a8a8a', lw=0.4, label='Other plain units (53)'))
ax.add_patch(plt.Rectangle((0, 0), 0, 0, fc='white', ec='#8a8a8a', lw=0.4, label='Rolling / hilly (not in study)'))
ax.autoscale_view(); ax.set_aspect(1 / np.cos(np.radians(10))); ax.set_xticks([]); ax.set_yticks([])
for s in ax.spines.values(): s.set_visible(True); s.set_linewidth(0.6)
x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim()
ax.annotate('N', xy=(x1 - 0.03 * (x1 - x0), y1 - 0.03 * (y1 - y0)), xytext=(x1 - 0.03 * (x1 - x0), y1 - 0.11 * (y1 - y0)),
            arrowprops=dict(arrowstyle='-|>', color=K, lw=0.8), ha='center', fontsize=9, fontweight='bold')
km = 10 / 109.0; bx, by = x0 + 0.04 * (x1 - x0), y0 + 0.04 * (y1 - y0)
ax.plot([bx, bx + km], [by, by], c=K, lw=2.2); ax.text(bx + km / 2, by + 0.012 * (y1 - y0), '10 km', ha='center', fontsize=7)
ax.legend(loc='lower right', frameon=True, fontsize=7, framealpha=1, edgecolor='#999')
fig.savefig(O / 'F1_map.png'); plt.close(fig)

# ---------------- F2 pipeline diagram ----------------
fig, ax = plt.subplots(figsize=(7.4, 3.5)); ax.set_xlim(0, 100); ax.set_ylim(0, 46); ax.axis('off')
def box(x, y, w, h, t, fill='white', bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.25,rounding_size=0.8', fc=fill, ec=K, lw=0.7))
    ax.text(x + w / 2, y + h / 2, t, ha='center', va='center', fontsize=6.6, fontweight='bold' if bold else 'normal', linespacing=1.25)
def arr(x0, y0, x1, y1): ax.annotate('', xy=(x1, y1), xytext=(x0, y0), arrowprops=dict(arrowstyle='-|>', color=K, lw=0.7))
box(1, 19, 13, 8, 'Plain unit\n(slope < 5°)\nJan–Mar 2025\nvs 2026', '#efefef', True)
box(18, 32, 20, 10, 'A1–A6  DW rule\nbase < 0.30, rise ≥ 0.15,\nFeb check, 2 of 3 months,\ntrees fall, ≥ 4 px', 'white')
box(43, 32, 15, 10, 'A7  L1 logistic\n32 S2 / S1 / DW\nfeatures', 'white')
box(63, 32, 15, 10, 'score ≥ cut-off\n(0.40 / 0.50 / 0.65)', 'white')
box(84, 32, 15, 10, 'NEW_OPEN\nconstruction on\nopen land', '#d9d9d9', True)
box(18, 4, 20, 10, 'B1–B5  infill search\noutside A + 20 m,\nS2 brightness z ≥ 2.5,\npersists, NDVI / VH', 'white')
box(43, 4, 15, 10, 'B6  five checks\nΔbright, bright26,\nΔNDVI, ΔVH, area', 'white')
box(63, 4, 15, 10, 'B7  Open Buildings\n2023 presence\n≥ 0.30 ?', 'white')
box(84, 10, 15, 6, 'NEW_INFILL', '#d9d9d9', True); box(84, 1.5, 15, 6, 'REPAINT list', '#f4f4f4')
arr(14, 25, 18, 36); arr(14, 21, 18, 10); arr(38.5, 37, 43, 37); arr(58.5, 37, 63, 37); arr(78, 37, 84, 37)
arr(38.5, 9, 43, 9); arr(58.5, 9, 63, 9); arr(78, 10, 84, 13); arr(78, 7, 84, 4.5)
ax.text(80.8, 13.6, 'no', fontsize=6.5); ax.text(80.8, 3.3, 'yes', fontsize=6.5)
ax.text(18, 44.2, 'BRANCH A · open land (Dynamic World)', fontsize=7.5, fontweight='bold')
ax.text(18, 16.2, 'BRANCH B · infill in built-up areas (Sentinel-2)', fontsize=7.5, fontweight='bold')
fig.savefig(O / 'F2_pipeline.png'); plt.close(fig)

# ---------------- F3 Branch A funnel ----------------
cnt = list(csv.DictReader(open(P / 'run3/counts.csv')))
ks = [('s1_base_lt_030', 'A1 base < 0.30'), ('s2_rise_015', 'A2 rise ≥ 0.15'), ('s3_feb_check', 'A3 Feb check'),
      ('s4_persist', 'A4 2 of 3 months'), ('s5_trees_fall', 'A5 trees fall'), ('s6_patch_ge4', 'A6 ≥ 4 px')]
vals = [sum(int(r[k]) for r in cnt) for k, _ in ks]
fig, ax = plt.subplots(figsize=(7, 2.5))
ax.barh(range(len(ks))[::-1], vals, color=[G3] + [G1] * 5, edgecolor=K, lw=0.5, height=0.62); ax.set_xscale('log')
for i, v in enumerate(vals): ax.text(v * 1.12, len(ks) - 1 - i, f'{v:,} px  ({v / 1e4 * 100:,.0f} ha)', va='center', fontsize=7.2)
ax.set_yticks(range(len(ks))[::-1]); ax.set_yticklabels([l for _, l in ks]); ax.set_xlim(5e3, 3e6)
ax.set_xlabel('10 m pixels remaining (log scale), pilot 6 villages')
fig.savefig(O / 'F3_funnelA.png'); plt.close(fig)

# ---------------- F4 precision / recall vs cut-off ----------------
def pr(g, col, cuts):
    P_, R_ = [], []
    for c in cuts:
        k = g[col] >= c; tp = (k & g.y).sum(); fp = (k & ~g.y).sum(); fn = (~k & g.y).sum()
        P_.append(tp / max(tp + fp, 1)); R_.append(tp / max(tp + fn, 1))
    return np.array(P_), np.array(R_)
cuts = np.round(np.arange(0.20, 0.86, 0.05), 2)
fig, axs = plt.subplots(1, 2, figsize=(7.4, 2.8), sharey=True)
for ax, (nm, g) in zip(axs, [(f'(a) Pilot 6 villages, n = {len(pil)}', pil), (f'(b) All plain units, n = {len(d):,}', d)]):
    for col, ls, lab in [('old_score', '--', 'L1 v1'), ('score_v3_oof', '-', 'L1 v3')]:
        p, r = pr(g, col, cuts)
        ax.plot(cuts, p, ls, c=K, lw=1.1, marker='o', ms=2.5, label=f'precision, {lab}')
        ax.plot(cuts, r, ls, c=G2, lw=1.1, marker='s', ms=2.5, label=f'recall, {lab}')
    ax.axhline(g.y.mean(), c=K, lw=0.5, ls=':'); ax.text(0.21, g.y.mean() + 0.015, f'rule only {g.y.mean():.2f}', fontsize=6.5)
    ax.axvline(0.5, c=G3, lw=0.8, zorder=0); ax.set_title(nm, fontsize=8, loc='left'); ax.set_xlabel('L1 score cut-off'); ax.set_ylim(0, 1.02)
    ax.grid(axis='y', c='#eee', lw=0.5)
axs[0].set_ylabel('precision / recall'); axs[1].legend(fontsize=6.3, frameon=False, loc='lower left', ncol=2)
fig.savefig(O / 'F4_pr.png'); plt.close(fig)

# ---------------- F5 confusion matrices @0.50 v3 ----------------
fig, axs = plt.subplots(1, 2, figsize=(6.2, 2.6))
for ax, (nm, g) in zip(axs, [('(a) Pilot 6 villages', pil), ('(b) All plain units', d)]):
    k = g.score_v3_oof >= 0.5; m = np.array([[(k & g.y).sum(), (~k & g.y).sum()], [(k & ~g.y).sum(), (~k & ~g.y).sum()]])
    ax.imshow(m / m.sum(), cmap='Greys', vmin=0, vmax=0.8)
    for i in range(2):
        for j in range(2):
            ax.text(j, i, f'{["TP", "FN"][j] if i == 0 else ["FP", "TN"][j]}\n{m[i, j]:,}', ha='center', va='center', fontsize=8.5,
                    color='white' if m[i, j] / m.sum() > 0.4 else K, fontweight='bold')
    ax.set_xticks([0, 1]); ax.set_xticklabels(['kept (≥ 0.50)', 'dropped']); ax.set_yticks([0, 1]); ax.set_yticklabels(['construction', 'not construction'])
    p = m[0, 0] / (m[0, 0] + m[1, 0]); r = m[0, 0] / m[0].sum(); ax.set_title(f'{nm}\nP {p:.2f} · R {r:.2f}', fontsize=8, loc='left')
    for s in ax.spines.values(): s.set_visible(False)
fig.tight_layout(); fig.savefig(O / 'F5_cm.png'); plt.close(fig)

# ---------------- F6 examples (TP / FP / FN) ----------------
cmap = json.load(open(C / 'web/cards_map.json'))
def card(i):
    p = cmap.get(i) or str(C / f'A_cards_extra/cards/{i}.jpg')
    return Image.open(p).convert('RGB') if Path(p).exists() else None
g = d[d.id.map(lambda i: card(i) is not None)].copy(); g['a'] = g.area_m2.astype(float)
pick = {'TP': g[(g.score_v3_oof >= 0.7) & g.y & (g.a > 2500)].sort_values('score_v3_oof', ascending=False).head(2),
        'FP': g[(g.score_v3_oof >= 0.6) & ~g.y].sort_values('score_v3_oof', ascending=False).head(2),
        'FN': g[(g.score_v3_oof < 0.3) & g.y & (g.a < 2000)].head(2)}
fig, axs = plt.subplots(3, 2, figsize=(7.4, 4.9))
for r, (k, t) in enumerate(pick.items()):
    for c, row in enumerate(t.itertuples()):
        ax = axs[r, c]; ax.imshow(card(row.id)); ax.axis('off')
        ax.set_title(f'{k}: {row.id} · label {row.lab} · score {row.score_v3_oof:.2f}', fontsize=7, loc='left')
fig.tight_layout(); fig.savefig(O / 'F6_examplesA.png'); plt.close(fig)

# ---------------- F7 Branch B composition ----------------
pb = pd.read_csv(P / 'infill/claude_labels_all.csv').claude_label.value_counts()
ob = pd.read_csv(C / 'infill_openbuildings.csv').set_index('id').existing.to_dict()
sm = pd.read_csv(C / 'infill_check/claude_labels.csv'); sm['ex'] = sm.id.map(ob)
fu = pd.read_csv(C / 'infill_check/full/claude_labels.csv').claude_label.value_counts()
groups = [('Pilot 6 villages\n(all 329)', pb), ('Towns: new list\n(sample 216)', sm[sm.ex == 0].claude_label.value_counts()),
          ('Towns: repaint list\n(sample 60)', sm[sm.ex == 1].claude_label.value_counts()), ('Towns: new list\n(full check 490)', fu)]
cats = [('NEW', K), ('CLR', G1), ('RENO', G2), ('NC', G3), ('VEG', '#f0f0f0'), ('UNSURE', 'white')]
fig, ax = plt.subplots(figsize=(7.2, 2.4)); left = np.zeros(len(groups))
for cat, col in cats:
    v = np.array([s.get(cat, 0) / s.sum() for _, s in groups])
    ax.barh(range(len(groups))[::-1], v, left=left, color=col, edgecolor=K, lw=0.4, height=0.6, label=cat)
    for i, (vv, ll) in enumerate(zip(v, left)):
        if vv > 0.06: ax.text(ll + vv / 2, len(groups) - 1 - i, f'{vv:.0%}', ha='center', va='center', fontsize=7, color='white' if col in (K, G1) else K)
    left += v
ax.set_yticks(range(len(groups))[::-1]); ax.set_yticklabels([n for n, _ in groups], fontsize=7.5); ax.set_xlim(0, 1)
ax.set_xlabel('share of visually checked Branch B patches'); ax.legend(ncol=6, fontsize=7, frameon=False, loc='upper center', bbox_to_anchor=(0.5, 1.22))
fig.savefig(O / 'F7_branchB.png'); plt.close(fig)

# ---------------- F8 Branch B examples ----------------
fl = pd.read_csv(C / 'infill_check/full/claude_labels.csv')
ex = [(r.id, r.claude_label) for lab in ('NEW', 'RENO') for r in fl[fl.claude_label == lab].head(2).itertuples()]
fig, axs = plt.subplots(2, 2, figsize=(7.4, 3.4))
for ax, (i, lab) in zip(axs.flat, ex):
    ax.imshow(Image.open(C / f'infill_check/full/cards/{i}.jpg').convert('RGB')); ax.axis('off'); ax.set_title(f'{lab}: {i}', fontsize=7, loc='left')
fig.tight_layout(); fig.savefig(O / 'F8_examplesB.png'); plt.close(fig)
print('figures in', O)
