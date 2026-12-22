"""
04_data_mining_prediction.py
Implementasi Data Mining Prediktif (Klasifikasi Pembatalan Reservasi - is_canceled)
menggunakan implementasi vektorisasi NumPy (bebas kendala DLL Windows Smart App Control):
  - Membuang fitur data leakage (reservation_status, reservation_status_date)
  - Stratified 80/20 Train-Test Split (random_state=42)
  - Membandingkan 4 algoritma klasifikasi:
      1. Logistic Regression (L2-Regularized)
      2. Decision Tree (CART Gini)
      3. Random Forest (Bagged CART + Feature Subsampling)
      4. Gradient Boosted Decision Trees (GBDT Log-Loss)
  - Evaluasi: Accuracy, Precision, Recall, F1-Score, ROC-AUC, Confusion Matrix, Feature Importance
  - Scoring probabilitas pembatalan & kategori risiko (Low / Medium / High Risk) untuk KPI #5 & Dashboard
"""

import json
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC_DIR = os.path.join(BASE_DIR, "data", "processed")
CHART_DIR = os.path.join(BASE_DIR, "outputs", "charts")
DASH_DIR = os.path.join(BASE_DIR, "outputs", "dashboard_data")
os.makedirs(CHART_DIR, exist_ok=True)
os.makedirs(DASH_DIR, exist_ok=True)

plt.rcParams.update({
    "figure.facecolor": "white",
    "axes.facecolor": "#F8FAFC",
    "axes.grid": True,
    "grid.alpha": 0.35,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "font.size": 10,
})


def sigmoid(z):
    z = np.clip(z, -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z))


def stratified_split(y, test_size=0.20, seed=42):
    rng = np.random.default_rng(seed)
    idx0 = np.where(y == 0)[0]
    idx1 = np.where(y == 1)[0]
    rng.shuffle(idx0)
    rng.shuffle(idx1)
    n0 = int(len(idx0) * test_size)
    n1 = int(len(idx1) * test_size)
    test_idx = np.concatenate([idx0[:n0], idx1[:n1]])
    train_idx = np.concatenate([idx0[n0:], idx1[n1:]])
    rng.shuffle(test_idx)
    rng.shuffle(train_idx)
    return train_idx, test_idx


def compute_metrics(y_true, y_prob, thresh=0.5):
    y_pred = (y_prob >= thresh).astype(int)
    tp = int(((y_true == 1) & (y_pred == 1)).sum())
    tn = int(((y_true == 0) & (y_pred == 0)).sum())
    fp = int(((y_true == 0) & (y_pred == 1)).sum())
    fn = int(((y_true == 1) & (y_pred == 0)).sum())
    acc = (tp + tn) / max(len(y_true), 1)
    prec = tp / max(tp + fp, 1)
    rec = tp / max(tp + fn, 1)
    f1 = 2 * prec * rec / max(prec + rec, 1e-12)

    # ROC curve & AUC (trapezoidal)
    order = np.argsort(-y_prob)
    y_sorted = y_true[order]
    tps = np.cumsum(y_sorted == 1)
    fps = np.cumsum(y_sorted == 0)
    tpr = np.concatenate([[0.0], tps / max(tps[-1], 1)])
    fpr = np.concatenate([[0.0], fps / max(fps[-1], 1)])
    auc = float(np.trapezoid(tpr, fpr))

    # Downsample ROC curve for plotting
    step = max(1, len(fpr) // 300)
    return {
        "accuracy": round(float(acc), 4),
        "precision": round(float(prec), 4),
        "recall": round(float(rec), 4),
        "f1_score": round(float(f1), 4),
        "roc_auc": round(float(auc), 4),
    }, np.array([[tn, fp], [fn, tp]]), (fpr[::step], tpr[::step])


# --- 1. Logistic Regression (L2-Regularized IRLS / Newton-CG mini-batch Adam) ---
class NumpyLogisticRegression:
    def __init__(self, lr=0.08, epochs=250, l2=1e-4):
        self.lr = lr
        self.epochs = epochs
        self.l2 = l2

    def fit(self, X, y):
        self.mean_ = X.mean(axis=0)
        self.std_ = np.where(X.std(axis=0) < 1e-8, 1.0, X.std(axis=0))
        Xs = (X - self.mean_) / self.std_
        n, d = Xs.shape
        self.w = np.zeros(d, dtype=np.float64)
        self.b = float(np.log((y.mean() + 1e-6) / (1.0 - y.mean() + 1e-6)))
        m_w = np.zeros(d)
        v_w = np.zeros(d)
        m_b = 0.0
        v_b = 0.0
        beta1, beta2, eps = 0.9, 0.999, 1e-8
        for t in range(1, self.epochs + 1):
            p = sigmoid(Xs @ self.w + self.b)
            diff = (p - y) / n
            gw = Xs.T @ diff + self.l2 * self.w
            gb = float(diff.sum())
            m_w = beta1 * m_w + (1 - beta1) * gw
            v_w = beta2 * v_w + (1 - beta2) * (gw * gw)
            m_b = beta1 * m_b + (1 - beta1) * gb
            v_b = beta2 * v_b + (1 - beta2) * (gb * gb)
            mw_hat = m_w / (1 - beta1 ** t)
            vw_hat = v_w / (1 - beta2 ** t)
            mb_hat = m_b / (1 - beta1 ** t)
            vb_hat = v_b / (1 - beta2 ** t)
            self.w -= self.lr * mw_hat / (np.sqrt(vw_hat) + eps)
            self.b -= self.lr * mb_hat / (np.sqrt(vb_hat) + eps)
        return self

    def predict_proba(self, X):
        Xs = (X - self.mean_) / self.std_
        return sigmoid(Xs @ self.w + self.b)


# --- 2. Histogram-Binned Fast Tree (for CART Decision Tree, Random Forest, and GBDT) ---
def bin_features(X_train, X_test, X_all, n_bins=32):
    """Quantile-bin each feature into uint8 [0..n_bins-1] for ultra-fast vectorized splits."""
    n_feat = X_train.shape[1]
    edges_list = []
    Xb_tr = np.empty(X_train.shape, dtype=np.uint8)
    Xb_te = np.empty(X_test.shape, dtype=np.uint8)
    Xb_all = np.empty(X_all.shape, dtype=np.uint8)
    q = np.linspace(0, 1, n_bins + 1)[1:-1]
    for j in range(n_feat):
        col = X_train[:, j]
        uniq = np.unique(col)
        if len(uniq) <= n_bins:
            edges = (uniq[:-1] + uniq[1:]) / 2.0 if len(uniq) > 1 else np.array([])
        else:
            edges = np.unique(np.quantile(col, q))
        edges_list.append(edges)
        Xb_tr[:, j] = np.searchsorted(edges, X_train[:, j]).astype(np.uint8)
        Xb_te[:, j] = np.searchsorted(edges, X_test[:, j]).astype(np.uint8)
        Xb_all[:, j] = np.searchsorted(edges, X_all[:, j]).astype(np.uint8)
    return Xb_tr, Xb_te, Xb_all, [len(e) + 1 for e in edges_list]


class FastHistTree:
    """Fast histogram-based tree supporting Gini classification and GBDT second-order (g, h) gain."""

    def __init__(self, max_depth=8, min_samples_leaf=30, max_features=None, mode="gini", reg_lambda=2.0, rng=None):
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf
        self.max_features = max_features
        self.mode = mode
        self.reg_lambda = reg_lambda
        self.rng = rng or np.random.default_rng(42)
        self.feature_importances_ = None

    def fit(self, Xb, y_or_g, h=None, bin_counts=None):
        n_samples, n_features = Xb.shape
        self.bin_counts = bin_counts
        self.feature_importances_ = np.zeros(n_features, dtype=np.float64)
        idx = np.arange(n_samples)
        self.root = self._build(Xb, y_or_g, h, idx, 0)
        return self

    def _leaf_value(self, y_or_g, h, idx):
        if self.mode == "gini":
            return float(y_or_g[idx].mean())
        else:
            G = float(y_or_g[idx].sum())
            H = float(h[idx].sum())
            return -G / (H + self.reg_lambda)

    def _build(self, Xb, y_or_g, h, idx, depth):
        n = len(idx)
        if depth >= self.max_depth or n < 2 * self.min_samples_leaf:
            return {"leaf": True, "val": self._leaf_value(y_or_g, h, idx)}
        if self.mode == "gini":
            p = y_or_g[idx].mean()
            if p <= 1e-6 or p >= 1.0 - 1e-6:
                return {"leaf": True, "val": float(p)}

        n_features = Xb.shape[1]
        if self.max_features is not None and self.max_features < n_features:
            feats = self.rng.choice(n_features, size=self.max_features, replace=False)
        else:
            feats = range(n_features)

        best_gain = 0.0
        best_feat = -1
        best_thr = -1

        if self.mode == "gini":
            y_sub = y_or_g[idx]
            tot_pos = float(y_sub.sum())
            tot_n = float(n)
            parent_imp = 1.0 - (tot_pos / tot_n) ** 2 - ((tot_n - tot_pos) / tot_n) ** 2

            for j in feats:
                nb = self.bin_counts[j]
                if nb <= 1:
                    continue
                col = Xb[idx, j]
                cnt = np.bincount(col, minlength=nb).astype(np.float64)
                pos = np.bincount(col, weights=y_sub, minlength=nb)
                l_cnt = np.cumsum(cnt)[:-1]
                l_pos = np.cumsum(pos)[:-1]
                r_cnt = tot_n - l_cnt
                r_pos = tot_pos - l_pos
                valid = (l_cnt >= self.min_samples_leaf) & (r_cnt >= self.min_samples_leaf)
                if not np.any(valid):
                    continue
                l_p = np.divide(l_pos, l_cnt, out=np.zeros_like(l_pos), where=valid)
                r_p = np.divide(r_pos, r_cnt, out=np.zeros_like(r_pos), where=valid)
                l_imp = 1.0 - l_p ** 2 - (1.0 - l_p) ** 2
                r_imp = 1.0 - r_p ** 2 - (1.0 - r_p) ** 2
                gain = np.where(valid, tot_n * parent_imp - (l_cnt * l_imp + r_cnt * r_imp), -1.0)
                k = int(np.argmax(gain))
                if gain[k] > best_gain:
                    best_gain = float(gain[k])
                    best_feat = int(j)
                    best_thr = k
        else:
            g_sub = y_or_g[idx]
            h_sub = h[idx]
            tot_G = float(g_sub.sum())
            tot_H = float(h_sub.sum())
            parent_score = (tot_G * tot_G) / (tot_H + self.reg_lambda)

            for j in feats:
                nb = self.bin_counts[j]
                if nb <= 1:
                    continue
                col = Xb[idx, j]
                cnt = np.bincount(col, minlength=nb)
                g_hist = np.bincount(col, weights=g_sub, minlength=nb)
                h_hist = np.bincount(col, weights=h_sub, minlength=nb)
                l_cnt = np.cumsum(cnt)[:-1]
                r_cnt = n - l_cnt
                valid = (l_cnt >= self.min_samples_leaf) & (r_cnt >= self.min_samples_leaf)
                if not np.any(valid):
                    continue
                l_G = np.cumsum(g_hist)[:-1]
                l_H = np.cumsum(h_hist)[:-1]
                r_G = tot_G - l_G
                r_H = tot_H - l_H
                score = (l_G * l_G) / (l_H + self.reg_lambda) + (r_G * r_G) / (r_H + self.reg_lambda) - parent_score
                gain = np.where(valid, score, -1.0)
                k = int(np.argmax(gain))
                if gain[k] > best_gain:
                    best_gain = float(gain[k])
                    best_feat = int(j)
                    best_thr = k

        if best_feat == -1 or best_gain <= 1e-6:
            return {"leaf": True, "val": self._leaf_value(y_or_g, h, idx)}

        self.feature_importances_[best_feat] += best_gain
        left_mask = Xb[idx, best_feat] <= best_thr
        left_node = self._build(Xb, y_or_g, h, idx[left_mask], depth + 1)
        right_node = self._build(Xb, y_or_g, h, idx[~left_mask], depth + 1)
        return {"leaf": False, "feat": best_feat, "thr": best_thr, "left": left_node, "right": right_node}

    def predict(self, Xb):
        out = np.empty(Xb.shape[0], dtype=np.float64)
        self._pred_node(self.root, Xb, np.arange(Xb.shape[0]), out)
        return out

    def _pred_node(self, node, Xb, idx, out):
        if len(idx) == 0:
            return
        if node["leaf"]:
            out[idx] = node["val"]
            return
        mask = Xb[idx, node["feat"]] <= node["thr"]
        self._pred_node(node["left"], Xb, idx[mask], out)
        self._pred_node(node["right"], Xb, idx[~mask], out)


class FastRandomForest:
    def __init__(self, n_estimators=35, max_depth=12, min_samples_leaf=20, seed=42):
        self.n_estimators = n_estimators
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf
        self.seed = seed

    def fit(self, Xb, y, bin_counts):
        rng = np.random.default_rng(self.seed)
        n, d = Xb.shape
        max_f = max(4, int(np.sqrt(d) * 1.4))
        self.trees = []
        self.feature_importances_ = np.zeros(d, dtype=np.float64)
        for _ in range(self.n_estimators):
            boot = rng.integers(0, n, size=n)
            tree = FastHistTree(
                max_depth=self.max_depth,
                min_samples_leaf=self.min_samples_leaf,
                max_features=max_f,
                mode="gini",
                rng=rng,
            )
            tree.fit(Xb[boot], y[boot], bin_counts=bin_counts)
            self.trees.append(tree)
            self.feature_importances_ += tree.feature_importances_
        total = self.feature_importances_.sum()
        if total > 0:
            self.feature_importances_ /= total
        return self

    def predict_proba(self, Xb):
        preds = np.mean([t.predict(Xb) for t in self.trees], axis=0)
        return np.clip(preds, 0.0, 1.0)


class FastGBDT:
    def __init__(self, n_estimators=90, learning_rate=0.10, max_depth=6, min_samples_leaf=30, reg_lambda=2.0, seed=42):
        self.n_estimators = n_estimators
        self.learning_rate = learning_rate
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf
        self.reg_lambda = reg_lambda
        self.seed = seed

    def fit(self, Xb, y, bin_counts):
        rng = np.random.default_rng(self.seed)
        p0 = np.clip(y.mean(), 1e-6, 1.0 - 1e-6)
        self.init_score = float(np.log(p0 / (1.0 - p0)))
        F = np.full(len(y), self.init_score, dtype=np.float64)
        self.trees = []
        self.feature_importances_ = np.zeros(Xb.shape[1], dtype=np.float64)
        for _ in range(self.n_estimators):
            p = sigmoid(F)
            g = p - y
            h = np.maximum(p * (1.0 - p), 1e-6)
            tree = FastHistTree(
                max_depth=self.max_depth,
                min_samples_leaf=self.min_samples_leaf,
                mode="gbdt",
                reg_lambda=self.reg_lambda,
                rng=rng,
            )
            tree.fit(Xb, g, h=h, bin_counts=bin_counts)
            F += self.learning_rate * tree.predict(Xb)
            self.trees.append(tree)
            self.feature_importances_ += tree.feature_importances_
        total = self.feature_importances_.sum()
        if total > 0:
            self.feature_importances_ /= total
        return self

    def predict_proba(self, Xb):
        F = np.full(Xb.shape[0], self.init_score, dtype=np.float64)
        for t in self.trees:
            F += self.learning_rate * t.predict(Xb)
        return sigmoid(F)


def main():
    df = pd.read_csv(os.path.join(PROC_DIR, "hotel_bookings_clean.csv"))

    # Fitur prediktif (TANPA reservation_status & reservation_status_date -> cegah data leakage)
    num_features = [
        "lead_time", "stays_in_weekend_nights", "stays_in_week_nights", "total_nights",
        "adults", "children", "babies", "total_guests",
        "is_repeated_guest", "previous_cancellations", "previous_bookings_not_canceled",
        "booking_changes", "days_in_waiting_list", "adr",
        "required_car_parking_spaces", "total_of_special_requests",
        "room_changed_flag", "is_weekend", "is_portugal_holiday", "has_company",
    ]
    cat_features = [
        "hotel", "season", "market_type", "region",
        "market_segment", "distribution_channel",
        "deposit_type", "customer_type", "meal", "reserved_room_type",
    ]

    X_df = pd.get_dummies(df[num_features + cat_features], columns=cat_features, drop_first=False, dtype=float)
    feat_names = list(X_df.columns)
    X_all = X_df.values.astype(np.float64)
    y_all = df["is_canceled"].astype(int).values

    train_idx, test_idx = stratified_split(y_all, test_size=0.20, seed=42)
    X_train, y_train = X_all[train_idx], y_all[train_idx]
    X_test, y_test = X_all[test_idx], y_all[test_idx]

    Xb_tr, Xb_te, Xb_all, bin_counts = bin_features(X_train, X_test, X_all, n_bins=32)

    results = {}
    roc_data = {}
    cms = {}
    all_probs = {}

    print("Training 4 classification models on", len(y_train), "train /", len(y_test), "test rows...")

    # Model 1: Logistic Regression
    lr = NumpyLogisticRegression(lr=0.08, epochs=250, l2=1e-4).fit(X_train, y_train)
    p_lr = lr.predict_proba(X_test)
    results["Logistic Regression"], cms["Logistic Regression"], roc_data["Logistic Regression"] = compute_metrics(y_test, p_lr)
    all_probs["Logistic Regression"] = lambda: lr.predict_proba(X_all)

    # Model 2: Decision Tree
    dt = FastHistTree(max_depth=10, min_samples_leaf=30, mode="gini").fit(Xb_tr, y_train, bin_counts=bin_counts)
    p_dt = dt.predict(Xb_te)
    results["Decision Tree"], cms["Decision Tree"], roc_data["Decision Tree"] = compute_metrics(y_test, p_dt)
    all_probs["Decision Tree"] = lambda: dt.predict(Xb_all)

    # Model 3: Random Forest
    rf = FastRandomForest(n_estimators=35, max_depth=12, min_samples_leaf=20, seed=42).fit(Xb_tr, y_train, bin_counts)
    p_rf = rf.predict_proba(Xb_te)
    results["Random Forest"], cms["Random Forest"], roc_data["Random Forest"] = compute_metrics(y_test, p_rf)
    all_probs["Random Forest"] = lambda: rf.predict_proba(Xb_all)

    # Model 4: Gradient Boosted Decision Trees (GBDT)
    gbdt = FastGBDT(n_estimators=90, learning_rate=0.10, max_depth=6, min_samples_leaf=30, reg_lambda=2.0, seed=42).fit(
        Xb_tr, y_train, bin_counts
    )
    p_gbdt = gbdt.predict_proba(Xb_te)
    results["Gradient Boosting (GBDT)"], cms["Gradient Boosting (GBDT)"], roc_data["Gradient Boosting (GBDT)"] = compute_metrics(
        y_test, p_gbdt
    )
    all_probs["Gradient Boosting (GBDT)"] = lambda: gbdt.predict_proba(Xb_all)

    for name, m in results.items():
        print(f"  {name:26s} | Acc={m['accuracy']:.4f} | Prec={m['precision']:.4f} | Rec={m['recall']:.4f} | F1={m['f1_score']:.4f} | AUC={m['roc_auc']:.4f}")

    best_name = max(results.keys(), key=lambda k: results[k]["roc_auc"])
    best_auc = results[best_name]["roc_auc"]
    best_cm = cms[best_name]

    # Top 12 Feature Importances dari model terbaik berbasis tree (GBDT / RF)
    imp = gbdt.feature_importances_ if best_name == "Gradient Boosting (GBDT)" else rf.feature_importances_
    top_idx = np.argsort(imp)[::-1][:12]
    top_features = [
        {"feature": feat_names[i], "importance": round(float(imp[i]), 4)}
        for i in top_idx
    ]

    # Scoring seluruh dataset menggunakan model terbaik
    df["cancel_risk_prob"] = np.round(all_probs[best_name](), 4)
    df["cancel_risk_tier"] = pd.cut(
        df["cancel_risk_prob"],
        bins=[-0.01, 0.35, 0.65, 1.01],
        labels=["Low Risk", "Medium Risk", "High Risk"],
    ).astype(str)
    df["revenue_at_risk"] = np.where(
        df["cancel_risk_tier"] == "High Risk", df["estimated_revenue"], 0.0
    ).round(2)

    pred_cols = [
        "full_date", "arrival_date_year", "month_num", "season", "hotel",
        "country_code", "country_name", "region", "market_type",
        "market_segment", "distribution_channel", "deposit_type", "customer_type",
        "lead_time", "total_nights", "total_guests", "adr",
        "estimated_revenue", "realized_revenue", "revenue_loss",
        "is_canceled", "cancel_risk_prob", "cancel_risk_tier", "revenue_at_risk",
    ]
    df[pred_cols].to_csv(os.path.join(PROC_DIR, "booking_predictions.csv"), index=False)

    # --- Hitung 5 KPI Utama Perspektif Keuangan + Status Pencapaian ---
    realized = df[df["is_canceled"] == 0]
    kpi_1_adr = round(float(realized["adr"].mean()), 2)
    kpi_2_cancel = round(float(df["is_canceled"].mean() * 100), 2)
    kpi_3_revloss = round(float(df["revenue_loss"].sum() / df["estimated_revenue"].sum() * 100), 2)
    kpi_4_alos = round(float(realized["total_nights"].mean()), 2)
    kpi_5_highrisk = round(float((df["cancel_risk_tier"] == "High Risk").mean() * 100), 2)

    kpis = [
        {
            "no": 1,
            "kpi": "Average Daily Rate (ADR) Terealisasi",
            "actual": kpi_1_adr,
            "unit": "EUR",
            "target": ">= 100.00 EUR",
            "status": "TERCAPAI" if kpi_1_adr >= 100.0 else "TIDAK TERCAPAI",
        },
        {
            "no": 2,
            "kpi": "Tingkat Pembatalan Reservasi (Cancellation Rate)",
            "actual": kpi_2_cancel,
            "unit": "%",
            "target": "<= 25.00%",
            "status": "TERCAPAI" if kpi_2_cancel <= 25.0 else "TIDAK TERCAPAI",
        },
        {
            "no": 3,
            "kpi": "Persentase Pendapatan Hilang (Revenue Loss Rate)",
            "actual": kpi_3_revloss,
            "unit": "%",
            "target": "<= 20.00%",
            "status": "TERCAPAI" if kpi_3_revloss <= 20.0 else "TIDAK TERCAPAI",
        },
        {
            "no": 4,
            "kpi": "Rata-rata Lama Menginap (ALOS Check-Out)",
            "actual": kpi_4_alos,
            "unit": "Malam",
            "target": ">= 3.00 Malam",
            "status": "TERCAPAI" if kpi_4_alos >= 3.0 else "TIDAK TERCAPAI",
        },
        {
            "no": 5,
            "kpi": "Proporsi Reservasi Berisiko Tinggi Batal (Data Mining)",
            "actual": kpi_5_highrisk,
            "unit": "%",
            "target": "<= 25.00%",
            "status": "TERCAPAI" if kpi_5_highrisk <= 25.0 else "TIDAK TERCAPAI",
        },
    ]

    tier_dist = df.groupby("cancel_risk_tier").agg(
        bookings=("is_canceled", "count"),
        actual_cancel_rate_pct=("is_canceled", lambda s: round(float(s.mean() * 100), 2)),
        estimated_revenue_eur=("estimated_revenue", lambda s: round(float(s.sum()), 2)),
    ).to_dict(orient="index")

    kpi_payload = {
        "best_model": best_name,
        "best_model_roc_auc": best_auc,
        "total_clean_bookings": int(len(df)),
        "total_estimated_revenue_eur": round(float(df["estimated_revenue"].sum()), 2),
        "total_realized_revenue_eur": round(float(df["realized_revenue"].sum()), 2),
        "total_revenue_loss_eur": round(float(df["revenue_loss"].sum()), 2),
        "total_revenue_at_risk_high_tier_eur": round(float(df["revenue_at_risk"].sum()), 2),
        "risk_tier_distribution": tier_dist,
        "kpis": kpis,
    }

    with open(os.path.join(BASE_DIR, "outputs", "model_evaluation.json"), "w", encoding="utf-8") as f:
        json.dump({
            "best_model": best_name,
            "models": results,
            "best_confusion_matrix": best_cm.tolist(),
            "top_features": top_features,
        }, f, indent=2)

    with open(os.path.join(BASE_DIR, "outputs", "kpi_summary.json"), "w", encoding="utf-8") as f:
        json.dump(kpi_payload, f, indent=2)

    # --- Ekspor CSV Agregat Siap Upload Looker Studio / Power BI ---
    pd.DataFrame(kpis).to_csv(os.path.join(DASH_DIR, "01_kpi_cards.csv"), index=False)

    df["year_month"] = df["arrival_date_year"].astype(str) + "-" + df["month_num"].astype(str).str.zfill(2)
    monthly = df.groupby(["year_month", "arrival_date_year", "month_num", "season", "hotel"]).agg(
        total_bookings=("is_canceled", "count"),
        canceled_bookings=("is_canceled", "sum"),
        cancel_rate_pct=("is_canceled", lambda s: round(float(s.mean() * 100), 2)),
        avg_adr=("adr", lambda s: round(float(s.mean()), 2)),
        realized_revenue=("realized_revenue", lambda s: round(float(s.sum()), 2)),
        revenue_loss=("revenue_loss", lambda s: round(float(s.sum()), 2)),
        high_risk_bookings=("cancel_risk_tier", lambda s: int((s == "High Risk").sum())),
        revenue_at_risk=("revenue_at_risk", lambda s: round(float(s.sum()), 2)),
    ).reset_index()
    monthly.to_csv(os.path.join(DASH_DIR, "02_monthly_hotel_performance.csv"), index=False)

    seg_risk = df.groupby(["hotel", "market_segment", "deposit_type", "cancel_risk_tier"]).agg(
        bookings=("is_canceled", "count"),
        actual_canceled=("is_canceled", "sum"),
        avg_lead_time=("lead_time", lambda s: round(float(s.mean()), 1)),
        avg_adr=("adr", lambda s: round(float(s.mean()), 2)),
        estimated_revenue=("estimated_revenue", lambda s: round(float(s.sum()), 2)),
        revenue_loss=("revenue_loss", lambda s: round(float(s.sum()), 2)),
    ).reset_index()
    seg_risk.to_csv(os.path.join(DASH_DIR, "03_segment_deposit_risk.csv"), index=False)

    country_agg = df.groupby(["country_code", "country_name", "region", "market_type"]).agg(
        bookings=("is_canceled", "count"),
        cancel_rate_pct=("is_canceled", lambda s: round(float(s.mean() * 100), 2)),
        avg_adr=("adr", lambda s: round(float(s.mean()), 2)),
        realized_revenue=("realized_revenue", lambda s: round(float(s.sum()), 2)),
        revenue_loss=("revenue_loss", lambda s: round(float(s.sum()), 2)),
    ).reset_index().sort_values("bookings", ascending=False)
    country_agg.to_csv(os.path.join(DASH_DIR, "04_country_region_summary.csv"), index=False)

    # --- CHART 5: Model Comparison ---
    df_res = pd.DataFrame(results).T[["accuracy", "precision", "recall", "f1_score", "roc_auc"]]
    ax = df_res.plot(kind="bar", figsize=(11, 4.8), width=0.72)
    ax.set_title("Perbandingan Performa 4 Model Klasifikasi Prediksi Pembatalan", fontweight="bold")
    ax.set_ylabel("Skor (0 - 1)")
    ax.set_ylim(0.55, 1.0)
    ax.tick_params(axis="x", rotation=10)
    ax.legend(loc="lower right", frameon=True)
    plt.tight_layout()
    plt.savefig(os.path.join(CHART_DIR, "05_dm_model_comparison.png"), dpi=150)
    plt.close()

    # --- CHART 6: Confusion Matrix & ROC Curve ---
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    axes[0].imshow(best_cm, cmap="Blues")
    axes[0].set_title(f"Confusion Matrix – {best_name}", fontweight="bold")
    axes[0].set_xticks([0, 1])
    axes[0].set_yticks([0, 1])
    axes[0].set_xticklabels(["Pred: Tidak Batal", "Pred: Batal"])
    axes[0].set_yticklabels(["Aktual: Tidak Batal", "Aktual: Batal"])
    for i in range(2):
        for j in range(2):
            axes[0].text(
                j, i, f"{best_cm[i, j]:,}",
                ha="center", va="center",
                color="white" if best_cm[i, j] > best_cm.max() / 2 else "black",
                fontsize=12, fontweight="bold",
            )
    axes[0].grid(False)

    for name, (fpr, tpr) in roc_data.items():
        axes[1].plot(fpr, tpr, linewidth=2, label=f"{name} (AUC={results[name]['roc_auc']:.4f})")
    axes[1].plot([0, 1], [0, 1], "k--", alpha=0.5)
    axes[1].set_title("Kurva ROC Perbandingan Model", fontweight="bold")
    axes[1].set_xlabel("False Positive Rate")
    axes[1].set_ylabel("True Positive Rate")
    axes[1].legend(loc="lower right", frameon=True)
    plt.tight_layout()
    plt.savefig(os.path.join(CHART_DIR, "06_dm_confusion_matrix_roc.png"), dpi=150)
    plt.close()

    # --- CHART 7: Feature Importance ---
    fi_df = pd.DataFrame(top_features).iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 5.2))
    ax.barh(fi_df["feature"], fi_df["importance"], color="#1D4ED8")
    ax.set_title(f"Top 12 Fitur Paling Berpengaruh terhadap Pembatalan ({best_name})", fontweight="bold")
    ax.set_xlabel("Relative Gain Importance")
    plt.tight_layout()
    plt.savefig(os.path.join(CHART_DIR, "07_dm_feature_importance.png"), dpi=150)
    plt.close()

    print(f"\n[OK] Best model: {best_name} (ROC-AUC = {best_auc:.4f})")
    print("[OK] KPI Summary:")
    for k in kpis:
        print(f"  KPI {k['no']}: {k['kpi']} = {k['actual']} {k['unit']} (Target {k['target']}) -> {k['status']}")


if __name__ == "__main__":
    main()
