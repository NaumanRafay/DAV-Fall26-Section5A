import json, numpy as np, pandas as pd, matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
D = './data'; O = './figures'
p = pd.read_csv(f'{D}/trusted_feeder_plan.csv'); fm = pd.read_csv(f'{D}/feeder_month.csv'); comp = pd.read_csv(f'{D}/strategy_comparison.csv', index_col=0)
RC = {'Central': '#1f77b4', 'Industrial': '#7f7f7f', 'Suburban': '#ff7f0e', 'Rural': '#2ca02c'}
plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False, 'figure.dpi': 160, 'font.family': 'DejaVu Sans'})
# 1 workflow
fig, ax = plt.subplots(figsize=(13.6, 4.4)); ax.axis('off'); ax.set_xlim(0, 13.4); ax.set_ylim(0, 4.4)
def box(x, y, w, h, t, c, fs=7.0, bold_first=True):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.03', fc=c, ec='#333', lw=1))
    L = t.split('\n'); ax.text(x + w / 2, y + h - 0.12, L[0], ha='center', va='top', fontsize=fs + .6, weight='bold')
    ax.text(x + w / 2, y + h - 0.42, '\n'.join(L[1:]), ha='center', va='top', fontsize=fs, linespacing=1.35)
def arr(a, b): ax.add_patch(FancyArrowPatch(a, b, arrowstyle='-|>', mutation_scale=11, color='#333', lw=1.2))
ax.text(0.05, 4.25, 'CityLight analytics workflow (all stages read one trusted dataset)', fontsize=12, weight='bold', va='center')
box(0.05, 1.6, 1.5, 2.2, 'RAW FILES\nfeeder_register\nenergy_records\nbilling_records\noutage_logs\nfield_notes\n(5 CSV, unchecked)', '#e8f1fa')
steps = [('1 AUDIT + CLEAN\nnames -> feeder_id\n97 duplicate rows out\nkWh / kW / kVA units\nDD/MM and ISO dates\nsign, blanks, impossible\nbilled > supplied\nfield-note flags\nlogged: 27 rules', '#fff4d6'),
         ('2 ENGINEER\nfeeder-month table\n11 features:\nloss %, collection,\nunplanned hours,\nloading, 6-month trend,\nRs at stake, priority', '#e4f4e4'),
         ('3 TEST\nSpearman + permutation\nwithin-region checks\nregional spread\nsuspicious readings:\nerror vs warning', '#e4f4e4'),
         ('4 INVEST\nRs 100m budget (MILP)\nreliability, equity,\nneed rules\nSM / CP never together\nlow / mid / high case', '#fde4e4'),
         ('5 STRESS-TEST\n3 alternative plans\nMonte Carlo, 5,000 runs\nuniform tariff rerun\nCanal Oct removed\nrule thresholds varied', '#fde4e4')]
x = 1.95
for t, c in steps:
    box(x, 1.6, 1.75, 2.2, t, c); arr((x - 0.4, 2.7), (x, 2.7)); x += 2.05
arr((1.55, 2.7), (1.95, 2.7))
box(12.25, 1.6, 1.1, 2.2, 'EXPORT\ntrusted_\nfeeder_plan\n.csv', '#e6e0f5'); arr((x - 0.4, 2.7), (12.25, 2.7))
box(8.9, 0.05, 1.9, 0.95, 'STAGE 2\nBI dashboard', '#e6e0f5'); box(11.1, 0.05, 2.0, 0.95, 'STAGE 3\nPublic web visual', '#e6e0f5')
arr((12.8, 1.6), (12.1, 1.0)); arr((12.8, 1.6), (9.9, 1.0))
ax.text(0.05, 0.45, 'Re-run: 01_clean_and_features.py -> 02_analysis_and_plan.py -> 03_figures.py', fontsize=8, style='italic')
fig.savefig(f'{O}/fig1_workflow.png', bbox_inches='tight'); plt.close()
# 2 regional spread
fig, axs = plt.subplots(1, 2, figsize=(10, 4.2)); order = ['Central', 'Industrial', 'Suburban', 'Rural']
for ax, col, ttl, inv in ((axs[0], 'loss_pct', 'Energy lost (% of supplied)', False), (axs[1], 'collection_rate', 'Bills paid (% of billed)', False)):
    for i, r in enumerate(order):
        g = p[p.region == r]; x = i + np.random.default_rng(1).uniform(-.18, .18, len(g)); ax.scatter(x, g[col] * 100, c=RC[r], s=36, alpha=.85, ec='white')
        ax.hlines(g[col].mean() * 100, i - .32, i + .32, color='k', lw=2)
        for _, rr in g.nlargest(1, 'loss_pct' if col == 'loss_pct' else 'priority_score').iterrows(): pass
    ex = p.nlargest(1, 'loss_pct') if col == 'loss_pct' else p.nsmallest(1, 'collection_rate')
    for _, rr in pd.concat([p.nlargest(2, 'loss_pct'), p[p.feeder_id.isin(['F18'])]]).iterrows() if col == 'loss_pct' else pd.concat([p.nsmallest(2, 'collection_rate'), p[p.feeder_id.isin(['F18'])]]).iterrows():
        ax.annotate(rr.feeder_name.replace(' Feeder', ''), (order.index(rr.region), rr[col] * 100), xytext=(8, 4), textcoords='offset points', fontsize=8)
    ax.set_xticks(range(4)); ax.set_xticklabels(order); ax.set_title(ttl, fontsize=10, loc='left'); ax.set_ylim(0 if col == 'loss_pct' else 60, 40 if col == 'loss_pct' else 100)
axs[0].set_ylabel('Each dot = one feeder, bar = regional average')
fig.suptitle('Regional averages hide a 2-3x spread between feeders in the same region', x=0.01, ha='left', fontsize=11, weight='bold'); fig.tight_layout(); fig.savefig(f'{O}/fig2_regional_spread.png'); plt.close()
# 3 scatters
fig, axs = plt.subplots(1, 2, figsize=(10, 4.2)); s = json.load(open(f'{D}/analysis_summary.json'))['S']
for r in order:
    g = p[p.region == r]
    axs[0].scatter(g.loading_ratio * 100, g.overload_outage_h, c=RC[r], label=r, s=40, ec='white'); axs[1].scatter(g.loss_pct * 100, (1 - g.collection_rate) * 100, c=RC[r], s=40, ec='white')
axs[0].axvline(100, color='k', ls='--', lw=.8); axs[0].text(100.5, axs[0].get_ylim()[1] * .92, 'at capacity', fontsize=8)
axs[0].set_xlabel('Peak load as % of usable capacity'); axs[0].set_ylabel('Overload-outage hours (year)'); axs[0].set_title(f"Overload and outages: rho = {s['overload_vs_outage'][0]:.2f}", loc='left', fontsize=10)
axs[1].set_xlabel('Energy lost (%)'); axs[1].set_ylabel('Bills unpaid (%)'); axs[1].set_title(f"Losses and non-payment: rho = {s['loss_vs_nonpay'][0]:.2f}", loc='left', fontsize=10)
axs[0].legend(frameon=False, fontsize=8); fig.suptitle('Both relationships are strong, and hold inside every region. They show association, not cause.', x=0.01, ha='left', fontsize=11, weight='bold'); fig.tight_layout(); fig.savefig(f'{O}/fig3_relationships.png'); plt.close()
# 4 monthly loss by region
m = fm[fm.loss_valid.fillna(False)].groupby(['region', 'month_n']).apply(lambda g: 1 - g.energy_billed.sum() / g.energy_supplied.sum(), include_groups=False).unstack(0) * 100
fig, ax = plt.subplots(figsize=(7.5, 3.6))
for r in order: ax.plot(m.index, m[r], color=RC[r], lw=2.2 if r == 'Rural' else 1.5, label=r, marker='o', ms=3)
ax.set_xticks(range(1, 13)); ax.set_xticklabels(list('JFMAMJJASOND')); ax.set_ylabel('Energy lost (%)'); ax.legend(frameon=False, ncol=4, fontsize=8, loc='upper left'); ax.set_ylim(0, 45)
ax.set_title('Rural losses rise by about 6 points in the second half; other regions stay flat', loc='left', fontsize=10, weight='bold'); fig.tight_layout(); fig.savefig(f'{O}/fig4_monthly_loss.png'); plt.close()
# 5 priority heatmap top 15
t = p.nsmallest(15, 'priority_rank'); cols = [('loss_pct', 'Energy lost', 100, '%'), ('nonpay', 'Unpaid', 100, '%'), ('unplanned_outage_h', 'Outage hrs', 1, ''), ('loading_ratio', 'Loading', 100, '%')]
p['nonpay'] = 1 - p.collection_rate; t = p.nsmallest(15, 'priority_rank')
M = np.array([[ (p[c].rank(pct=True)[i]) for c, *_ in cols] for i in t.index]); fig, ax = plt.subplots(figsize=(7.5, 5.2)); ax.imshow(M, cmap='Reds', vmin=.2, vmax=1, aspect='auto')
for i, (idx, r) in enumerate(t.iterrows()):
    for j, (c, nm, mult, u) in enumerate(cols): ax.text(j, i, f'{r[c] * mult:.0f}{u}', ha='center', va='center', fontsize=8, color='white' if M[i, j] > .75 else 'black')
ax.set_xticks(range(4)); ax.set_xticklabels([c[1] for c in cols]); ax.xaxis.tick_top()
ax.set_yticks(range(15)); ax.set_yticklabels([f"{r.priority_rank}. {r.feeder_name.replace(' Feeder', '')} ({r.region[:3]})" + (' *' if r.selected else '') for _, r in t.iterrows()], fontsize=8)
ax.set_title('Top 15 feeders by need (darker = worse relative to all 40). * = funded', fontsize=10, weight='bold', loc='left', pad=22); fig.tight_layout(); fig.savefig(f'{O}/fig5_priority.png'); plt.close()
# 6 plan + strategy
sel = p[p.selected].sort_values('cost_m', ascending=False); fig, axs = plt.subplots(1, 2, figsize=(10.5, 4.2), gridspec_kw={'width_ratios': [1.1, 1]})
OC = {'AT': '#d62728', 'TU': '#1f77b4', 'SM': '#9467bd', 'CP': '#8c564b'}; ax = axs[0]
for i, (_, r) in enumerate(sel.iterrows()):
    left = 0
    for o in r.options.split('+'):
        c = {'AT': 12, 'TU': 15, 'SM': 8, 'CP': 3}[o]; ax.barh(i, c, left=left, color=OC[o], ec='white'); ax.text(left + c / 2, i, o, ha='center', va='center', color='white', fontsize=8); left += c
ax.set_yticks(range(len(sel))); ax.set_yticklabels([n.replace(' Feeder', '') for n in sel.feeder_name], fontsize=8); ax.invert_yaxis(); ax.set_xlabel('Rs million (total 100)'); ax.set_title('Where the Rs 100m goes', loc='left', fontsize=10, weight='bold')
ax = axs[1]; st = comp.rename(index=lambda x: x.split(':')[0].replace('Recommended (balanced)', 'Recommended')); names = ['Recommended', 'Alt 1', 'Alt 2', 'Alt 3']
x = np.arange(4); mid = comp.benefit_mid_m.values; ax.bar(x, mid, color=['#2ca02c', '#bbbbbb', '#bbbbbb', '#bbbbbb'], yerr=[mid - comp.benefit_lo_m.values, comp.benefit_hi_m.values - mid], capsize=3)
for i in range(4): ax.text(i, comp.benefit_hi_m.values[i] + 6, f"{comp.cons_hours_avoided_mid.values[i] / 1000:.0f}k h", ha='center', fontsize=8)
ax.set_xticks(x); ax.set_xticklabels(['Recom-\nmended', 'Finance-\nfirst', 'Engineering-\nfirst', 'Spread\nthin']); ax.set_ylabel('Annual cash benefit, Rs m (bars = low-high)'); ax.set_title('Cash benefit vs reliability\n(label = consumer-outage-hours avoided)', loc='left', fontsize=10, weight='bold')
fig.tight_layout(); fig.savefig(f'{O}/fig6_plan.png'); plt.close(); print('ok')
