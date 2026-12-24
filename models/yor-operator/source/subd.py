"""Catmull-Clark subdivision as a sparse matrix, so positions, weights and UVs all refine identically."""

import numpy as np, scipy.sparse as sp


def edges_of(F):
    E = np.stack([F, np.roll(F, -1, 1)], -1).reshape(-1, 2)
    Es = np.sort(E, 1)
    U, inv, cnt = np.unique(Es, axis=0, return_inverse=True, return_counts=True)
    return U, inv.reshape(F.shape), cnt


def cc(F, nv):
    F = np.asarray(F)
    nf = len(F)
    U, fe, cnt = edges_of(F)
    ne = len(U)
    fp = sp.csr_matrix((np.full(nf * 4, 0.25), (np.repeat(np.arange(nf), 4), F.ravel())), (nf, nv))
    mid = sp.csr_matrix((np.full(ne * 2, 0.5), (np.repeat(np.arange(ne), 2), U.ravel())), (ne, nv))
    e2f = sp.csr_matrix((np.ones(nf * 4), (fe.ravel(), np.repeat(np.arange(nf), 4))), (ne, nf))
    inn = (cnt == 2).astype(float)
    D = sp.diags
    ep = D(inn) @ (mid * 0.5 + (e2f @ fp) * 0.25) + D(1 - inn) @ mid
    v2f = sp.csr_matrix((np.ones(nf * 4), (F.ravel(), np.repeat(np.arange(nf), 4))), (nv, nf))
    v2e = sp.csr_matrix((np.ones(ne * 2), (U.ravel(), np.repeat(np.arange(ne), 2))), (nv, ne))
    vf = np.asarray(v2f.sum(1)).ravel()
    ve = np.asarray(v2e.sum(1)).ravel()
    bd = cnt == 1
    bv = np.zeros(nv, bool)
    bv[U[bd].ravel()] = True
    I = sp.identity(nv, format="csr")
    n = np.maximum(ve, 1)
    inner = (
        D(1 / n) @ (D(1 / np.maximum(vf, 1)) @ (v2f @ fp)) + D(2 / n) @ (D(1 / n) @ (v2e @ mid)) + D((n - 3) / n) @ I
    )
    be = v2e @ D(bd.astype(float)) @ mid  # two boundary midpoints
    bndr = I * 0.5 + be * 0.25
    corner = bv & (vf == 1)
    alone = vf == 0
    k_in = (~bv & ~alone).astype(float)
    k_b = (bv & ~corner).astype(float)
    k_k = (corner | alone).astype(float)
    vp = D(k_in) @ inner + D(k_b) @ bndr + D(k_k) @ I
    S = sp.vstack([vp, ep, fp]).tocsr()
    fi = np.arange(nf) + nv + ne
    ei = fe + nv
    q = np.stack([np.stack([F[:, i], ei[:, i], fi, ei[:, i - 1]], 1) for i in range(4)], 1).reshape(-1, 4)
    return q, S


def refine(F, nv, levels):
    S = sp.identity(nv, format="csr")
    F = np.asarray(F)
    for _ in range(levels):
        F, s = cc(F, S.shape[0])
        S = s @ S
    return F, S


def compact(F, *attrs):
    u, inv = np.unique(F, return_inverse=True)
    return inv.reshape(np.shape(F)), u, [a[u] for a in attrs]


def adjacency(F, nv):
    U, _, cnt = edges_of(F)
    A = sp.csr_matrix((np.ones(len(U) * 2), (np.r_[U[:, 0], U[:, 1]], np.r_[U[:, 1], U[:, 0]])), (nv, nv))
    return A, U, cnt


def smooth(x, F, it=10, lam=0.5, keep=None):
    A, U, cnt = adjacency(F, len(x))
    d = np.asarray(A.sum(1)).ravel()
    L = sp.diags(1 / np.maximum(d, 1)) @ A
    x = x.copy()
    bd = np.zeros(len(x), bool)
    bd[U[cnt == 1].ravel()] = True
    B = U[cnt == 1]
    Ab = sp.csr_matrix((np.ones(len(B) * 2), (np.r_[B[:, 0], B[:, 1]], np.r_[B[:, 1], B[:, 0]])), (len(x), len(x)))
    db = np.asarray(Ab.sum(1)).ravel()
    Lb = sp.diags(1 / np.maximum(db, 1)) @ Ab
    k = np.ones(len(x)) if keep is None else 1 - np.asarray(keep, float)
    k = k.reshape((-1,) + (1,) * (x.ndim - 1))
    bb = bd.reshape(k.shape)
    for _ in range(it):
        y = np.where(bb, Lb @ x, L @ x)
        x = x + lam * k * (y - x)
    return x


def normals(v, F):
    a, b, c, d = (v[F[:, i]] for i in range(4))
    n = np.cross(c - a, d - b)
    N = np.zeros_like(v)
    for i in range(4):
        np.add.at(N, F[:, i], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def loops(F, nv):
    """Ordered boundary loops/chains."""
    U, _, cnt = edges_of(F)
    B = U[cnt == 1]
    nb = {}
    for a, b in B:
        nb.setdefault(a, []).append(b)
        nb.setdefault(b, []).append(a)
    seen, out = set(), []
    for s in nb:
        if s in seen:
            continue
        L = [s]
        seen.add(s)
        cur = s
        while True:
            nx = [k for k in nb[cur] if k not in seen]
            if not nx:
                break
            cur = nx[0]
            seen.add(cur)
            L.append(cur)
        out.append(L)
    return out
