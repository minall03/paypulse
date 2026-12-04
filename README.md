# PayPulse: payments analytics, fraud model and settlement reconciliation

**Question:** where do payments fail, how much fraud cost can a model remove once you price a false alarm, and does the money the bank settled match what we recorded?

**Live dashboard:** https://paypulse-fintech.streamlit.app/  
**Case study page:** https://minall03.github.io/paypulse/

> Data is **simulated** (60,000 UPI, card, netbanking and wallet payments over 60 days; seeded generator in `analysis/generate_data.py`). Numbers show the method, not real company results.

## Findings
- **Payment health:** success rate is 94.6% overall, but it varies a lot by route: wallet and UPI about 96-97%, netbanking about 91%, and the weakest bank and method pair (PNB card) about 87%. Routing fixes beat chasing the average.
- **Fraud model:** about 1.4% of successful payments are fraud. On a test window the model never saw, flagging at score 0.7 cuts fraud-related cost from ₹2.09 lakh to ₹1.33 lakh (**36% lower**), where a missed fraud costs its amount and each alert costs a ₹40 review. It catches 32% of fraud at 6% precision, so most alerts are false alarms. The saving comes from the cost trade-off, not accuracy.
- **Reconciliation:** 99.3% of successful payments match the settlement file. Breaks: 242 never settled (₹1.96 lakh), 169 amount mismatches, 56 duplicate settlement ids, 15 unknown ids.

## Method choices
- **Time-based split:** fit on days 1-35, choose the threshold on days 36-45, report on days 46-60. A random split would leak the future.
- **Threshold chosen on validation, not test.** An earlier version picked it on the test set, which flatters the result; fixed.
- **Fraud is scored on successful payments only,** since failed payments cannot lose money.
- **Honest model strength:** ROC AUC 0.73, PR AUC 0.05 against 0.013 for random guessing. Fraud is rare and the simulated signals are noisy, so this is a modest model. Logistic regression beat gradient boosting, so the simpler one is used.

## Structure
```
analysis/    generate_data.py (simulate) | analyze.py (health, model, reconciliation)
data/        transactions.csv | settlements.csv (simulated)
dashboard/   app.py + data/ (small outputs the app reads)
tests/       6 tests: data checks, no leakage, threshold on validation, cost arithmetic
.github/workflows/ci.yml
```
Run: `pip install -r requirements.txt && cd analysis && python generate_data.py && python analyze.py && cd .. && pytest -q && streamlit run dashboard/app.py`

## Limits
Simulated data and signals; the ₹40 review cost is an assumption; 182 test frauds is a small sample so the saving figure has real uncertainty; no real-time scoring.
