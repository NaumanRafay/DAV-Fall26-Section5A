import json, pandas as pd, numpy as np
from docx import Document
from docx.shared import Pt, Inches, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
D = './data'; F = './figures'
p = pd.read_csv(f'{D}/trusted_feeder_plan.csv'); c = pd.read_csv(f'{D}/strategy_comparison.csv', index_col=0); J = json.load(open(f'{D}/analysis_summary.json')); S = J['S']; log = pd.read_csv(f'{D}/cleaning_log.csv')
s = p[p.selected].sort_values('priority_rank'); R = c.loc['Recommended (balanced)']
tot = lambda col: s[col].sum()
NET_LOSS = 1 - p.billed_kwh.sum() / p.supplied_kwh.sum(); NET_COLL = p.paid_rs_known.sum() / p.billed_rs_known.sum(); UNP = p.unplanned_outage_h.sum(); OVL = p.overload_outage_h.sum()
exp = {lv: dict(loss=(p['exp_loss_pct_' + lv] * p.supplied_kwh).sum() / p.supplied_kwh.sum(), coll=1 - ((1 - p['exp_collection_' + lv]) * p.billed_rs_known).sum() / p.billed_rs_known.sum(), unp=p['exp_unplanned_h_' + lv].sum()) for lv in ('lo', 'mid', 'hi')}
CASH_PART = s[s.options != 'TU']; TU_FEED = s[s.options.str.contains('TU')]
NAME = lambda r: r.feeder_name.replace(' Feeder', '')
OPTN = {'AT': 'anti-theft cabling', 'TU': 'transformer upgrade', 'SM': 'smart metering', 'CP': 'community programme'}
doc = Document(); sec = doc.sections[0]; sec.left_margin = sec.right_margin = Inches(0.9); sec.top_margin = sec.bottom_margin = Inches(0.8)
st = doc.styles['Normal']; st.font.name = 'Arial'; st.font.size = Pt(10); st.element.rPr.rFonts.set(qn('w:eastAsia'), 'Arial'); st.paragraph_format.space_after = Pt(5); st.paragraph_format.line_spacing = 1.1
for n, sz, col in (('Heading 1', 15, '1F3864'), ('Heading 2', 12, '2E5597'), ('Heading 3', 10.5, '2E5597')):
    h = doc.styles[n]; h.font.name = 'Arial'; h.font.size = Pt(sz); h.font.bold = True; h.font.color.rgb = RGBColor.from_string(col); h.element.rPr.rFonts.set(qn('w:eastAsia'), 'Arial'); h.paragraph_format.space_before = Pt(12 if n == 'Heading 1' else 8); h.paragraph_format.space_after = Pt(4)
def shade(cell, hexc):
    tcPr = cell._tc.get_or_add_tcPr(); sh = OxmlElement('w:shd'); sh.set(qn('w:val'), 'clear'); sh.set(qn('w:color'), 'auto'); sh.set(qn('w:fill'), hexc); tcPr.append(sh)
def para(t='', bold=False, italic=False, size=None, style=None, align=None, after=None):
    q = doc.add_paragraph(style=style); r = q.add_run(t); r.bold = bold; r.italic = italic
    if size: r.font.size = Pt(size)
    if align: q.alignment = align
    if after is not None: q.paragraph_format.space_after = Pt(after)
    return q
def rich(parts, style=None):
    q = doc.add_paragraph(style=style)
    for t, b in parts: q.add_run(t).bold = b
    return q
def bullet(t, boldlead=None):
    q = doc.add_paragraph(style='List Bullet'); q.paragraph_format.space_after = Pt(2)
    if boldlead: q.add_run(boldlead).bold = True
    q.add_run(t); return q
def table(rows, header, widths, fs=8.5, hdr='1F3864', zebra=True):
    t = doc.add_table(rows=1, cols=len(header)); t.style = 'Table Grid'; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        cell = t.rows[0].cells[i]; cell.text = ''; r = cell.paragraphs[0].add_run(h); r.bold = True; r.font.size = Pt(fs); r.font.color.rgb = RGBColor(255, 255, 255); shade(cell, hdr)
    for k, row in enumerate(rows):
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ''; r = cells[i].paragraphs[0].add_run(str(v)); r.font.size = Pt(fs)
            if zebra and k % 2: shade(cells[i], 'F2F5FA')
    for row in t.rows:
        for i, w in enumerate(widths): row.cells[i].width = Inches(w)
        for cell in row.cells:
            for q in cell.paragraphs: q.paragraph_format.space_after = Pt(1); q.paragraph_format.line_spacing = 1.0
    doc.add_paragraph().paragraph_format.space_after = Pt(2); return t
def fig(name, w=6.6, cap=None):
    doc.add_picture(f'{F}/{name}', width=Inches(w)); doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    if cap: para(cap, italic=True, size=8.5, align=WD_ALIGN_PARAGRAPH.CENTER)
def footer():
    q = sec.footer.paragraphs[0]; q.alignment = WD_ALIGN_PARAGRAPH.CENTER; r = q.add_run('CityLight recovery plan | Data Analysis and Visualization Open Ended Lab | page '); r.font.size = Pt(8)
    for tag, txt in (('begin', None), (None, 'PAGE'), ('end', None)):
        r2 = q.add_run(); r2.font.size = Pt(8)
        if tag: e = OxmlElement('w:fldChar'); e.set(qn('w:fldCharType'), tag); r2._r.append(e)
        else: e = OxmlElement('w:instrText'); e.set(qn('xml:space'), 'preserve'); e.text = txt; r2._r.append(e)
footer()
m = lambda v, d=1: f'Rs {v:,.{d}f}m'
# ================= PAGE 1: BOARD RECOMMENDATION =================
t0 = para('CityLight Recovery Plan', bold=True, size=20, after=0); t0.runs[0].font.color.rgb = RGBColor.from_string('1F3864')
para('Open Ended Lab report and one-page board recommendation  |  Data year 2025  |  FAST School of Computing, Islamabad', size=9, italic=True, after=6)
doc.add_heading('One-page board recommendation', 1)
rich([('Decision. ', True), (f'Invest the full Rs 100 million in {len(s)} feeders: ' + '; '.join(f"{NAME(r)} ({'+'.join(OPTN[o] for o in r.options.split('+'))})" for _, r in s.iterrows()) + '.', False)])
table([[f'{r.feeder_id} {NAME(r)}', r.region, f'{r.priority_rank}', ' + '.join(OPTN[o] for o in r.options.split('+')), f'{r.cost_m:.0f}', f'{r.benefit_mid / 1e6:.1f}'] for _, r in s.iterrows()] + [['Total', '', '', '', f'{s.cost_m.sum():.0f}', f'{tot("benefit_mid") / 1e6:.1f}']],
      ['Feeder', 'Region', 'Need rank (of 40)', 'Funded option', 'Cost Rs m', 'Cash benefit/yr Rs m (mid)'], [1.35, 0.8, 0.8, 2.0, 0.65, 1.1], fs=8)
rich([('Expected benefit. ', True), (f'Cash recovered: {m(R.benefit_lo_m, 0)} (low effectiveness) to {m(R.benefit_hi_m, 0)} (high) a year, {m(R.benefit_mid_m, 0)} at mid-range. Payback {R.payback_hi_yrs:.1f} to {R.payback_lo_yrs:.1f} years ({R.payback_mid_yrs:.1f} mid). Reliability: about {R.cons_hours_avoided_mid / 1000:.0f} thousand consumer-outage-hours a year avoided (range {R.cons_hours_avoided_lo / 1000:.0f} to {R.cons_hours_avoided_hi / 1000:.0f} thousand), a {R.cons_hours_avoided_mid / (p.overload_outage_h * p.consumer_count).sum() * 100:.0f}% cut in overload-caused outage exposure. Three transformer upgrades cost Rs {15 * len(TU_FEED)}m and return almost no cash; they are bought for reliability. The other Rs {s.cost_m.sum() - 15 * len(TU_FEED):.0f}m returns {m(CASH_PART.benefit_mid.sum() / 1e6, 0)} a year, a payback of {(s.cost_m.sum() - 15 * len(TU_FEED)) * 1e6 / CASH_PART.benefit_mid.sum():.1f} years.', False)])
rich([('Why these feeders. ', True), (f'Rules agreed before optimising: (1) at least 10% less overload-outage exposure, (2) the five highest-need feeders are all funded, (3) only feeders in the worst half by need are eligible, (4) each region gets at least half of its share of need. Within these rules the plan maximises cash recovered. The same {len(s)} feeders were chosen when tariffs were equalised, so low rural tariffs did not decide the outcome.', False)])
rich([('Main risks. ', True), ('(a) Effectiveness ranges are the uncertain ranges given in the brief; the low case is still a payback of ' + f'{R.payback_lo_yrs:.1f} years. (b) Smart metering recovers money only if unpaid bills are collectable; the Rs 567m a year unpaid is assumed to be addressable in the stated percentages. (c) Benefits are run-rate, not one-off, and ignore any overlap between anti-theft cabling and smart metering on Meadow. (d) Mango Grove, Stonebridge and Brick Kiln get transformers only; their theft and non-payment stay untouched. They are first in line for any further funds.', False)])
rich([('Rejected alternative. ', True), (f'Finance-first (maximise cash only). It recovers {m(c.loc["Alt 1: Finance-first (Rs only)"].benefit_mid_m, 0)} a year (payback {c.loc["Alt 1: Finance-first (Rs only)"].payback_mid_yrs:.1f} years), about Rs 57m more than our plan, but it avoids no outage hours, funds feeders ranked 32 and 36 for need, and leaves the two worst feeders (Mango Grove, Brick Kiln) with nothing. The board is paying about Rs 57m a year for reliability and fairness. That is the price of this choice and is stated openly.', False)])
rich([('A question our data cannot answer. ', True), ('All ten rural feeders show losses rising by about 6 points in the second half of the year while no other region moves. Is that real (irrigation season, theft) or a meter-reading or billing-calendar effect? One year of data cannot separate them.', False)])
doc.add_page_break()
# ================= 1 APPROACH =================
doc.add_heading('1. What "best" means, and how we measure it', 1)
para('The five voices pull in different directions, so we turned each into a measurable rule. No plan satisfies all five; the table shows how each is addressed and what is given up.')
table([['Finance Director', 'Fastest cash recovery', 'Objective: maximise annual cash recovered (Rs)', 'Capped by the other rules; costs about Rs 57m a year against the unconstrained plan'],
       ['Chief Engineer', 'Transformers failing', 'Rule 1: cut overload-outage consumer-hours by at least 10%', 'Transformer faults (16% of outage hours) are not covered by any option on the menu'],
       ['Consumer Representative', 'Poor and rural areas always last', 'Rule 2: top 5 need feeders all funded. Check: selection unchanged with equal tariffs', 'Rural gets 48% of spend against 35% of need share'],
       ['Energy Regulator', 'Measurable reliability, proven fairness', 'Consumer-outage-hours avoided; spend share against need share by region', 'Gain is modest: overload is 28% of all outage hours'],
       ['Field Supervisor', 'Do not trust every number', 'Every change logged; errors excluded, warnings kept and flagged', 'Four warnings remain in the data']],
      ['Voice', 'Concern', 'How we measure it', 'What it costs / limit'], [1.2, 1.3, 2.4, 2.4], fs=8)
para('Success measures at feeder level: energy lost % (1 minus billed/supplied), bills paid % (paid/billed), unplanned outage hours, transformer loading (peak kW / (kVA x 0.9)), and a composite need score. Need score = 30% energy-lost rank + 30% unpaid rank + 25% outage-hours rank + 15% loading rank (percentile ranks across the 40 feeders, so units never mix).')
doc.add_heading('Tool choices', 2)
table([['Python (pandas, SciPy, matplotlib)', 'One re-runnable script chain; every cleaning step is logged; permutation tests and an exact budget optimiser (SciPy MILP) are available.'],
       ['SciPy MILP optimiser', 'Picks one option set per feeder under the Rs 100m budget and the rules, and respects "smart metering and community programme never together". A greedy ranking cannot guarantee that.'],
       ['Word (this report)', 'Board-readable; figures are generated by the same scripts so numbers match.'],
       ['Power BI (Stage 2) and D3.js (Stage 3)', 'Power BI for related tables, measures and what-if sliders; D3 because the lab requires code-controlled create/update/remove of elements. Specified in sections 7 and 8; both read trusted_feeder_plan.csv.']], ['Tool', 'Why'], [2.2, 5.1], fs=8)
doc.add_heading('2. Workflow diagram', 1); fig('fig1_workflow.png', 6.9, 'Figure 1. End-to-end workflow. Every stage reads one exported dataset so figures agree everywhere.')
# ================= 3 AUDIT =================
doc.add_heading('3. Stage 1: audit and cleaning', 1)
para(f'The scripts record every rule, the number of records affected and the reason in cleaning_log.csv ({len(log)} entries). Nothing was deleted without a reason; unusual values were flagged, not removed.')
keep = log[log.records_affected > 0]
table([[r.issue, r.action, f'{r.records_affected:,}', r.justification] for _, r in keep.iterrows()], ['Problem found', 'What we did', 'Records', 'Why'], [2.2, 2.0, 0.55, 2.55], fs=7.5)
para(f'Checked and found clean: repeated feeder-month-tariff keys after de-duplication, same-start outage clashes, statistical supply outliers (robust z above 3.5). Total duplicate rows removed: {int(log[log.issue.str.startswith("Duplicate")].records_affected.sum())}. Two renamed feeders (Court Road to Heritage, Valley to New Valley) were merged under one feeder_id so their histories stay whole.')
doc.add_heading('Suspicious readings: errors and warnings', 2)
para('An error is a value that cannot be true, so it is excluded from the metric it would distort. A warning is plausible but unverified, so it stays in, flagged. Feeder totals use all valid months, which limits any single month\'s effect.')
table([['ERROR', 'Billed energy above supplied energy: Court Road Mar and Jul, Warehouse Mar, Orchard Aug, Pasture Mar', 'Impossible (negative loss). Month excluded from loss metrics; record kept'],
       ['ERROR', 'Negative supply: Well Side Mar, Mango Grove Mar', 'Size is normal for the feeder, sign is wrong. Sign corrected'],
       ['ERROR', 'Dry Port May: supply logged for part of the month after a meter replacement', 'Supply understated, so loss looks too low. Excluded from loss'],
       ['ERROR', '25 outages restored before they started; 190 outages with day-first dates', 'Timestamps swapped; dates parsed as DD/MM (e.g. 29/05 proves it)'],
       ['WARNING', 'Lakeside Aug: readings entered by hand', 'Plausible; kept and flagged'],
       ['WARNING', 'Canal Oct: grid reading higher than usual, unchecked', 'Kept. Tested by removing it: the plan is unchanged'],
       ['WARNING (genuine)', 'Cement Aug: major plant closed for maintenance', 'A real low-load month; kept'],
       ['WARNING', '20 outages with no restoration time', 'Duration filled with median for its cause, flagged (under 2% of outages)']], ['Class', 'Reading', 'Treatment'], [1.0, 3.5, 2.8], fs=8)
doc.add_heading('Engineered features (11)', 2)
table([['Losses', 'loss_pct; unbilled_value_rs (unbilled kWh x own average tariff)', '1 - billed/supplied, valid months only'],
       ['Payment', 'collection_rate; unpaid_rs_annual', 'paid/billed where payment is known; scaled to full year'],
       ['Reliability', 'unplanned_outage_h; overload_outage_h; consumer_outage_hours', 'Planned maintenance excluded; hours x consumers on the feeder'],
       ['Loading', 'loading_ratio', 'Peak kW / (capacity kVA x 0.9), per the data dictionary'],
       ['Change over time', 'loss_trend_pp; collection_trend_pp', 'Second half minus first half, in percentage points'],
       ['Priority', 'priority_score and rank', 'Weighted percentile rank, section 1']], ['Theme', 'Feature', 'Definition'], [1.2, 3.2, 2.9], fs=8)
# ================= 4 FINDINGS =================
doc.add_heading('4. Stage 1: what is really happening', 1)
doc.add_heading('Company health', 2)
para(f'Of every 100 units supplied, {NET_LOSS * 100:.1f} are never billed ({(p.unbilled_kwh_annual * p.avg_tariff_rs_kwh).sum() / 1e6:,.0f}m rupees at each feeder\'s own tariff). Of every 100 rupees billed, {100 - NET_COLL * 100:.1f} are unpaid (about Rs {p.unpaid_rs_annual.sum() / 1e6:,.0f}m). Feeders recorded {UNP:,.0f} unplanned outage hours; {OVL / UNP * 100:.0f}% were caused by overload. {int((p.loading_ratio >= 1).sum())} of 40 feeders peaked at or above usable transformer capacity.')
doc.add_heading('Q1. Which feeders are in serious trouble, and for the same reason?', 2)
fig('fig5_priority.png', 5.4, 'Figure 2. Top 15 feeders by need score. * marks funded feeders.')
top = p.nsmallest(10, 'priority_rank')
table([[int(r.priority_rank), NAME(r), r.region, r.trouble_types, 'Yes' if r.selected else 'No'] for _, r in top.iterrows()], ['Rank', 'Feeder', 'Region', 'Trouble (top quartile on...; overload = peak at or above capacity)', 'Funded'], [0.5, 1.3, 0.9, 3.8, 0.7], fs=8)
para('No, not for the same reason. Mango Grove and Stonebridge are in trouble on all four fronts. Pinewood and Old Bazaar are mainly commercial leakage: high losses with high non-payment, but normal outages. Tubewell and Dry Port stand out on outages and loading rather than on money: their flags are long outages and peaks at capacity. A single "worst feeders" list would send the same remedy to different diseases, which is why the plan mixes options.')
doc.add_heading('Q2. Do regional averages hide important differences?', 2)
fig('fig2_regional_spread.png', 6.5, 'Figure 3. Each dot is a feeder; the bar is the regional average.')
sp = S['spread']
para(f'Yes. The Central average loss is {sp["Central"]["loss_mean"] * 100:.0f}%, but Old Bazaar loses 35% and the best Central feeders lose 12 to 14%. Suburban ranges from {sp["Suburban"]["loss_min"] * 100:.0f}% (Riverside) to {sp["Suburban"]["loss_max"] * 100:.0f}% (Maple). Industrial looks healthy at {sp["Industrial"]["loss_mean"] * 100:.0f}%, yet Assembly loses 15% and Dry Port (Industrial) is among the longest-outage feeders. Rural is the worst on average ({sp["Rural"]["loss_mean"] * 100:.0f}%), but Pasture loses only 13%; labelling the whole region would be unfair to it. Regions differ (Kruskal-Wallis p = {S["kruskal_loss"]:.4f}), so region matters, but it cannot select feeders.')
fig('fig4_monthly_loss.png', 5.2, 'Figure 4. Monthly loss by region.')
para(f'One pattern deserves caution. All ten rural feeders rise by about {S["rural_trend_pp_mean"]:.0f} points between the first and second half of the year; every other region is flat ({S["other_trend_pp_mean"]:+.1f}). A shift this uniform across ten separate feeders looks more like a seasonal or measurement effect than ten independent thefts. Rural full-year losses therefore include this jump.')
doc.add_heading('Q3. Are overload and outages related? Are losses and non-payment related?', 2)
fig('fig3_relationships.png', 6.5, 'Figure 5. Feeder-level relationships (40 feeders).')
o = S['overload_vs_outage']; l = S['loss_vs_nonpay']; a = S['loading_vs_all_unplanned']; w = S['within_region']
table([['Loading vs overload-outage hours', f'{o[0]:.2f}', f'{o[2][0]:.2f} to {o[2][1]:.2f}', '< 0.001', f'{min(v["load_overload"] for v in w.values()):.2f} to {max(v["load_overload"] for v in w.values()):.2f}'],
       ['Loading vs all unplanned hours', f'{a[0]:.2f}', f'{a[2][0]:.2f} to {a[2][1]:.2f}', '< 0.001', '-'],
       ['Energy lost vs unpaid share', f'{l[0]:.2f}', f'{l[2][0]:.2f} to {l[2][1]:.2f}', '< 0.001', f'{min(v["loss_nonpay"] for v in w.values()):.2f} to {max(v["loss_nonpay"] for v in w.values()):.2f}']],
      ['Pair (Spearman rho, n = 40)', 'rho', '95% bootstrap CI', 'Permutation p', 'Within each region'], [2.3, 0.6, 1.3, 1.0, 1.5], fs=8)
para('Both relationships are real: they are strong, survive a permutation test, and hold inside each of the four regions, so they are not a regional artefact. We describe them as associations. Loading and overload outages both grow with feeder demand, and loss and non-payment may share a cause such as weak enforcement in an area. Our data cannot say which drives which. The practical reading is that feeders at or above capacity tend to have more overload outages, and feeders that lose more energy tend to collect less.')
# ================= 5 INVESTMENT =================
doc.add_heading('5. Stage 1: the investment plan', 1)
para('Benefit model per feeder, annual run-rate. Anti-theft: unbilled energy x effectiveness x own tariff x collection rate. Transformer upgrade: overload hours avoided x average demand x tariff x collection rate (cash), plus consumer-hours avoided (reliability). Smart metering and community programme: unpaid amount x effectiveness. The options listed in the lab give low and high effectiveness; "mid" is the average. Costs are exactly as given and the two recovery options are never combined.')
fig('fig6_plan.png', 6.7, 'Figure 6. Left: where the Rs 100m goes. Right: cash benefit (bars show low to high) against reliability gain (label).')
doc.add_heading('Strategy comparison', 2)
rows = []
for k, r in c.iterrows(): rows.append([k.replace(' (balanced)', ''), int(r.feeders), f'{r.spend_m:.0f}', f'{r.benefit_lo_m:.0f} / {r.benefit_mid_m:.0f} / {r.benefit_hi_m:.0f}', f'{r.payback_hi_yrs:.1f} / {r.payback_mid_yrs:.1f} / {r.payback_lo_yrs:.1f}', f'{r.cons_hours_avoided_mid / 1000:.0f}k'])
table(rows, ['Strategy', 'Feeders', 'Spend Rs m', 'Cash benefit Rs m/yr (low / mid / high)', 'Payback yrs (best / mid / worst)', 'Outage-hours avoided (mid)'], [2.3, 0.6, 0.65, 1.5, 1.35, 0.9], fs=8)
para('Alt 1 Finance-first maximises cash with no rules. Alt 2 Engineering-first upgrades the six feeders with most overload hours and adds three community programmes. Alt 3 Spread thin runs the community programme on the 33 highest-need feeders. Finance-first pays back fastest and is rejected because it buys no reliability and ignores need. Engineering-first pays back in about 9 years on cash alone. Spread-thin matches our cash benefit but buys no reliability and touches no engineering problem.')
doc.add_heading('Payback and uncertainty', 2)
mc = J['mc']
table([['Low effectiveness', f'{R.benefit_lo_m:.1f}', f'{R.payback_lo_yrs:.2f}', f'{R.cons_hours_avoided_lo / 1000:.0f}k', f'{exp["lo"]["loss"] * 100:.1f}% / {exp["lo"]["coll"] * 100:.1f}% / {exp["lo"]["unp"]:,.0f}'],
       ['Mid', f'{R.benefit_mid_m:.1f}', f'{R.payback_mid_yrs:.2f}', f'{R.cons_hours_avoided_mid / 1000:.0f}k', f'{exp["mid"]["loss"] * 100:.1f}% / {exp["mid"]["coll"] * 100:.1f}% / {exp["mid"]["unp"]:,.0f}'],
       ['High effectiveness', f'{R.benefit_hi_m:.1f}', f'{R.payback_hi_yrs:.2f}', f'{R.cons_hours_avoided_hi / 1000:.0f}k', f'{exp["hi"]["loss"] * 100:.1f}% / {exp["hi"]["coll"] * 100:.1f}% / {exp["hi"]["unp"]:,.0f}'],
       ['Today (baseline)', '-', '-', '-', f'{NET_LOSS * 100:.1f}% / {NET_COLL * 100:.1f}% / {UNP:,.0f}']],
      ['Scenario', 'Benefit Rs m/yr', 'Payback yrs', 'Outage-hours avoided', 'Network: energy lost / bills paid / unplanned hours'], [1.4, 1.0, 0.9, 1.2, 2.8], fs=8)
para(f'Monte Carlo (5,000 runs; each draws every option\'s effectiveness uniformly between its low and high, one draw per option): 90% of outcomes fall between {m(mc["p5"], 0)} and {m(mc["p95"], 0)} a year, median {m(mc["p50"], 0)}; payback is within 2 years in {mc["p_payback_le_2y"] * 100:.0f}% of runs. The honest scale check: the plan touches {int(s.consumer_count.sum()):,} of {int(p.consumer_count.sum()):,} consumers ({s.consumer_count.sum() / p.consumer_count.sum() * 100:.0f}%) and moves the network loss rate only from {NET_LOSS * 100:.1f}% to {exp["mid"]["loss"] * 100:.1f}% and collection from {NET_COLL * 100:.1f}% to {exp["mid"]["coll"] * 100:.1f}%. It helps; it does not solve the cash problem alone.')
doc.add_heading('Is the selection fair?', 2)
reg = p.groupby('region').agg(cons=('consumer_count', 'sum'), need=('priority_score', 'sum'), n=('selected', 'sum'), spend=('cost_m', 'sum')); reg['ns'] = reg.need / reg.need.sum(); reg['ss'] = reg.spend / reg.spend.sum(); reg['cs'] = reg.cons / reg.cons.sum()
table([[i, f'{int(r.cons):,} ({r.cs * 100:.0f}%)', f'{r.ns * 100:.0f}%', int(r.n), f'{r.spend:.0f}', f'{r.ss * 100:.0f}%', 'Yes' if r.ss >= 0.5 * r.ns else 'No'] for i, r in reg.iterrows()],
      ['Region', 'Consumers (share)', 'Share of need', 'Feeders funded', 'Spend Rs m', 'Share of spend', 'At least half of need share?'], [1.0, 1.3, 0.9, 0.9, 0.8, 0.9, 1.5], fs=8)
para('Fairness tests we can defend: (1) every feeder was judged on the same measures regardless of region; (2) rural feeders pay lower tariffs (about Rs 30 per kWh against Rs 45 for industrial), which would make them look less valuable in rupee terms, so we re-ran the optimiser with one network-wide tariff and obtained the same 9 feeders; (3) every region clears the floor; (4) the five highest-need feeders are all funded. Central and Industrial receive less than their share of need, which is the cost of Rural receiving more. Clocktower (need rank 6), Tubewell (7) and Old Bazaar (9) are not funded, because each is small or has low cash return; this is a budget limit and not a judgement about those communities.')
doc.add_heading('Robustness', 2)
rb = J['rob']
table([['Equal tariff everywhere', f'{rb["uniform_tariff"]["overlap"]} of {len(J["sel"])}', 'Selection not driven by tariff differences'],
       ['Reliability rule at 8% instead of 10%', f'{rb["rel_share_8pct"]["overlap"]} of {len(J["sel"])}', 'Stable'],
       ['Reliability rule at 16%', f'{rb["rel_share_16pct"]["overlap"]} of {len(J["sel"])} (plan grows to {rb["rel_share_16pct"]["size"]} feeders)', 'Higher reliability target shifts more money to transformers'],
       ['Eligibility widened to worst 25 feeders', f'{rb["top25_eligible"]["overlap"]} of {len(J["sel"])}', 'Stable'],
       ['Canal Oct unchecked reading removed', f'{rb["canal_oct_excluded"]["overlap"]} of {len(J["sel"])}', 'Canal is not selected either way; the warning does not change the decision']],
      ['Test', 'Feeders in common with our plan', 'Reading'], [2.6, 2.2, 2.5], fs=8)
# ================= 6 STAGE 2 =================
doc.add_heading('6. Stage 2: boardroom decision system (specification)', 1)
para('Status: this report and trusted_feeder_plan.csv are the build inputs. The Power BI file itself is not included in this delivery; the specification below defines the tables, measures and pages so that every figure stays identical to this report.', italic=True)
doc.add_heading('Data model (related tables)', 3)
table([['dim_feeder (40 rows)', 'feeder_id (key), name, region, consumer_types, consumer_count, capacity_kva', 'dim_feeder 1 to many fact_feeder_month, fact_outage, fact_plan on feeder_id'],
       ['fact_feeder_month (480)', 'feeder_id, month, energy_supplied, energy_billed, billed_rs, paid_rs, peak_load, unplanned_h, overload_h, flag', 'dim_month 1 to many on month'],
       ['fact_outage', 'outage_id, feeder_id, start, end, hours, cause, planned, hours_imputed', 'Cause drill-through'],
       ['dim_option (4 rows)', 'option, cost_m, eff_low, eff_high, exclusive_group', 'Drives the what-if table'],
       ['fact_plan (40)', 'feeder_id, options, cost_m, benefit_lo/mid/hi, expected loss, collection, unplanned hours, reason', 'One row per feeder, selected or not']], ['Table', 'Columns', 'Relationship / use'], [1.5, 3.7, 2.1], fs=8)
doc.add_heading('Calculated measures', 3)
table([['Loss %', 'DIVIDE([Supplied] - [Billed], [Supplied])  (valid months only)'], ['Collection %', 'DIVIDE([Paid], [Billed known])'], ['Unplanned hours', 'SUM(unplanned_h)'], ['Loading ratio', 'DIVIDE(MAX(peak_load), capacity_kva * 0.9)'],
       ['Effectiveness slider', 'What-if parameter E from 0% to 100%'], ['Expected benefit', 'benefit_lo + E x (benefit_hi - benefit_lo)'], ['Payback (years)', 'DIVIDE([Plan cost] * 1000000, [Expected benefit])'], ['Need rank', 'RANKX(ALL(dim_feeder), [Need score])']], ['Measure', 'Definition'], [1.6, 5.7], fs=8)
doc.add_heading('Pages and the 30-second rule', 3)
bullet(f' top-left headline card in plain words: "{NET_LOSS * 100:.0f}% of energy is never billed, {100 - NET_COLL * 100:.0f}% of bills are unpaid, {UNP:,.0f} unplanned outage hours." Four KPI cards below it, each coloured against its target, then region bars. A director reads the problem before touching a filter.', '1 Company health:')
bullet(' feeder dots (loss on x, bills paid on y, size = consumers) so the spread inside each region is visible, not just the average. Clicking a region cross-filters the table of feeders.', '2 Region:')
bullet(' monthly loss, collection and outage hours for one feeder; a "why chosen" text box from fact_plan.reason; current against expected for loss, collection and outage hours.', '3 Feeder (drill-through):')
bullet(' effectiveness slider, spend by option, benefit and payback updating live, with the three strategies side by side.', '4 Plan simulator:')
para('Chart rules: bars start at zero; percentage axes are labelled; the same region colours appear on every page.')
# ================= 7 STAGE 3 =================
doc.add_heading('7. Stage 3: public web visual (specification)', 1)
para('Status: specified here, not built in this delivery. It uses the same CSV so every number matches.', italic=True)
bullet(' one point per feeder (40), x = energy lost %, y = bills paid %, area = consumers, outline = reliability band (low / medium / high outage hours). Click or tab to select; Esc clears.', 'Main view:')
bullet(' monthly loss and payment lines for the selected feeder, updating on selection; a second line for the regional median so no feeder is read in isolation.', 'Linked view:')
bullet(' region buttons, "funded / not funded", and a search box; filters update the view with a short transition.', 'Filters:')
bullet(' a Now / After the plan switch moves each point to its expected position with an animated transition (mid case, with the low-high range available on hover).', 'Animation:')
bullet(' every point is joined to its feeder_id with the data join pattern: enter creates new elements, update moves existing ones, exit removes elements that filters drop. Nothing is hard-coded per feeder.', 'D3 control of elements:')
bullet(' each feeder gets a sentence from the "reason" column that states the facts, the budget limit and "this is not a judgement on its residents". No red labels on areas; colour encodes the measure, not the neighbourhood; scales labelled and zero-based.', 'Citizen wording:')
# ================= 8 DECISION LOG =================
doc.add_heading('8. Decision log', 1)
table([['D1', 'Merge renamed feeders under one id', 'Field notes confirm renaming; splitting loses history', 'Two feeders (F07, F28)'],
       ['D2', 'Billed above supplied is an error, not a "negative loss"', 'Cannot bill energy never supplied', 'Five months excluded from loss'],
       ['D3', 'Do not impute missing supplied energy or payment', 'Imputation would fabricate the numbers we are measuring', 'Five and 18 records blank'],
       ['D4', 'Swap reversed outage timestamps', 'Absolute gap matches normal outage lengths', '25 outages'],
       ['D5', 'Keep unusual-but-plausible readings, flag them', 'Lab: unusual is not always wrong', 'Lakeside, Canal, Cement'],
       ['D6', 'Need score from percentile ranks, weights 30/30/25/15', 'Mixes units safely; money-related terms weigh 60%', 'Weights are a judgement; tested through rules not weights'],
       ['D7', 'Four plan rules (reliability, top-5, worst half, regional floor)', 'Turns five conflicting voices into measurable constraints', 'Costs about Rs 57m a year against finance-first'],
       ['D8', 'Use the SciPy MILP solver, not greedy ranking', 'Needs exclusivity and several constraints at once', 'Exact for the stated model'],
       ['D9', 'Report low, mid, high, and payback on cash only', 'Reliability has no agreed rupee value; we do not invent one', 'Transformer payback looks poor by design'],
       ['D10', 'Describe relationships as associations', 'Peak load and outages both scale with demand; cause unknown', 'No causal claims anywhere']], ['#', 'Decision', 'Reason', 'Consequence / limit'], [0.4, 2.5, 2.6, 1.8], fs=8)
doc.add_heading('9. Limits of this analysis', 1)
for t in ['Effectiveness ranges are the lab\'s own and uncertain; we do not know how they arise. The benefits are annual run-rates, not a discounted multi-year valuation.',
          'We assume all unbilled energy is addressable. Part of any network\'s loss is technical (heat in lines), which anti-theft cabling cannot remove. If a share of Meadow\'s 27% loss is technical, its anti-theft benefit is overstated.',
          'Options are treated as independent. Anti-theft raises billed energy, which raises the amount that could go unpaid. We ignore that second-order link.',
          'Only 12 months of data. Seasonality (especially the rural second-half rise) cannot be separated from real change.',
          'Transformer faults (16% of outage hours), line faults, cable damage and storms are not addressed by any option on the menu; the Chief Engineer is right that the plan leaves most outage hours untouched.']: bullet(t)
doc.add_heading('Appendix: files delivered and how to re-run', 1)
table([['CityLight_Report.docx', 'This report, workflow diagram and one-page board recommendation'], ['code/01_clean_and_features.py', 'Audit, clean, combine, 11 features, cleaning_log.csv'], ['code/02_analysis_and_plan.py', 'Tests, optimiser, alternatives, scenarios, Monte Carlo, trusted dataset'], ['code/03_figures.py, 04_build_report.py', 'All figures and this document'],
       ['data/trusted_feeder_plan.csv', 'Trusted dataset for Stage 2 and 3 (40 rows)'], ['data/feeder_month.csv, clean_*.csv, dim_feeder.csv', 'Cleaned monthly facts, outages, billing, energy, feeder dimension'], ['data/cleaning_log.csv, strategy_comparison.csv, analysis_summary.json', 'Audit trail and comparison outputs'], ['figures/*.png', 'Six figures including the workflow diagram']], ['File', 'Contents'], [3.0, 4.3], fs=8)
para('Run: python 01_clean_and_features.py <raw_dir> <out_dir>, then 02_analysis_and_plan.py, 03_figures.py, 04_build_report.py.', size=9)
doc.save('/mnt/user-data/outputs/CityLight_Report.docx'); print('saved')
