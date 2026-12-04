"""Simulate 60 days of payment transactions (SIMULATED, seeded). Fraud is rare (~1.3%) and signals are noisy,
so the model cannot score a perfect 1.0. Writes data/transactions.csv and data/settlements.csv."""
import numpy as np, pandas as pd
rng = np.random.default_rng(11)
N = 60000
start = pd.Timestamp("2026-09-01")
ts = start + pd.to_timedelta(rng.integers(0, 60 * 24 * 60, N), unit="m")
hour = ts.hour.values
method = rng.choice(["UPI", "Card", "Netbanking", "Wallet"], N, p=[.52, .30, .10, .08])
bank = rng.choice(["HDFC", "SBI", "ICICI", "Axis", "Kotak", "PNB"], N, p=[.24, .25, .2, .13, .1, .08])
cat = rng.choice(["grocery", "travel", "electronics", "digital_goods", "food", "utilities"], N, p=[.22, .12, .1, .1, .28, .18])
amount = np.round(np.exp(rng.normal(6.0, 1.0, N)), 2)           # median ~ Rs 400
intl = (method == "Card") & (rng.random(N) < .12)
new_device = rng.random(N) < .09
tx24 = 1 + rng.poisson(1.2, N)
ratio = np.round(np.exp(rng.normal(0, .6, N)), 2)                 # amount vs user's usual
# failures
p_fail = pd.Series(method).map({"UPI": .03, "Card": .06, "Netbanking": .08, "Wallet": .02}).values
p_fail = p_fail + np.where(bank == "PNB", .05, 0) + np.where(bank == "SBI", .015, 0) + np.where((hour >= 19) & (hour <= 22), .012, 0)
failed = rng.random(N) < p_fail
reason = np.where(failed, rng.choice(["bank_declined", "insufficient_funds", "timeout", "invalid_credentials"], N, p=[.3, .3, .3, .1]), "")
# fraud (signals are noisy)
z = (-5.6 + 1.3 * intl + 1.0 * new_device + .8 * (hour <= 5) + 1.3 * (ratio > 2.2) + .9 * (tx24 >= 5)
     + .5 * (method == "Card") + .8 * (cat == "digital_goods") + .0004 * np.minimum(amount, 5000))
fraud = rng.random(N) < 1 / (1 + np.exp(-z))
fraud &= ~failed
df = pd.DataFrame({"txn_id": [f"T{i:06d}" for i in range(N)], "ts": ts, "amount": amount, "method": method, "bank": bank,
                   "merchant_category": cat, "is_international": intl, "new_device": new_device, "txn_count_24h": tx24,
                   "amount_ratio": ratio, "status": np.where(failed, "failed", "success"), "failure_reason": reason, "is_fraud": fraud})
df.sort_values("ts").to_csv("../data/transactions.csv", index=False)
# settlement file from the 'bank': mostly matches; plant realistic breaks
s = df[df.status == "success"][["txn_id", "amount"]].copy()
s["settled_amount"] = s.amount
miss = rng.random(len(s)) < .004; s = s[~miss]                       # missing in settlement
idx = rng.choice(s.index, int(len(s) * .003), replace=False); s.loc[idx, "settled_amount"] = (s.loc[idx, "amount"] - rng.choice([1, 2, 5, 10], len(idx))).round(2)
dup = s.sample(int(len(s) * .001), random_state=1); s = pd.concat([s, dup])  # duplicates
extra = pd.DataFrame({"txn_id": [f"X{i:04d}" for i in range(15)], "amount": 100.0, "settled_amount": 100.0}); s = pd.concat([s, extra])
s.drop(columns="amount").to_csv("../data/settlements.csv", index=False)
print(df.shape, "fraud rate among successes", round(df[df.status == "success"].is_fraud.mean(), 4), "success rate", round((~failed).mean(), 3))
