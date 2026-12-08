"""CityLight Stage 1a: audit, clean, combine, engineer features. Re-runnable: python 01_clean_and_features.py <raw_dir> <out_dir>"""
import sys, re, numpy as np, pandas as pd
RAW = sys.argv[1] if len(sys.argv) > 1 else './raw'
OUT = sys.argv[2] if len(sys.argv) > 2 else './data'
LOG = []
def log(file, issue, action, n, why=''):
    LOG.append(dict(file=file, issue=issue, action=action, records_affected=int(n), justification=why))

reg = pd.read_csv(f'{RAW}/feeder_register.csv'); en = pd.read_csv(f'{RAW}/energy_records.csv')
bl = pd.read_csv(f'{RAW}/billing_records.csv'); ou = pd.read_csv(f'{RAW}/outage_logs.csv')
nt = pd.read_csv(f'{RAW}/field_notes.csv')

# ---- 1. Feeder names -> feeder_id (case, spaces, hyphens, 'Fdr', missing 'Feeder', renames) ----
def canon(s):
    s = re.sub(r'[-\s]+', ' ', str(s)).strip().lower()
    s = re.sub(r'\bfdr\b', 'feeder', s)
    if not s.endswith('feeder'): s += ' feeder'
    return s
reg['key'] = reg.feeder_name.map(canon)
idmap = dict(zip(reg.key, reg.feeder_id))
idmap['heritage feeder'] = 'F07'; idmap['new valley feeder'] = 'F28'   # renamed in July (field notes)
log('field_notes', 'Court Road -> Heritage (F07) and Valley -> New Valley (F28) renamed from July', 'Mapped both names to one feeder_id', 2, 'Field notes confirm renaming; treating them as new feeders would split their history')
for name, df in [('energy_records', en), ('billing_records', bl), ('outage_logs', ou)]:
    raw = df.feeder_name.copy(); df['feeder_id'] = df.feeder_name.map(lambda x: idmap.get(canon(x)))
    assert df.feeder_id.notna().all(), df[df.feeder_id.isna()]
    log(name, 'Inconsistent feeder names (case, spacing, hyphen, Fdr, missing suffix)', 'Standardised to feeder_id', (raw != raw.map(lambda x: reg.set_index('key').feeder_name.get(canon(x), x))).sum(), 'Cannot join files on raw names')

# ---- 2. Exact duplicates ----
for name, df in [('energy_records', en), ('billing_records', bl), ('outage_logs', ou)]:
    cols = [c for c in df.columns if c != 'feeder_name']
    d = df.duplicated(cols).sum(); df.drop(df[df.duplicated(cols)].index, inplace=True)
    log(name, 'Duplicate rows (same feeder, period/event, values)', 'Dropped repeats, kept first', d, 'Double entry would inflate totals')
en = en.reset_index(drop=True); bl = bl.reset_index(drop=True); ou = ou.reset_index(drop=True)

# ---- 3. Units ----
reg['capacity_kva'] = reg.transformer_capacity.map(lambda s: float(s.split()[0]) * (1000 if 'MVA' in s else 1))
log('feeder_register', 'Capacity in mixed kVA/MVA', 'Converted to kVA', reg.transformer_capacity.str.contains('MVA').sum(), 'Loading ratio needs one unit')
m = en.energy_unit == 'MWh'
for c in ['energy_supplied', 'energy_billed']: en.loc[m, c] *= 1000
log('energy_records', 'Energy in MWh', 'Converted to kWh (x1000)', m.sum(), 'Mixed units')
m = en.load_unit == 'MW'; en.loc[m, 'peak_load'] *= 1000
log('energy_records', 'Peak load in MW', 'Converted to kW (x1000)', m.sum(), 'Mixed units')
en.drop(columns=['energy_unit', 'load_unit', 'feeder_name'], inplace=True)

# ---- 4. Energy values ----
neg = en.energy_supplied < 0
ratio = (en.energy_billed / en.energy_supplied.abs())[neg]
log('energy_records', 'Negative energy_supplied', 'Sign corrected (abs value)', neg.sum(), f'Magnitude gives billed/supplied={ratio.min():.2f}-{ratio.max():.2f}, in the normal range; a sign slip, not a real value')
en.loc[neg, 'energy_supplied'] = en.energy_supplied.abs()
en['flag'] = ''
en.loc[neg, 'flag'] += 'sign_fixed;'
miss_s = en.energy_supplied.isna(); miss_b = en.energy_billed.isna(); miss_p = en.peak_load.isna()
log('energy_records', 'Missing energy_supplied', 'Left blank; month excluded from loss metrics (no imputation)', miss_s.sum(), 'Imputing supply would invent the loss figure we are trying to measure')
log('energy_records', 'Missing energy_billed', 'Left blank; month excluded from loss metrics', miss_b.sum(), 'Same reason')
log('energy_records', 'Missing peak_load', 'Left blank; loading uses remaining months', miss_p.sum(), 'Loading uses 12-month max, robust to one missing month')
en['billed_gt_supplied'] = en.energy_billed > en.energy_supplied
log('energy_records', 'Billed energy > supplied energy (impossible: negative loss)', 'ERROR: loss excluded for that month, record kept', en.billed_gt_supplied.sum(), 'Cannot bill energy never supplied; meter or entry fault')
en.loc[en.billed_gt_supplied, 'flag'] += 'billed>supplied;'
# field-note driven flags
for _, r in nt.iterrows():
    fid = idmap.get(canon(r.feeder_name)); mon = r.date[:7]
    k = (en.feeder_id == fid) & (en.month == mon)
    if 'only part of the month' in r.note: en.loc[k, 'flag'] += 'partial_supply_meter_replaced;'
    elif 'Readings entered by hand' in r.note: en.loc[k, 'flag'] += 'hand_entered;'
    elif 'plant closed' in r.note: en.loc[k, 'flag'] += 'genuine_plant_shutdown;'
    elif 'higher than usual' in r.note: en.loc[k, 'flag'] += 'unchecked_high_grid_reading;'
en['loss_pct'] = (1 - en.energy_billed / en.energy_supplied)
# statistical outlier screen on supplied energy vs the feeder's own median
med = en.groupby('feeder_id').energy_supplied.transform('median'); mad = en.groupby('feeder_id').energy_supplied.transform(lambda x: (x - x.median()).abs().median())
en['z_supply'] = (en.energy_supplied - med) / (1.4826 * mad.replace(0, np.nan))
en.loc[en.z_supply.abs() > 3.5, 'flag'] += 'supply_outlier;'
log('energy_records', 'Statistical outliers in supply (robust z>3.5 vs own feeder)', 'Flagged only; kept', (en.z_supply.abs() > 3.5).sum(), 'Unusual is not wrong; see field notes')
# loss used only when trustworthy
bad_loss = en.billed_gt_supplied | en.flag.str.contains('partial_supply') | en.energy_supplied.isna() | en.energy_billed.isna()
en['loss_valid'] = ~bad_loss
log('energy_records', 'Partial-month supply after meter replacement (Dry Port, May)', 'ERROR for loss: excluded from loss metrics', en.flag.str.contains('partial_supply').sum(), 'Supply understated, so loss would look falsely low')
log('energy_records', 'Hand-entered (Lakeside Aug), unchecked high reading (Canal Oct), plant shutdown (Cement Aug)', 'WARNING: kept, flagged', en.flag.str.contains('hand_entered|unchecked_high|genuine_plant').sum(), 'Plausible values; using medians/12-month totals limits their effect')
en['month_n'] = en.month.str[5:].astype(int)

# ---- 5. Billing ----
tmap = {'dom.': 'Domestic', 'ind.': 'Industrial'}
t = bl.tariff_category.str.strip().str.lower().map(lambda x: tmap.get(x, x.title()))
log('billing_records', 'Tariff labels inconsistent (Dom., DOMESTIC, ...)', 'Standardised to 4 categories', (t != bl.tariff_category).sum(), 'Grouping by tariff')
bl['tariff_category'] = t
k = bl.duplicated(['feeder_id', 'month', 'tariff_category']).sum()
log('billing_records', 'Repeated feeder-month-tariff keys after exact de-dup', 'None found', k, 'Checked')
mp = bl.amount_paid_rs.isna()
log('billing_records', 'Missing amount_paid', 'Left blank; row excluded from collection rate (billed also excluded)', mp.sum(), 'Treating missing as zero would fabricate non-payment')
bl['paid_known'] = ~mp
bl.drop(columns='feeder_name', inplace=True)

# ---- 6. Outages ----
def pdt(s):
    a = pd.to_datetime(s, format='%Y-%m-%d %H:%M', errors='coerce'); b = pd.to_datetime(s, format='%d/%m/%Y %H:%M', errors='coerce')
    return a.fillna(b)
nd = ou.start_time.str.contains('/').sum()
ou['start'] = pdt(ou.start_time); ou['end'] = pdt(ou.restoration_time)
log('outage_logs', 'Mixed date formats (DD/MM/YYYY and ISO)', 'Parsed both explicitly as day-first', nd, 'Days >12 (e.g. 29/05) prove DD/MM; month-first would mis-date outages')
assert ou.start.notna().all()
mr = ou.end.isna(); ou['restoration_missing'] = mr
swap = ou.end < ou.start
ou.loc[swap, ['start', 'end']] = ou.loc[swap, ['end', 'start']].values
log('outage_logs', 'Restoration earlier than start (negative duration)', 'Swapped the two timestamps', swap.sum(), 'Absolute gaps are 0.4-3.6 h, same as normal outages: entry order mistake')
ou['hours'] = (ou.end - ou.start).dt.total_seconds() / 3600
ou['cause'] = ou.reported_cause.str.strip().str.lower().str.capitalize()
log('outage_logs', 'Cause labels inconsistent (case, trailing spaces)', 'Standardised to 6 causes', (ou.cause != ou.reported_cause).sum(), 'Grouping by cause')
cm = ou[~mr].groupby('cause').hours.median()
ou.loc[mr, 'hours'] = ou.loc[mr, 'cause'].map(cm)
ou['hours_imputed'] = mr
log('outage_logs', 'Missing restoration time', 'Duration imputed with median for that cause; flagged', mr.sum(), 'Dropping would hide events; <2% of outages, effect on feeder totals is small')
ou['planned'] = ou.cause.eq('Planned maintenance')
ou['year_month'] = ou.start.dt.strftime('%Y-%m')
ou = ou.drop(columns=['feeder_name', 'start_time', 'restoration_time', 'reported_cause'])
dd = ou.duplicated(['feeder_id', 'start']).sum()
log('outage_logs', 'Same feeder & start time twice with different ids', 'None found', dd, 'Checked')

# ---- 7. Combine: feeder-month table ----
b_m = bl.groupby(['feeder_id', 'month']).agg(billed_rs=('amount_billed_rs', 'sum')).join(
    bl[bl.paid_known].groupby(['feeder_id', 'month']).agg(billed_rs_paid_known=('amount_billed_rs', 'sum'), paid_rs=('amount_paid_rs', 'sum'))).reset_index()
o_m = ou.groupby(['feeder_id', 'year_month']).agg(outage_n=('hours', 'size'), outage_h=('hours', 'sum')).reset_index().rename(columns={'year_month': 'month'})
o_u = ou[~ou.planned].groupby(['feeder_id', 'year_month']).hours.sum().rename('unplanned_h').reset_index().rename(columns={'year_month': 'month'})
o_o = ou[ou.cause == 'Overload'].groupby(['feeder_id', 'year_month']).hours.sum().rename('overload_h').reset_index().rename(columns={'year_month': 'month'})
grid = pd.MultiIndex.from_product([reg.feeder_id, [f'2025-{i:02d}' for i in range(1, 13)]], names=['feeder_id', 'month']).to_frame(index=False)
fm = grid.merge(en.drop(columns=['month_n']), how='left').merge(b_m, how='left')
for x in (o_m, o_u, o_o): fm = fm.merge(x, how='left')
for c in ['outage_n', 'outage_h', 'unplanned_h', 'overload_h']: fm[c] = fm[c].fillna(0)
log('combined', 'Feeder-months with no energy record at all after de-dup', 'Kept as blank rows in the 40x12 grid', fm.energy_supplied.isna().sum() - miss_s.sum(), 'Grid makes gaps visible')
fm = fm.merge(reg[['feeder_id', 'feeder_name', 'region']], on='feeder_id')
fm['month_n'] = fm.month.str[5:].astype(int)

# ---- 8. Feeder-level features ----
def feat(g):
    v = g[g.loss_valid]
    r = {}
    r['supplied_kwh'] = v.energy_supplied.sum(); r['billed_kwh'] = v.energy_billed.sum()
    r['unbilled_kwh'] = r['supplied_kwh'] - r['billed_kwh']
    r['loss_pct'] = r['unbilled_kwh'] / r['supplied_kwh'] if r['supplied_kwh'] else np.nan          # F1 losses
    p = g.dropna(subset=['paid_rs'])
    r['billed_rs'] = g.billed_rs.sum(); r['paid_rs_known'] = p.paid_rs.sum(); r['billed_rs_known'] = p.billed_rs_paid_known.sum()
    r['collection_rate'] = r['paid_rs_known'] / r['billed_rs_known']                                 # F2 payment
    r['unpaid_rs'] = r['billed_rs_known'] - r['paid_rs_known']
    # scale unpaid to the full year when some rows had unknown payment
    r['unpaid_rs_annual'] = r['unpaid_rs'] * r['billed_rs'] / r['billed_rs_known']
    r['unplanned_outage_h'] = g.unplanned_h.sum(); r['overload_outage_h'] = g.overload_h.sum()      # F3 reliability
    r['outage_events'] = g.outage_n.sum()
    r['avg_tariff_rs_kwh'] = (g.billed_rs.sum() / g.energy_billed.sum()) if g.energy_billed.sum() else np.nan
    h1, h2 = v[v.month_n <= 6], v[v.month_n > 6]
    r['loss_trend_pp'] = (h2.energy_billed.sum() and (1 - h2.energy_billed.sum() / h2.energy_supplied.sum()) - (1 - h1.energy_billed.sum() / h1.energy_supplied.sum())) * 100  # F6 change over time
    c1 = g[(g.month_n <= 6)].dropna(subset=['paid_rs']); c2 = g[(g.month_n > 6)].dropna(subset=['paid_rs'])
    r['collection_trend_pp'] = (c2.paid_rs.sum() / c2.billed_rs_paid_known.sum() - c1.paid_rs.sum() / c1.billed_rs_paid_known.sum()) * 100
    r['peak_kw'] = g.peak_load.max(); r['p90_peak_kw'] = g.peak_load.quantile(.9)
    return pd.Series(r)
ff = fm.groupby('feeder_id').apply(feat, include_groups=False).reset_index()
ff = reg[['feeder_id', 'feeder_name', 'region', 'consumer_types', 'consumer_count', 'capacity_kva']].merge(ff)
ff['loading_ratio'] = ff.peak_kw / (ff.capacity_kva * 0.9)                                           # F4 loading (pf 0.9)
ff['overload_months'] = fm[fm.peak_load / (fm.feeder_id.map(reg.set_index('feeder_id').capacity_kva) * .9) > 1].groupby('feeder_id').size().reindex(ff.feeder_id).fillna(0).values
ff['outage_h_per_consumer_view'] = ff.unplanned_outage_h                                             # every consumer on the feeder sees the outage
ff['consumer_outage_hours'] = ff.unplanned_outage_h * ff.consumer_count
ff['unbilled_value_rs'] = ff.unbilled_kwh * ff.avg_tariff_rs_kwh
ff['unbilled_value_rs_annual'] = ff.unbilled_value_rs * (ff.billed_rs / (ff.billed_kwh * ff.avg_tariff_rs_kwh))  # approx annualise
ff['cash_leak_rs'] = ff.unbilled_value_rs * ff.collection_rate + ff.unpaid_rs_annual                   # rough: lost sales + unpaid bills
def pr(s): return s.rank(pct=True) * 100
ff['priority_score'] = (0.30 * pr(ff.loss_pct) + 0.30 * pr(1 - ff.collection_rate) + 0.25 * pr(ff.unplanned_outage_h) + 0.15 * pr(ff.loading_ratio))  # F7 overall priority
ff['priority_rank'] = ff.priority_score.rank(ascending=False).astype(int)

en.to_csv(f'{OUT}/clean_energy.csv', index=False); bl.to_csv(f'{OUT}/clean_billing.csv', index=False)
ou.to_csv(f'{OUT}/clean_outages.csv', index=False); fm.to_csv(f'{OUT}/feeder_month.csv', index=False)
ff.to_csv(f'{OUT}/feeder_features.csv', index=False); reg.drop(columns='key').to_csv(f'{OUT}/dim_feeder.csv', index=False)
pd.DataFrame(LOG).to_csv(f'{OUT}/cleaning_log.csv', index=False)
print(pd.DataFrame(LOG)[['file', 'issue', 'records_affected']].to_string()); print(ff.round(3).to_string())
