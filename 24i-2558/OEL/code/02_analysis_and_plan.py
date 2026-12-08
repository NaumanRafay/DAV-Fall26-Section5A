"""CityLight Stage 1b: statistics, investment optimisation, scenarios, exports. Run after 01_*.py"""
import itertools, json, numpy as np, pandas as pd
from scipy import stats
D = './data'
f = pd.read_csv(f'{D}/feeder_features.csv'); fm = pd.read_csv(f'{D}/feeder_month.csv')
rng = np.random.default_rng(42)
OPT = {'AT': dict(cost=12, lo=.30, hi=.50), 'TU': dict(cost=15, lo=.45, hi=.70), 'SM': dict(cost=8, lo=.35, hi=.60), 'CP': dict(cost=3, lo=.10, hi=.25)}
BUDGET = 100
f['avg_kw'] = f.supplied_kwh / f.supplied_kwh.sum() * 0 + f.supplied_kwh / (8760 * (fm.groupby('feeder_id').loss_valid.sum().values / 12))  # supply is summed over valid months only
f['rs_per_outage_hour'] = f.avg_kw * f.avg_tariff_rs_kwh * f.collection_rate
f['cons_hours_overload'] = f.overload_outage_h * f.consumer_count

def benefit(df, opt, e, tariff=None, collapse=None):
    """annual benefit (Rs) and consumer-hours avoided for option opt at effectiveness fraction e (scalar or Series)"""
    t = df.avg_tariff_rs_kwh if tariff is None else tariff
    if opt == 'AT': return df.unbilled_kwh_annual * t * df.collection_rate * e, 0 * df.consumer_count
    if opt == 'TU': return df.overload_outage_h * e * df.avg_kw * t * df.collection_rate, df.cons_hours_overload * e
    if opt == 'SM' or opt == 'CP': return df.unpaid_rs_annual * e, 0 * df.consumer_count
f['unbilled_kwh_annual'] = f.unbilled_kwh * 12 / fm.groupby('feeder_id').loss_valid.sum().values

COMBOS = [c for a in (0, 1) for b in (0, 1) for c in ('', 'SM', 'CP') for c in [tuple(x for x in (['AT'] if a else []) + (['TU'] if b else []) + ([c] if c else []))]]
def combo_value(df, combo, level, tariff=None):
    key = {'lo': 'lo', 'mid': None, 'hi': 'hi'}[level]; rs = 0 * df.consumer_count; ch = 0 * df.consumer_count
    for o in combo:
        e = (OPT[o]['lo'] + OPT[o]['hi']) / 2 if key is None else OPT[o][key]
        r, h = benefit(df, o, e, tariff); rs = rs + r; ch = ch + h
    return rs, ch
from scipy.optimize import milp, LinearConstraint, Bounds
REL_SHARE = 0.10      # reliability rule: avoid >=10% of network overload consumer-hours (mid effectiveness)
MUST_FUND = 5         # need rule 2: the 5 highest-priority feeders must each get at least one option
ELIG_RANK = 20        # need rule: only feeders in the worst 20 of 40 by priority score are eligible
EQ_FLOOR = 0.5        # equity rule: each region's spend >= 50% of its share of total need
def solve(df, tariff=None, constrained=True, rel_share=REL_SHARE, elig_rank=ELIG_RANK, budget=BUDGET):
    n = len(df); K = len(COMBOS); cost = np.array([sum(OPT[o]['cost'] for o in c) for c in COMBOS])
    val = np.zeros((n, K)); ch = np.zeros((n, K))
    for i in range(n):
        row = df.iloc[[i]]
        for k, c in enumerate(COMBOS):
            rs, h = combo_value(row, c, 'mid', tariff.iloc[[i]] if tariff is not None else None); val[i, k] = float(rs.iloc[0]); ch[i, k] = float(h.iloc[0])
    N = n * K; ix = lambda i, k: i * K + k
    A, lo, hi = [], [], []
    r = np.zeros(N)
    for i in range(n):
        for k in range(K): r[ix(i, k)] = cost[k]
    A.append(r); lo.append(0); hi.append(budget)
    for i in range(n):
        r = np.zeros(N); r[i * K:(i + 1) * K] = 1; A.append(r); lo.append(1); hi.append(1)
    ub = np.ones(N)
    if constrained:
        r = np.zeros(N)
        for i in range(n):
            for k in range(K): r[ix(i, k)] = ch[i, k]
        A.append(r); lo.append(rel_share * df.cons_hours_overload.sum()); hi.append(np.inf)
        need = df.priority_score / df.priority_score.sum()
        for reg_ in df.region.unique():
            r = np.zeros(N)
            for i in range(n):
                if df.region.iloc[i] == reg_:
                    for k in range(K): r[ix(i, k)] = cost[k]
            A.append(r); lo.append(EQ_FLOOR * need[df.region == reg_].sum() * budget); hi.append(np.inf)
        for i in range(n):
            if df.priority_rank.iloc[i] > elig_rank:
                for k in range(1, K): ub[ix(i, k)] = 0
            if df.priority_rank.iloc[i] <= MUST_FUND: ub[ix(i, 0)] = 0   # combo 0 is the empty combo
    c_obj = -val.reshape(-1)
    res = milp(c_obj, constraints=LinearConstraint(np.array(A), lo, hi), integrality=np.ones(N), bounds=Bounds(0, ub))
    if res.x is None: return None
    x = res.x.reshape(n, K).argmax(axis=1)
    return {df.feeder_id.iloc[i]: COMBOS[x[i]] for i in range(n)}
def evaluate(df, plan):
    out = []
    for _, r in df.iterrows():
        c = plan.get(r.feeder_id, ()); row = {'feeder_id': r.feeder_id, 'options': '+'.join(c), 'cost_m': sum(OPT[o]['cost'] for o in c)}
        for lv in ('lo', 'mid', 'hi'):
            rs, ch = combo_value(df[df.feeder_id == r.feeder_id], c, lv); row[f'benefit_{lv}'] = float(rs.iloc[0]); row[f'ch_avoided_{lv}'] = float(ch.iloc[0])
        out.append(row)
    return pd.DataFrame(out)
def summary(ev):
    s = ev[ev.cost_m > 0]; cost = s.cost_m.sum() * 1e6; r = dict(feeders=len(s), spend_m=s.cost_m.sum())
    for lv in ('lo', 'mid', 'hi'):
        b = s[f'benefit_{lv}'].sum(); r[f'benefit_{lv}_m'] = b / 1e6; r[f'payback_{lv}_yrs'] = cost / b if b else np.nan; r[f'cons_hours_avoided_{lv}'] = s[f'ch_avoided_{lv}'].sum()
    return r

# ---------- A. Statistics ----------
S = {}
def perm_rho(x, y, n=10000):
    r0 = stats.spearmanr(x, y)[0]; null = [stats.spearmanr(x, rng.permutation(y))[0] for _ in range(n)]
    ci = np.percentile([stats.spearmanr(*zip(*[(x.iloc[i], y.iloc[i]) for i in rng.integers(0, len(x), len(x))]))[0] for _ in range(2000)], [2.5, 97.5])
    return r0, (np.sum(np.abs(null) >= abs(r0)) + 1) / (n + 1), ci
S['overload_vs_outage'] = perm_rho(f.loading_ratio, f.overload_outage_h)
S['loading_vs_all_unplanned'] = perm_rho(f.loading_ratio, f.unplanned_outage_h)
f['nonpay'] = 1 - f.collection_rate
S['loss_vs_nonpay'] = perm_rho(f.loss_pct, f.nonpay)
S['within_region'] = {r: dict(loss_nonpay=stats.spearmanr(g.loss_pct, g.nonpay)[0], load_overload=stats.spearmanr(g.loading_ratio, g.overload_outage_h)[0]) for r, g in f.groupby('region')}
# causes of outages
ou = pd.read_csv(f'{D}/clean_outages.csv'); S['cause_share'] = (ou.groupby('cause').hours.sum() / ou.hours.sum()).round(3).to_dict()
# Kruskal across regions (do region averages differ) and spread within region
S['kruskal_loss'] = stats.kruskal(*[g.loss_pct for _, g in f.groupby('region')])[1]
S['spread'] = f.groupby('region').agg(loss_mean=('loss_pct', 'mean'), loss_min=('loss_pct', 'min'), loss_max=('loss_pct', 'max'), coll_mean=('collection_rate', 'mean'), coll_min=('collection_rate', 'min'), coll_max=('collection_rate', 'max')).round(3).to_dict('index')
# rural H2 jump
S['rural_trend_pp_mean'] = f[f.region == 'Rural'].loss_trend_pp.mean(); S['other_trend_pp_mean'] = f[f.region != 'Rural'].loss_trend_pp.mean()
S['rural_trend_p'] = stats.mannwhitneyu(f[f.region == 'Rural'].loss_trend_pp, f[f.region != 'Rural'].loss_trend_pp)[1]

# ---------- B. Trouble typology ----------
q = lambda c, p: f[c].quantile(p)
f['t_loss'] = f.loss_pct >= q('loss_pct', .75); f['t_pay'] = f.nonpay >= q('nonpay', .75)
f['t_rel'] = f.unplanned_outage_h >= q('unplanned_outage_h', .75); f['t_load'] = f.loading_ratio >= 1.0
f['trouble_types'] = f.apply(lambda r: ' + '.join([n for n, k in (('Losses', 'tl'), ('Non-payment', 'tp'), ('Outages', 'tr'), ('Overload', 'tld')) if r['t_' + {'tl': 'loss', 'tp': 'pay', 'tr': 'rel', 'tld': 'load'}[k]]]) or 'None above threshold', axis=1)

# ---------- C. Plan + alternatives + robustness ----------
plans = {}
plans['Recommended (balanced)'] = solve(f)
plans['Alt 1: Finance-first (Rs only)'] = solve(f, constrained=False)
top_over = f.sort_values('overload_outage_h', ascending=False).feeder_id.tolist()
plans['Alt 2: Engineering-first (upgrades only)'] = {fid: ('TU',) for fid in top_over[:6]}
plans['Alt 2: Engineering-first (upgrades only)'].update({fid: ('CP',) for fid in f.sort_values('priority_score', ascending=False).feeder_id if fid not in top_over[:6]} and {})
cp_rank = [x for x in f.sort_values('priority_score', ascending=False).feeder_id if x not in top_over[:6]][:3]   # 6x15=90 + 3x3=9
plans['Alt 2: Engineering-first (upgrades only)'].update({x: ('CP',) for x in cp_rank})
plans['Alt 3: Spread thin (community programme)'] = {fid: ('CP',) for fid in f.sort_values('priority_score', ascending=False).feeder_id[:33]}
comp = []
for k, p in plans.items():
    ev = evaluate(f, p); r = summary(ev); r['strategy'] = k; comp.append(r)
comp = pd.DataFrame(comp).set_index('strategy')
rec = evaluate(f, plans['Recommended (balanced)'])
# robustness
rob = {}
rob['uniform_tariff'] = set(k for k, v in solve(f, tariff=pd.Series(f.avg_tariff_rs_kwh.mean(), index=f.index)).items() if v)
rob['rel_share_8pct'] = set(k for k, v in solve(f, rel_share=.08).items() if v); rob['rel_share_16pct'] = set(k for k, v in solve(f, rel_share=.16).items() if v)
rob['top25_eligible'] = set(k for k, v in solve(f, elig_rank=25).items() if v)
sel = set(k for k, v in plans['Recommended (balanced)'].items() if v)
rob_tbl = {k: dict(overlap=len(sel & v), size=len(v)) for k, v in rob.items()}
# Canal Oct unchecked reading removed
fm2 = fm.copy(); fm2.loc[(fm2.feeder_id == 'F31') & (fm2.month == '2025-10'), 'loss_valid'] = False
sup = fm2[fm2.loss_valid].groupby('feeder_id'); f2 = f.copy(); idx = f2.feeder_id == 'F31'
v = fm2[(fm2.feeder_id == 'F31') & fm2.loss_valid]; f2.loc[idx, 'unbilled_kwh_annual'] = (v.energy_supplied.sum() - v.energy_billed.sum()) * 12 / len(v)
f2.loc[idx, 'loss_pct'] = 1 - v.energy_billed.sum() / v.energy_supplied.sum()
sel2 = set(k for k, vv in solve(f2).items() if vv); rob_tbl['canal_oct_excluded'] = dict(overlap=len(sel & sel2), size=len(sel2), canal_selected_before='F31' in sel, canal_selected_after='F31' in sel2)
# Monte Carlo (systematic effectiveness uncertainty: one draw per option per run)
cost = rec.cost_m.sum() * 1e6; sims = []
chosen = plans['Recommended (balanced)']
for _ in range(5000):
    eff = {o: rng.uniform(OPT[o]['lo'], OPT[o]['hi']) for o in OPT}; tot = 0
    for fid, c in chosen.items():
        row = f[f.feeder_id == fid]
        for o in c: tot += float(benefit(row, o, eff[o])[0].iloc[0])
    sims.append(tot)
sims = np.array(sims); mc = dict(p5=np.percentile(sims, 5) / 1e6, p50=np.median(sims) / 1e6, p95=np.percentile(sims, 95) / 1e6, p_payback_le_2y=float((cost / sims <= 2).mean()), p_payback_le_3y=float((cost / sims <= 3).mean()))

# ---------- D. Export: trusted dataset for stages 2 & 3 ----------
plan = f.merge(rec, on='feeder_id')
plan['selected'] = plan.cost_m > 0
def eff_mid(o): return (OPT[o]['lo'] + OPT[o]['hi']) / 2
for lv, k in (('lo', 'lo'), ('mid', None), ('hi', 'hi')):
    el, ec, eu, eo = [], [], [], []
    for _, r in plan.iterrows():
        c = r.options.split('+') if r.options else []
        e = lambda o: eff_mid(o) if k is None else OPT[o][k]
        L = r.loss_pct * (1 - e('AT')) if 'AT' in c else r.loss_pct
        unp = r.unpaid_rs_annual; ub = r.billed_rs
        rec_u = sum(e(o) for o in c if o in ('SM', 'CP')); C = 1 - (1 - r.collection_rate) * (1 - rec_u)
        ov = r.overload_outage_h * (1 - e('TU')) if 'TU' in c else r.overload_outage_h
        el.append(L); ec.append(C); eu.append(r.unplanned_outage_h - r.overload_outage_h + ov)
    plan[f'exp_loss_pct_{lv}'] = el; plan[f'exp_collection_{lv}'] = ec; plan[f'exp_unplanned_h_{lv}'] = eu
plan['payback_mid_yrs'] = np.where(plan.selected, plan.cost_m * 1e6 / plan.benefit_mid.replace(0, np.nan), np.nan)
plan['payback_lo_yrs'] = np.where(plan.selected, plan.cost_m * 1e6 / plan.benefit_lo.replace(0, np.nan), np.nan)
plan['payback_hi_yrs'] = np.where(plan.selected, plan.cost_m * 1e6 / plan.benefit_hi.replace(0, np.nan), np.nan)
NAMES = {'AT': 'anti-theft cabling', 'TU': 'transformer upgrade', 'SM': 'smart metering', 'CP': 'community recovery programme'}
def why(r):
    facts = f"loses {r.loss_pct:.0%} of supplied energy, collects {r.collection_rate:.0%} of bills, {r.unplanned_outage_h:.0f} unplanned outage hours, transformer at {r.loading_ratio:.0%} of capacity"
    if r.selected: return f"Selected for {' + '.join(NAMES[o] for o in r.options.split('+'))}. This feeder {facts}. Need rank {r.priority_rank} of 40; it gives a strong return per rupee."
    return f"Not funded in this round. This feeder {facts}. Need rank {r.priority_rank} of 40; the budget could not cover every feeder, and funded feeders offered more benefit per rupee. This is not a judgement on its residents."
plan['reason'] = plan.apply(why, axis=1)
plan.to_csv(f'{D}/trusted_feeder_plan.csv', index=False)
comp.to_csv(f'{D}/strategy_comparison.csv')
def _j(o):
    if isinstance(o, (np.floating, np.integer)): return float(o)
    if isinstance(o, (set, tuple, np.ndarray)): return list(o)
    return str(o)
json.dump(dict(S=S, rob=rob_tbl, mc=mc, sel=sorted(sel), ), open(f'{D}/analysis_summary.json', 'w'), indent=1, default=_j)
pd.set_option('display.width', 250)
print(json.dumps(S, indent=1, default=_j)); print(rob_tbl); print(mc)
print(comp.round(2).T.to_string())
print(plan[plan.selected][['feeder_id', 'feeder_name', 'region', 'trouble_types', 'options', 'cost_m', 'benefit_lo', 'benefit_mid', 'benefit_hi', 'payback_mid_yrs', 'priority_rank']].round(2).to_string())
print(plan.groupby('region').agg(spend=('cost_m', 'sum'), n=('selected', 'sum'), need=('priority_score', 'sum')).assign(need_share=lambda d: d.need / d.need.sum(), spend_share=lambda d: d.spend / d.spend.sum()).round(2))
print(f[['feeder_id', 'trouble_types']].trouble_types.value_counts())
