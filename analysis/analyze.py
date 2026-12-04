"""Payment success analysis, fraud model (time-based split, cost-based threshold) and settlement reconciliation."""
import json, os
import numpy as np, pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

OUT = "../dashboard/data/"; os.makedirs(OUT, exist_ok=True)
t = pd.read_csv("../data/transactions.csv", parse_dates=["ts"]); s = pd.read_csv("../data/settlements.csv")

# 1. success / failure
t["hour"] = t.ts.dt.hour
t["ok"] = (t.status == "success").astype(int)
t.groupby("method").agg(txns=("ok", "size"), success_rate=("ok", "mean")).round(4).reset_index().to_csv(OUT + "success_by_method.csv", index=False)
t.groupby("bank").agg(txns=("ok", "size"), success_rate=("ok", "mean")).round(4).reset_index().to_csv(OUT + "success_by_bank.csv", index=False)
mb = t.groupby(["bank", "method"]).agg(txns=("ok", "size"), success_rate=("ok", "mean")).round(4).reset_index(); mb.to_csv(OUT + "success_bank_method.csv", index=False)
t[t.status == "failed"].failure_reason.value_counts().rename_axis("reason").reset_index(name="count").to_csv(OUT + "failure_reasons.csv", index=False)
t.groupby("hour").agg(txns=("ok", "size"), success_rate=("ok", "mean")).round(4).reset_index().to_csv(OUT + "hourly.csv", index=False)

# 2. fraud model: only successful payments can be fraud losses
d = t[t.status == "success"].copy().sort_values("ts")
c1, c2 = d.ts.min() + pd.Timedelta(days=35), d.ts.min() + pd.Timedelta(days=45)
tr, va, te = d[d.ts < c1], d[(d.ts >= c1) & (d.ts < c2)], d[d.ts >= c2]   # fit | pick threshold | untouched test
cat = ["method", "merchant_category"]; num = ["amount", "hour", "is_international", "new_device", "txn_count_24h", "amount_ratio"]
for df_ in (tr, va, te):
    for c in ["is_international", "new_device"]: df_[c] = df_[c].astype(int)
pre = ColumnTransformer([("c", OneHotEncoder(handle_unknown="ignore"), cat), ("n", StandardScaler(), num)])
lr = Pipeline([("p", pre), ("m", LogisticRegression(max_iter=2000, class_weight="balanced"))]).fit(tr[cat + num], tr.is_fraud)
gb = Pipeline([("p", pre), ("m", HistGradientBoostingClassifier(random_state=0, max_depth=3, learning_rate=.05, max_iter=200))]).fit(tr[cat + num], tr.is_fraud)
p_lr, p_gb = lr.predict_proba(te[cat + num])[:, 1], gb.predict_proba(te[cat + num])[:, 1]
y = te.is_fraud.values
metrics = {"train_txns": len(tr), "test_txns": len(te), "test_frauds": int(y.sum()), "fraud_rate_test": round(float(y.mean()), 4),
           "pr_auc_baseline_random": round(float(y.mean()), 4),
           "logreg": {"roc_auc": round(roc_auc_score(y, p_lr), 3), "pr_auc": round(average_precision_score(y, p_lr), 3)},
           "gradient_boosting": {"roc_auc": round(roc_auc_score(y, p_gb), 3), "pr_auc": round(average_precision_score(y, p_gb), 3)}}
best_name, best = ("logreg", p_lr) if metrics["logreg"]["pr_auc"] >= metrics["gradient_boosting"]["pr_auc"] else ("gradient_boosting", p_gb)
metrics["chosen_model"] = best_name

# 3. cost-based threshold: a missed fraud costs its amount; each alert costs a Rs 40 review.
# The threshold is chosen on the validation window, then scored on the untouched test window.
REVIEW = 40.0
def table(frame, p):
    yy = frame.is_fraud.values; rows = []
    for thr in [0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.7, 0.9]:
        flag = p >= thr; caught = flag & (yy == 1); missed = ~flag & (yy == 1)
        loss = frame.amount.values[missed].sum(); cost_alerts = REVIEW * flag.sum()
        rows.append({"threshold": thr, "alerts": int(flag.sum()), "frauds_caught": int(caught.sum()), "recall": round(caught.sum() / max(yy.sum(), 1), 3),
                     "precision": round(caught.sum() / max(flag.sum(), 1), 3), "fraud_loss_inr": round(float(loss)), "review_cost_inr": round(float(cost_alerts)),
                     "total_cost_inr": round(float(loss + cost_alerts))})
    return pd.DataFrame(rows)
pv = (lr if best_name == "logreg" else gb).predict_proba(va[cat + num])[:, 1]
tv = table(va, pv); chosen = float(tv.loc[tv.total_cost_inr.idxmin()].threshold)
th = table(te, best); th.to_csv(OUT + "threshold_table.csv", index=False)
no_model = float(te.amount.values[y == 1].sum()); row = th[th.threshold == chosen].iloc[0]
metrics["cost_no_model_inr"] = round(no_model); metrics["threshold_chosen_on_validation"] = chosen
metrics["test_cost_at_chosen_inr"] = int(row.total_cost_inr); metrics["test_recall_at_chosen"] = float(row.recall); metrics["test_precision_at_chosen"] = float(row.precision)
metrics["saving_pct"] = round(100 * (1 - row.total_cost_inr / no_model), 1)
metrics["validation_frauds"] = int(va.is_fraud.sum())
json.dump(metrics, open(OUT + "fraud_metrics.json", "w"), indent=1)
pr = te.assign(p=best, y=y); pr["bucket"] = pd.cut(pr.p, [0, .05, .1, .2, .4, .7, 1.0], include_lowest=True).astype(str)
pr.groupby("bucket").agg(txns=("y", "size"), fraud_rate=("y", "mean")).round(4).reset_index().to_csv(OUT + "score_buckets.csv", index=False)
# feature view (logistic coefficients, scaled)
names = list(lr.named_steps["p"].get_feature_names_out()); coef = lr.named_steps["m"].coef_[0]
pd.DataFrame({"feature": [n.split("__")[-1] for n in names], "coef": coef}).assign(abs=lambda x: x.coef.abs()).sort_values("abs", ascending=False).head(10).drop(columns="abs").round(3).to_csv(OUT + "fraud_drivers.csv", index=False)

# 4. reconciliation: transactions marked success vs settlement file
ok = t[t.status == "success"][["txn_id", "amount"]]
dups = s[s.txn_id.duplicated(keep=False)].txn_id.nunique()
sd = s.drop_duplicates("txn_id")
m = ok.merge(sd, on="txn_id", how="outer", indicator=True)
missing = int((m._merge == "left_only").sum()); unknown = int((m._merge == "right_only").sum())
both = m[m._merge == "both"]; amt_mis = both[(both.amount - both.settled_amount).abs() > 0.001]
rec = {"successful_txns": len(ok), "settlement_rows": len(s), "missing_in_settlement": missing, "unknown_in_settlement": unknown, "duplicate_settlement_ids": int(dups),
       "amount_mismatches": len(amt_mis), "amount_mismatch_value_inr": round(float((amt_mis.amount - amt_mis.settled_amount).abs().sum()), 2),
       "unsettled_value_inr": round(float(m[m._merge == "left_only"].amount.sum())),
       "clean_match_pct": round(100 * (len(both) - len(amt_mis)) / len(ok), 2)}
json.dump(rec, open(OUT + "reconciliation.json", "w"), indent=1)
overall = {"txns": len(t), "success_rate": round(float(t.ok.mean()), 4), "gmv_success_inr": round(float(t[t.ok == 1].amount.sum())), "fraud_rate": round(float(d.is_fraud.mean()), 4)}
json.dump(overall, open(OUT + "overall.json", "w"), indent=1)
print(json.dumps(metrics, indent=1)); print(tv.to_string()); print(th.to_string()); print(json.dumps(rec, indent=1)); print(json.dumps(overall))
