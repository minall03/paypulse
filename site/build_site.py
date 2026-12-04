"""Builds docs/index.html (ops console style) from dashboard/data. Run: python site/build_site.py"""
import json
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).parent.parent; D = ROOT / "dashboard" / "data"
ov = json.load(open(D/"overall.json")); fm = json.load(open(D/"fraud_metrics.json")); rc = json.load(open(D/"reconciliation.json"))
bm = pd.read_csv(D/"success_bank_method.csv"); meth = pd.read_csv(D/"success_by_method.csv"); fr = pd.read_csv(D/"failure_reasons.csv")
hr = pd.read_csv(D/"hourly.csv"); th = pd.read_csv(D/"threshold_table.csv")
G, A, R = "#3DDC84", "#F2B33D", "#FF5C5C"
def colr(s): return G if s >= .95 else (A if s >= .92 else R)

banks = sorted(bm.bank.unique()); methods = ["UPI", "Card", "Netbanking"]
cells = ""
for b in banks:
    cells += f'<tr><th>{b}</th>' + "".join(
        (lambda r: f'<td><span class="dot" style="background:{colr(r.success_rate)}"></span>{100*r.success_rate:.1f}%<i>{r.txns:,}</i></td>')(bm[(bm.bank==b)&(bm.method==m)].iloc[0])
        if len(bm[(bm.bank==b)&(bm.method==m)]) else "<td>-</td>" for m in methods) + "</tr>"
worst = bm.sort_values("success_rate").iloc[0]

def strip():
    w = 700/24; out = []
    for r in hr.itertuples():
        out.append(f'<rect x="{r.hour*w+1:.1f}" y="0" width="{w-2:.1f}" height="44" fill="{colr(r.success_rate)}"/><text x="{r.hour*w+w/2:.1f}" y="62" text-anchor="middle" class="t">{r.hour if r.hour%3==0 else ""}</text>')
    return f'<svg viewBox="0 0 700 70" role="img" aria-label="Success rate by hour of day, green at or above 95%, amber 92 to 95, red below 92">{"".join(out)}</svg>'

def fails():
    mx = fr["count"].max(); o = []
    for i, r in enumerate(fr.itertuples()):
        o.append(f'<text x="0" y="{i*34+18}" class="l">{r.reason.replace("_"," ")}</text><rect x="170" y="{i*34+4}" width="{440*r.count/mx:.1f}" height="20" fill="{G}" opacity=".8"/><text x="{176+440*r.count/mx:.1f}" y="{i*34+19}" class="l">{r.count:,}</text>')
    return f'<svg viewBox="0 0 700 {len(fr)*34}" role="img" aria-label="Failed payments by reason">{"".join(o)}</svg>'

def cost():
    t = th.copy(); mx = t.total_cost_inr.max(); W, H = 700, 230; pts = []
    for i, r in enumerate(t.itertuples()):
        pts.append((50 + i*(W-70)/(len(t)-1), H-30-(H-60)*r.total_cost_inr/mx, r))
    path = " ".join(f"{x:.1f},{y:.1f}" for x, y, _ in pts)
    ch = [p for p in pts if abs(p[2].threshold-fm["threshold_chosen_on_validation"])<1e-9][0]
    ticks = "".join(f'<text x="{x:.1f}" y="{H-8}" text-anchor="middle" class="t">{r.threshold}</text>' for x, _, r in pts)
    return (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Total cost by alert threshold"><polyline points="{path}" fill="none" stroke="{G}" stroke-width="2.5"/>'
            f'<line x1="50" x2="{W-20}" y1="{H-30-(H-60)*fm["cost_no_model_inr"]/mx:.1f}" y2="{H-30-(H-60)*fm["cost_no_model_inr"]/mx:.1f}" stroke="{R}" stroke-dasharray="6 5"/>'
            f'<text x="52" y="{H-36-(H-60)*fm["cost_no_model_inr"]/mx:.1f}" class="t" fill="{R}">no model: Rs {fm["cost_no_model_inr"]:,}</text>'
            f'<circle cx="{ch[0]:.1f}" cy="{ch[1]:.1f}" r="7" fill="#0B1410" stroke="{A}" stroke-width="3"/>'
            f'<text x="{ch[0]:.1f}" y="{ch[1]+26:.1f}" text-anchor="middle" class="t" fill="{A}">chosen on validation</text>{ticks}</svg>')

kpi = [("Payments", f'{ov["txns"]:,}'), ("Success rate", f'{100*ov["success_rate"]:.1f}%'), ("Value collected", f'Rs {ov["gmv_success_inr"]/1e5:,.1f} lakh'), ("Fraud rate", f'{100*ov["fraud_rate"]:.2f}%')]
kp = "".join(f'<div class="k"><b>{v}</b><span>{l}</span></div>' for l, v in kpi)
rec = [("Paid but not settled", rc["missing_in_settlement"], f'Rs {rc["unsettled_value_inr"]:,} waiting'), ("Duplicate settlements", rc["duplicate_settlement_ids"], "same payment twice"), ("Amount mismatches", rc["amount_mismatches"], f'Rs {rc["amount_mismatch_value_inr"]:,.0f} total gap'), ("Unknown in settlement", rc["unknown_in_settlement"], "no matching payment")]
rr = "".join(f'<tr><td>{a}</td><td class="n">{n}</td><td>{c}</td></tr>' for a, n, c in rec)

html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PayPulse: payments console</title><meta name="description" content="Payment success, fraud rules and settlement reconciliation on simulated UPI, card and netbanking data.">
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600&family=IBM+Plex+Sans:wght@400;600&display=swap" rel="stylesheet">
<style>
:root{{--bg:#0B1410;--panel:#101D17;--line:#1F3328;--tx:#D8E6DD;--mut:#7E968A;--g:{G};--a:{A};--r:{R}}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--tx);font:16px/1.6 'IBM Plex Sans',sans-serif}}
main{{max-width:960px;margin:0 auto;padding:28px 20px 80px}}
.bar{{display:flex;justify-content:space-between;align-items:center;border:1px solid var(--line);background:var(--panel);padding:10px 16px;font:14px 'IBM Plex Mono',monospace}}
.bar .live{{color:var(--g)}} .bar .live:before{{content:"";display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--g);margin-right:8px;animation:p 2s ease-in-out infinite}}
@keyframes p{{50%{{opacity:.3}}}} @media(prefers-reduced-motion:reduce){{.bar .live:before{{animation:none}}}}
h1{{font:600 34px/1.2 'IBM Plex Mono',monospace;margin:36px 0 8px;max-width:24ch}} h2{{font:600 20px 'IBM Plex Mono',monospace;margin:52px 0 6px;color:var(--g)}}
p{{max-width:66ch;color:var(--tx);margin:0 0 14px}} .m{{color:var(--mut)}}
.kp{{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:var(--line);border:1px solid var(--line);margin:26px 0}}
.k{{background:var(--panel);padding:16px}} .k b{{display:block;font:600 24px 'IBM Plex Mono',monospace}} .k span{{color:var(--mut);font-size:14px}}
table{{width:100%;border-collapse:collapse;font:15px 'IBM Plex Mono',monospace;margin:12px 0}} th,td{{padding:9px 10px;border-bottom:1px solid var(--line);text-align:left}} td i{{display:block;font-style:normal;color:var(--mut);font-size:12px;margin-left:18px}}
.dot{{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:8px}} .n{{color:var(--a);font-weight:600;font-size:18px}}
svg{{width:100%;height:auto;display:block;margin:12px 0}} svg .t{{font:12px 'IBM Plex Mono',monospace;fill:var(--mut)}} svg .l{{font:14px 'IBM Plex Mono',monospace;fill:var(--tx)}}
.key{{font:13px 'IBM Plex Mono',monospace;color:var(--mut)}} .key span{{margin-right:16px}}
.box{{border:1px solid var(--a);padding:12px 16px;margin:16px 0;max-width:66ch;font-size:15px}} .box b{{color:var(--a)}}
a{{color:var(--g)}} footer{{margin-top:60px;border-top:1px solid var(--line);padding-top:14px;font-size:14px;color:var(--mut)}}
@media(max-width:640px){{.kp{{grid-template-columns:repeat(2,1fr)}} h1{{font-size:26px}} td i{{margin-left:0}}}}
</style></head><body><main>
<div class="bar"><span class="live">payments console</span><span class="m">simulated data, 60,000 payments</span></div>
<h1>94.6% of payments succeed. Netbanking and cards are where we lose the rest.</h1>
<p class="m">An analysis of UPI, card and netbanking payments across six banks: where they fail, how a fraud rule performs, and which settlements do not add up.</p>
<div class="kp">{kp}</div>

<h2>Success by bank and method</h2>
<p>UPI is the most reliable method everywhere. The weakest pairing is {worst.bank} {worst.method} at {100*worst.success_rate:.1f}%, on {int(worst.txns):,} payments.</p>
<table><tr><th>Bank</th>{"".join(f"<th>{m}</th>" for m in methods)}</tr>{cells}</table>
<div class="key"><span><i class="dot" style="background:{G}"></i>95% or higher</span><span><i class="dot" style="background:{A}"></i>92 to 95%</span><span><i class="dot" style="background:{R}"></i>below 92%</span></div>

<h2>Why payments fail</h2>
<p>Insufficient funds, timeouts and bank declines account for most failures. Timeouts are the ones a payment team can actually fix.</p>
{fails()}

<h2>Time of day</h2>
<p>Each block is one hour, midnight to 11pm, coloured by success rate.</p>
{strip()}

<h2>Catching fraud</h2>
<p>Fraud is rare ({100*fm['fraud_rate_test']:.1f}% of test payments), so accuracy is useless as a measure. I trained on early payments, picked the alert threshold on a middle slice, and scored once on the latest payments.</p>
{cost()}
<p>At the chosen threshold the rule catches {100*fm['test_recall_at_chosen']:.0f}% of fraud with {100*fm['test_precision_at_chosen']:.0f}% of alerts correct. Fraud loss plus review cost falls from Rs {fm['cost_no_model_inr']:,} to Rs {fm['test_cost_at_chosen_inr']:,}, a {fm['saving_pct']}% saving.</p>
<div class="box"><b>Honest limit:</b> ROC-AUC is only {fm['logreg']['roc_auc']} and the test set has {fm['test_frauds']} frauds, so the saving is a rough estimate, not a promise. Simple logistic regression beat gradient boosting.</div>

<h2>Settlement check</h2>
<p>Of {rc['successful_txns']:,} successful payments, {rc['clean_match_pct']}% match the bank settlement file exactly. The rest need chasing:</p>
<table><tr><th>Problem</th><th>Count</th><th>Detail</th></tr>{rr}</table>

<footer>Simulated data; no real transactions. Code, tests and method: <a href="https://github.com/minall03/paypulse">github.com/minall03/paypulse</a>. Interactive version: <a href="https://paypulse-fintech.streamlit.app/">paypulse-fintech.streamlit.app</a>.</footer>
</main></body></html>"""
(ROOT/"docs").mkdir(exist_ok=True); (ROOT/"docs"/"index.html").write_text(html, encoding="utf-8"); print("built")
