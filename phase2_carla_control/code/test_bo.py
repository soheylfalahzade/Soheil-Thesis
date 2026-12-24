"""Offline tests for bo_tune.py (synthetic noisy objective; no CARLA)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import bo_tune as B

OPT = np.array([0.3, 0.7, 0.5])


def truth(x): return float(np.sum((np.asarray(x) - OPT) ** 2) * 10.0 + 0.5 * np.sin(6 * x[0]))


def make_f(seed, sd=0.6, m=4):
    rng = np.random.default_rng(seed)
    def f(x):
        obs = [truth(x) + sd * rng.standard_normal() for _ in range(m)]
        return float(np.mean(obs)), float(np.std(obs, ddof=1) / np.sqrt(m))
    return f


def t_gp_interpolates_and_predicts_uncertainty():
    X = np.array([[0.1, 0.1], [0.5, 0.5], [0.9, 0.2], [0.3, 0.8]]); y = np.array([1.0, 0.2, 0.7, 0.4])
    gp = B.GP(X, y, np.full(4, 1e-4))
    m, s = gp.predict(X)
    assert np.allclose(m, y, atol=0.05) and np.all(s < 0.05)
    m2, s2 = gp.predict(np.array([[0.7, 0.9]]))
    assert s2[0] > s.max()


def t_noise_inflation_smooths():
    X = np.linspace(0, 1, 12)[:, None]; rng = np.random.default_rng(0); y = np.sin(3 * X[:, 0]) + 0.5 * rng.standard_normal(12)
    lo = B.GP(X, y, np.full(12, 1e-3), ls=0.25, var=1.0).predict(X)[0]; hi = B.GP(X, y, np.full(12, 0.5), ls=0.25, var=1.0).predict(X)[0]
    assert np.abs(np.diff(hi)).sum() < np.abs(np.diff(lo)).sum()


def t_ei_properties():
    mu = np.array([0.0, 1.0, 2.0]); sd = np.array([0.1, 0.1, 2.0])
    ei = B.ei_min(mu, sd, best=0.5)
    assert np.all(ei >= 0) and ei[0] > ei[1] and ei[2] > ei[1]


def t_bo_beats_random_at_equal_budget():
    wins, reg_bo, reg_rs = 0, [], []
    for s in range(10):
        f = make_f(s)
        X, y, se = B.run_bo(f, 3, n_init=10, n_iter=30, seed=s)
        reg_bo.append(truth(B.recommend(X, y, se)) - 0.0)
        rng = np.random.default_rng(100 + s); Xr = rng.random((40, 3)); fr = make_f(1000 + s)
        yr = [fr(x) for x in Xr]
        reg_rs.append(truth(Xr[int(np.argmin([a for a, b in yr]))]))
    assert np.mean(reg_bo) < np.mean(reg_rs), (np.mean(reg_bo), np.mean(reg_rs))


def t_params_and_determinism():
    assert B.to_params(np.array([0.0, 1.0, 0.5]), [(6, 20), (30, 80), (0, 6)]) == [6.0, 80.0, 3.0]
    f = make_f(3); X, y, se = B.run_bo(f, 3, 6, 4, seed=3); f2 = make_f(3); X2, y2, se2 = B.run_bo(f2, 3, 6, 4, seed=3)
    assert np.allclose(X, X2) and np.allclose(y, y2)


if __name__ == "__main__":
    bad = 0
    for n, fn in sorted(globals().items()):
        if n.startswith("t_") and callable(fn):
            try: fn(); print("PASS", n)
            except Exception:
                import traceback; bad += 1; print("FAIL", n); traceback.print_exc()
    sys.exit(1 if bad else 0)
