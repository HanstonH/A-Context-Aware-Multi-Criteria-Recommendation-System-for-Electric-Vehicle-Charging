"""Unit checks for Pareto sorting and card policies.  python -m src.selfcheck"""
import numpy as np

from .cards import card_pool, farthest_point, greedy, random_separated, thompson
from .choice_sets import pareto_layers


def main():
    F = np.array([[1, 5], [2, 2], [5, 1], [3, 3], [6, 6], [2, 2]], float)   # minimise
    L = pareto_layers(F)
    assert L.tolist() == [0, 0, 0, 1, 2, 0], L
    rng = np.random.default_rng(0)
    Fr = rng.random((200, 3))
    L = pareto_layers(Fr)
    for i in np.where(L == 0)[0]:                       # nothing dominates a front point
        assert not ((Fr <= Fr[i]).all(1) & (Fr < Fr[i]).any(1)).any()
    for i in np.where(L == 1)[0]:                       # layer-1 points are dominated by layer 0 only
        dom = (Fr <= Fr[i]).all(1) & (Fr < Fr[i]).any(1)
        assert dom.any() and (L[dom] == 0).all()
    X = -Fr
    pool = card_pool(L, 4)
    assert len(pool) >= 4 and set(L[pool]) <= set(range(L[pool].max() + 1))
    assert len(set(farthest_point(X, 4, rng))) == 4
    c = random_separated(X, L, 4, rng)
    assert len(set(c)) == 4 and set(c) <= set(pool)
    w = np.array([0.6, 0.3, 0.1])   # 3-criteria toy; policies are dimension-agnostic
    g = greedy(X, L, 4, w)
    assert np.isclose(X[g[0]] @ w, (X[pool] @ w).max())
    th = thompson(X, L, 4, w, rng.dirichlet(np.ones(3), 20))
    assert th[0] == g[0] and len(set(th)) == 4
    print("[ok] selfcheck passed")


if __name__ == "__main__":
    main()
