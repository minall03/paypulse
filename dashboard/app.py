import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st

D = Path(__file__).parent / "data"
st.set_page_config(page_title="PayPulse", page_icon="💳", layout="wide")
NAVY, TEAL, RED, AMBER, GREY, INK = "#12315C", "#0F766E", "#C2410C", "#B7791F", "#CBD5E1", "#0F1B2D"
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": GREY, "axes.labelcolor": "#475569",
                     "xtick.color": "#475569", "ytick.color": INK, "font.size": 10.5, "figure.facecolor": "white", "axes.facecolor": "white"})
st.markdown("""<style>.block-container{padding-top:1.6rem;max-width:1180px}
.tag{display:inline-block;padding:2px 10px;border-radius:99px;background:#E6F4F1;color:#0F766E;font-size:.78rem;margin-right:6px;font-weight:600}
.card{background:white;border:1px solid #E2E8F0;border-radius:12px;padding:14px 16px}.k{color:#64748B;font-size:.78rem;text-transform:uppercase;letter-spacing:.05em}
.v{font-size:1.8rem;font-weight:700}.s{color:#64748B;font-size:.82rem}
.note{border-left:4px solid #0F766E;background:white;padding:.7rem 1rem;border-radius:0 10px 10px 0;margin:.4rem 0 1rem}
.warn{border-left-color:#C2410C}</style>""", unsafe_allow_html=True)

def inr(x):
    return f"₹{x/1e7:.2f} cr" if x >= 1e7 else f"₹{x/1e5:.2f} lakh" if x >= 1e5 else f"₹{x:,.0f}"
def card(k, v, s, c=INK):
    return f'<div class="card"><div class="k">{k}</div><div class="v" style="color:{c}">{v}</div><div class="s">{s}</div></div>'

ov = json.load(open(D / "overall.json")); fm = json.load(open(D / "fraud_metrics.json")); rc = json.load(open(D / "reconciliation.json"))
byM = pd.read_csv(D / "success_by_method.csv"); byB = pd.read_csv(D / "success_by_bank.csv"); bm = pd.read_csv(D / "success_bank_method.csv")
fr = pd.read_csv(D / "failure_reasons.csv"); hr = pd.read_csv(D / "hourly.csv"); th = pd.read_csv(D / "threshold_table.csv")
sb = pd.read_csv(D / "score_buckets.csv"); dr = pd.read_csv(D / "fraud_drivers.csv")

st.markdown('<span class="tag">Payments</span><span class="tag">Fraud</span><span class="tag">Reconciliation</span>', unsafe_allow_html=True)
st.title("PayPulse")
st.caption("Simulated UPI, card, netbanking and wallet payments over 60 days (60,000 transactions). Built to demonstrate the method, not real company data.")
c = st.columns(4)
c[0].markdown(card("Transactions", f'{ov["txns"]:,}', "60 days"), unsafe_allow_html=True)
c[1].markdown(card("Success rate", f'{100*ov["success_rate"]:.1f}%', "of all attempts", TEAL), unsafe_allow_html=True)
c[2].markdown(card("Successful value", inr(ov["gmv_success_inr"]), "settled volume"), unsafe_allow_html=True)
c[3].markdown(card("Fraud cost cut", f'{fm["saving_pct"]}%', "on unseen test window", RED), unsafe_allow_html=True)
st.write("")
t1, t2, t3 = st.tabs(["Payment health", "Fraud model", "Reconciliation"])

with t1:
    worst = bm.sort_values("success_rate").iloc[0]
    st.markdown(f'<div class="note"><b>Finding:</b> success rate varies a lot by method and bank. '
                f'The weakest combination is <b>{worst.bank} {worst.method}</b> at {100*worst.success_rate:.1f}%. Fixing weak bank routes is worth more than any average-rate target.</div>', unsafe_allow_html=True)
    a, b = st.columns(2)
    with a:
        fig, ax = plt.subplots(figsize=(5.4, 3.2)); s = byM.sort_values("success_rate")
        ax.barh(s.method, 100 * s.success_rate, color=NAVY, height=.55)
        for i, v in enumerate(100 * s.success_rate): ax.text(v + .1, i, f"{v:.1f}%", va="center")
        ax.set_xlim(88, 100); ax.set_xlabel("success rate, %"); ax.set_title("By payment method", loc="left", color=INK, fontweight="bold"); st.pyplot(fig, width="stretch")
    with b:
        pv = bm.pivot(index="bank", columns="method", values="success_rate") * 100
        fig, ax = plt.subplots(figsize=(5.4, 3.2)); im = ax.imshow(pv.values, cmap="RdYlGn", vmin=88, vmax=99, aspect="auto")
        ax.set_xticks(range(len(pv.columns))); ax.set_xticklabels(pv.columns); ax.set_yticks(range(len(pv.index))); ax.set_yticklabels(pv.index)
        for i in range(pv.shape[0]):
            for j in range(pv.shape[1]): ax.text(j, i, f"{pv.values[i, j]:.0f}", ha="center", va="center", fontsize=9)
        ax.set_title("Success %, bank by method", loc="left", color=INK, fontweight="bold"); ax.spines[:].set_visible(False); st.pyplot(fig, width="stretch")
    a, b = st.columns(2)
    with a:
        fig, ax = plt.subplots(figsize=(5.4, 3)); ax.plot(hr.hour, 100 * hr.success_rate, color=TEAL, lw=2.5, marker="o", ms=4)
        ax.axvspan(19, 22, color=AMBER, alpha=.15); ax.text(19.2, 100 * hr.success_rate.min(), "evening peak", color=AMBER, fontsize=9)
        ax.set_xlabel("hour of day"); ax.set_ylabel("success %"); ax.set_title("Success rate by hour", loc="left", color=INK, fontweight="bold"); st.pyplot(fig, width="stretch")
    with b:
        fig, ax = plt.subplots(figsize=(5.4, 3)); s = fr.sort_values("count")
        ax.barh(s.reason.str.replace("_", " "), s["count"], color=RED, height=.55); ax.set_title("Why payments fail", loc="left", color=INK, fontweight="bold"); st.pyplot(fig, width="stretch")

with t2:
    st.markdown(f'<div class="note warn"><b>Result:</b> flagging payments at score ≥ {fm["threshold_chosen_on_validation"]} cuts fraud-related cost from {inr(fm["cost_no_model_inr"])} to '
                f'{inr(fm["test_cost_at_chosen_inr"])} ({fm["saving_pct"]}% lower) on a test window the model never saw. The threshold was picked on a separate validation window, not on the test data. '
                f'It catches {100*fm["test_recall_at_chosen"]:.0f}% of fraud, at {100*fm["test_precision_at_chosen"]:.0f}% precision, so most alerts are false alarms; the saving comes from weighing a ₹40 review against the amount at risk.</div>', unsafe_allow_html=True)
    a, b = st.columns(2)
    with a:
        fig, ax = plt.subplots(figsize=(5.6, 3.4)); ax.plot(th.threshold, th.total_cost_inr / 1e5, color=NAVY, lw=2.5, marker="o")
        ax.axhline(fm["cost_no_model_inr"] / 1e5, color=RED, ls="--"); ax.text(.05, fm["cost_no_model_inr"] / 1e5 + .12, "no model", color=RED, fontsize=9)
        r = th[th.threshold == fm["threshold_chosen_on_validation"]].iloc[0]; ax.scatter([r.threshold], [r.total_cost_inr / 1e5], s=140, color=TEAL, zorder=3)
        ax.annotate("chosen on validation", (r.threshold, r.total_cost_inr / 1e5), (r.threshold - .32, r.total_cost_inr / 1e5 + 1.3), color=TEAL, arrowprops=dict(arrowstyle="-", color=TEAL))
        ax.set_xlabel("alert threshold"); ax.set_ylabel("total cost, ₹ lakh"); ax.set_title("Cost vs threshold (test window)", loc="left", color=INK, fontweight="bold"); st.pyplot(fig, width="stretch")
    with b:
        fig, ax = plt.subplots(figsize=(5.6, 3.4)); ax.bar(sb.bucket, 100 * sb.fraud_rate, color=[GREY, GREY, GREY, AMBER, RED, RED][:len(sb)])
        ax.set_ylabel("actual fraud rate, %"); ax.set_xlabel("model score bucket"); ax.tick_params(axis="x", labelsize=8); ax.set_title("Higher scores really are riskier", loc="left", color=INK, fontweight="bold"); st.pyplot(fig, width="stretch")
    m1, m2 = st.columns(2)
    m1.markdown(card("ROC AUC (logistic)", fm["logreg"]["roc_auc"], f'gradient boosting {fm["gradient_boosting"]["roc_auc"]}'), unsafe_allow_html=True)
    m2.markdown(card("PR AUC (logistic)", fm["logreg"]["pr_auc"], f'random guessing would score {fm["pr_auc_baseline_random"]}'), unsafe_allow_html=True)
    st.write("")
    st.markdown("**Threshold table (test window)**")
    st.dataframe(th.rename(columns={"fraud_loss_inr": "missed fraud ₹", "review_cost_inr": "review cost ₹", "total_cost_inr": "total ₹"}), hide_index=True, width="stretch")
    st.caption("The model is modest (AUC about 0.73): fraud here is rare and the simulated signals are noisy. Logistic regression won over gradient boosting, so the simpler model is used.")

with t3:
    st.markdown(f'<div class="note"><b>Finding:</b> {rc["clean_match_pct"]}% of successful payments match the bank settlement file exactly. '
                f'The breaks are small in count but each one is money to chase: {rc["missing_in_settlement"]} payments never settled ({inr(rc["unsettled_value_inr"])}).</div>', unsafe_allow_html=True)
    cc = st.columns(4)
    cc[0].markdown(card("Never settled", rc["missing_in_settlement"], inr(rc["unsettled_value_inr"]) + " to chase", RED), unsafe_allow_html=True)
    cc[1].markdown(card("Amount mismatches", rc["amount_mismatches"], f'₹{rc["amount_mismatch_value_inr"]:,.0f} total gap', AMBER), unsafe_allow_html=True)
    cc[2].markdown(card("Duplicate settlements", rc["duplicate_settlement_ids"], "same payment twice"), unsafe_allow_html=True)
    cc[3].markdown(card("Unknown in bank file", rc["unknown_in_settlement"], "no matching payment"), unsafe_allow_html=True)
    st.write("")
    st.caption("Checks: every successful payment must appear once in the settlement file with the same amount; nothing may appear in the file that we did not record.")
