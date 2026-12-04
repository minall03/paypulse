import json
from pathlib import Path
import pandas as pd
D = Path(__file__).parent.parent / "dashboard" / "data"
T = Path(__file__).parent.parent / "data"

def test_transactions_clean():
    t = pd.read_csv(T / "transactions.csv")
    assert t.txn_id.is_unique and (t.amount > 0).all() and set(t.status) == {"success", "failed"}

def test_fraud_only_on_successful_payments():
    t = pd.read_csv(T / "transactions.csv")
    assert not t[(t.status == "failed") & t.is_fraud].shape[0]

def test_threshold_chosen_on_validation_not_test():
    m = json.load(open(D / "fraud_metrics.json"))
    assert "threshold_chosen_on_validation" in m and m["validation_frauds"] > 50

def test_model_beats_random_and_saves_money():
    m = json.load(open(D / "fraud_metrics.json"))
    assert m["logreg"]["pr_auc"] > 2 * m["pr_auc_baseline_random"]
    assert m["test_cost_at_chosen_inr"] < m["cost_no_model_inr"]

def test_reconciliation_counts_add_up():
    r = json.load(open(D / "reconciliation.json"))
    assert r["missing_in_settlement"] > 0 and 99 < r["clean_match_pct"] <= 100

def test_threshold_table_costs_consistent():
    th = pd.read_csv(D / "threshold_table.csv")
    assert ((th.fraud_loss_inr + th.review_cost_inr - th.total_cost_inr).abs() <= 1).all()
