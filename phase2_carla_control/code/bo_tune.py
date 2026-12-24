"""Bayesian optimisation for a few continuous controller parameters (numpy only; no CARLA).
Intended protocol for E13 (decided after E11/E12; nothing here is run on CARLA yet):
  * parameters scaled to the unit cube; each candidate is evaluated on a BATCH of paired seeds (common random numbers: every candidate sees the same seeds) and the evaluation returns
    (mean objective, standard error of that mean); the GP uses the standard errors as heteroscedastic noise;
  * acquisition: expected improvement over the best posterior mean at the evaluated points (a plug-in approximation of noisy EI, NOT the exact quasi-Monte-Carlo noisy EI of Letham et al. 2019);
  * the chosen configuration is validated on fresh seeds against the reference; the BO seeds are never used for the final claim.
Matern-5/2 kernel; length scale and signal variance from a small grid by marginal likelihood."""
import math
from typing import Callable, List, Optional, Sequence, Tuple

import numpy as np


def matern52(A: np.ndarray, B: np.ndarray, ls: float, var: float) -> np.ndarray:
    d = np.sqrt(np.maximum(((A[:, None, :] - B[None, :, :]) ** 2).sum(-1), 0.0)) / ls
    s5 = math.sqrt(5.0)
    return var * (1.0 + s5 * d + 5.0 * d * d / 3.0) * np.exp(-s5 * d)


class GP:
    def __init__(self, X: np.ndarray, y: np.ndarray, se: np.ndarray, ls: Optional[float] = None, var: Optional[float] = None) -> None:
        self.X, self.mu0 = X, float(np.mean(y))
        self.y, self.n2 = y - self.mu0, np.maximum(se, 1e-6) ** 2
        best = None
        for l in ([ls] if ls else [0.15, 0.25, 0.4, 0.7, 1.2]):
            for v in ([var] if var else [0.25 * max(np.var(y), 1e-8), np.var(y) + 1e-8, 4.0 * np.var(y) + 1e-8]):
                ll = self._loglik(l, v)
                if best is None or ll > best[0]:
                    best = (ll, l, v)
        _, self.ls, self.var = best
        self.L = np.linalg.cholesky(matern52(X, X, self.ls, self.var) + np.diag(self.n2) + 1e-9 * np.eye(len(X)))
        self.alpha = np.linalg.solve(self.L.T, np.linalg.solve(self.L, self.y))

    def _loglik(self, l: float, v: float) -> float:
        K = matern52(self.X, self.X, l, v) + np.diag(self.n2) + 1e-9 * np.eye(len(self.X))
        try:
            L = np.linalg.cholesky(K)
        except np.linalg.LinAlgError:
            return -1e18
        a = np.linalg.solve(L.T, np.linalg.solve(L, self.y))
        return float(-0.5 * self.y @ a - np.log(np.diag(L)).sum())

    def predict(self, Xs: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        Ks = matern52(Xs, self.X, self.ls, self.var)
        m = Ks @ self.alpha + self.mu0
        v = np.linalg.solve(self.L, Ks.T)
        var = np.maximum(self.var - (v * v).sum(0), 1e-12)
        return m, np.sqrt(var)


def _phi(z): return np.exp(-0.5 * z * z) / math.sqrt(2 * math.pi)
def _Phi(z): return 0.5 * (1.0 + np.vectorize(math.erf)(z / math.sqrt(2.0)))


def ei_min(mu: np.ndarray, sd: np.ndarray, best: float) -> np.ndarray:
    z = (best - mu) / sd
    return (best - mu) * _Phi(z) + sd * _phi(z)


def suggest(X: np.ndarray, y: np.ndarray, se: np.ndarray, seed: int = 0, n_cand: int = 2000) -> np.ndarray:
    """Next point in the unit cube (minimisation)."""
    rng = np.random.default_rng(seed)
    gp = GP(X, y, se)
    cand = rng.random((n_cand, X.shape[1]))
    best_i = int(np.argmin(gp.predict(X)[0]))
    cand = np.vstack([cand, np.clip(X[best_i] + 0.05 * rng.standard_normal((200, X.shape[1])), 0.0, 1.0)])      # local candidates around the incumbent
    mu, sd = gp.predict(cand)
    ei = ei_min(mu, sd, float(gp.predict(X)[0].min()))
    return cand[int(np.argmax(ei))]


def recommend(X: np.ndarray, y: np.ndarray, se: np.ndarray) -> np.ndarray:
    """Point with the best posterior mean among the evaluated ones (less noise-chasing than the best raw observation)."""
    return X[int(np.argmin(GP(X, y, se).predict(X)[0]))]


def to_params(x: np.ndarray, bounds: Sequence[Tuple[float, float]]) -> List[float]:
    return [lo + float(xi) * (hi - lo) for xi, (lo, hi) in zip(x, bounds)]


def run_bo(f: Callable[[np.ndarray], Tuple[float, float]], dim: int, n_init: int, n_iter: int, seed: int = 0) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    X = rng.random((n_init, dim)); ys, ses = [], []
    for x in X:
        a, b = f(x); ys.append(a); ses.append(b)
    for k in range(n_iter):
        x = suggest(X, np.array(ys), np.array(ses), seed=seed * 1000 + k)
        a, b = f(x); X = np.vstack([X, x]); ys.append(a); ses.append(b)
    return X, np.array(ys), np.array(ses)
