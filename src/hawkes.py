"""Fairness-penalized spatio-temporal Hawkes model on a grid, fitted by EM. Our own NumPy code.

Discrete-time version of the self-exciting model of Mohler et al. (2011, 2015) on 500 m cells
and weeks, with a log-linear covariate background and the accuracy-fairness penalty idea of
Mohler et al. (2018).

Intensity for cell i in target week t+1, using data up to week t only:

    lam[i,t] = mu[i,t] + theta_s * sum_k g_k Y[i, t-k] + theta_n * sum_k g_k Ynb[i, t-k]
    mu[i,t]  = exp(X[i,t,:] @ beta)                       (background: census, POIs, calendar, weather)
    g_k      = (1-r) r^k / (1 - r^K),  k = 0..K-1           (geometric decay over K weeks, sums to 1)

Y is the cell's own weekly count (self-excitation) and Ynb the sum over its 8 neighbor cells
(spatial spread). Counts are Poisson with mean lam.

EM: each crime is latently either a background event or the offspring of an earlier crime.
  E-step: split each count y into background B = y*mu/lam and offspring y*theta*phi/lam.
  M-step: theta = expected offspring / exposure (closed form); r by a 1-D search of the
          observed likelihood (ECME step); beta by maximizing the background Poisson likelihood MINUS the fairness penalty.

Fairness penalty (what makes the forecast fair, not only the evaluation): with groups G
(e.g. low / mid / high income cells), m_g is the group's average predicted intensity and m the
citywide average. The background M-step minimizes

    -(1/n) sum (B log mu - mu)  +  eta * sum_g (log m_g - log m)^2

so eta = 0 is the plain maximum-likelihood model and a larger eta pulls the groups' predicted
risk toward parity, which lowers how much more often the model flags low-income cells. The
trade-off is chosen by sweeping eta and reading accuracy and disparity on held-out data.
"""
import numpy as np
from scipy.optimize import minimize, minimize_scalar


def kernel(r, K):
    k = np.arange(K)
    return (1 - r) * r ** k / (1 - r ** K)


def lagged_sums(Y, K):
    """L[k][:, t] = Y[:, t-k] (zeros before the series starts); returned as array (K, N, T-1)."""
    N, T = Y.shape
    L = np.zeros((K, N, T - 1), dtype=np.float32)
    for k in range(K):
        L[k, :, k:] = Y[:, : T - 1 - k]
    return L


class FairHawkes:
    def __init__(self, K=52, eta=0.0, n_iter=40, burn_in=12, tol=1e-6, verbose=False):
        self.K, self.eta, self.n_iter, self.burn_in, self.tol, self.verbose = K, eta, n_iter, burn_in, tol, verbose

    # ---- helpers -------------------------------------------------------------------------
    def _phi(self, L, r):
        g = kernel(r, self.K).astype(np.float32)
        return np.tensordot(g, L, axes=1)  # (N, T-1)

    def _intensity(self, X, phis, phin, beta):
        mu = np.exp(np.clip(X @ beta, -20, 8))
        return mu, mu + self.theta_s * phis + self.theta_n * phin

    # ---- fitting -------------------------------------------------------------------------
    def fit(self, data, X, groups=None):
        Y, Ynb = data.Y, data.Ynb
        y = Y[:, 1:]
        rows = np.zeros_like(y, dtype=bool)
        rows[:, self.burn_in:] = data.is_train_t[None, self.burn_in:]
        self.Ls, self.Ln = lagged_sums(Y, self.K), lagged_sums(Ynb, self.K)
        Xf, yf = X[rows], y[rows]
        gf = None if groups is None else np.broadcast_to(groups[:, None], y.shape)[rows]

        # initialise: background = constant at 30% of the mean, triggering takes the rest
        D = X.shape[2]
        self.beta = np.zeros(D)
        self.beta[0] = np.log(0.3 * yf.mean() + 1e-9)
        self.theta_s, self.theta_n, self.r = 0.6, 0.05, 0.8
        self.history = []
        prev = -np.inf
        Lsr, Lnr = self.Ls[:, rows], self.Ln[:, rows]  # (K, n_rows) lagged histories of the fitting rows
        for it in range(self.n_iter):
            phis, phin = self._phi(self.Ls, self.r)[rows], self._phi(self.Ln, self.r)[rows]
            mu, lam = self._intensity(Xf, phis, phin, self.beta)
            ll = float(np.sum(yf * np.log(lam) - lam)) / len(yf)
            self.history.append(ll)
            if self.verbose:
                print(f"  iter {it:2d} ll/row {ll:.5f} theta_s {self.theta_s:.3f} theta_n {self.theta_n:.4f} "
                      f"r {self.r:.3f}", flush=True)
            if abs(ll - prev) < self.tol and self.eta == 0:
                break
            prev = ll
            # E-step
            w = yf / lam
            B = w * mu
            off_s, off_n = w * self.theta_s * phis, w * self.theta_n * phin
            # CM-step for the kernel decay r (ECME, Liu & Rubin 1994): maximize the observed
            # log-likelihood over r with beta and theta held fixed. A plain EM step for r moves it
            # only slightly per iteration, so the ECME step converges much faster.
            def neg_ll(r):
                g = kernel(r, self.K).astype(np.float32)
                lam_r = mu + self.theta_s * (g @ Lsr) + self.theta_n * (g @ Lnr)
                return -float(np.sum(yf * np.log(lam_r) - lam_r))

            self.r = float(minimize_scalar(neg_ll, bounds=(0.05, 0.995), method="bounded",
                                           options={"xatol": 1e-4}).x)
            # M-step: branching ratios (closed form)
            phis_new, phin_new = self._phi(self.Ls, self.r)[rows], self._phi(self.Ln, self.r)[rows]
            self.theta_s = off_s.sum() / max(phis_new.sum(), 1e-9)
            self.theta_n = off_n.sum() / max(phin_new.sum(), 1e-9)
            # M-step: background coefficients with the fairness penalty
            trig = self.theta_s * phis_new + self.theta_n * phin_new
            self.beta = self._fit_beta(Xf, B, trig, gf)
        self.ll_train = self.history[-1]
        return self

    def _fit_beta(self, Xf, B, trig, gf):
        n = len(B)
        eta = self.eta
        if gf is not None and eta > 0:
            labels = np.unique(gf)
            masks = [gf == g for g in labels]

        def f(beta):
            z = np.clip(Xf @ beta, -20, 8)
            mu = np.exp(z)
            obj = -(np.sum(B * z) - np.sum(mu)) / n
            grad = -(Xf.T @ (B - mu)) / n
            if gf is not None and eta > 0:
                lam = mu + trig
                m = lam.mean()
                dm = Xf.T @ mu / n
                pen, gpen = 0.0, np.zeros_like(beta)
                for msk in masks:
                    mg = lam[msk].mean()
                    dmg = Xf[msk].T @ mu[msk] / msk.sum()
                    d = np.log(mg) - np.log(m)
                    pen += d * d
                    gpen += 2 * d * (dmg / mg - dm / m)
                obj += eta * pen
                grad += eta * gpen
            return obj, grad

        res = minimize(f, self.beta, jac=True, method="L-BFGS-B", options={"maxiter": 200})
        return res.x

    # ---- prediction ----------------------------------------------------------------------
    def predict(self, X):
        """Forecast lam[i, t] for target week t+1 for every row (i, t)."""
        phis, phin = self._phi(self.Ls, self.r), self._phi(self.Ln, self.r)
        mu, lam = self._intensity(X, phis, phin, self.beta)
        return lam, mu

    def params(self, names):
        return {"theta_self": float(self.theta_s), "theta_neighbors": float(self.theta_n),
                "decay_r": float(self.r), "mean_lag_weeks": float(self.r / (1 - self.r)),
                "beta": dict(zip(names, map(float, self.beta)))}
