"""Sleep, step 3: a per-user retriever adapter on top of a frozen embedding model.

    q' = normalize(q + B (A q))     A: r x d, B: d x r, B starts at zero (identity map)

Only query vectors pass through it, so stored vectors never change and any retriever can use
it. It is trained on one user's memory with InfoNCE: each query should score its own evidence
above the candidates it is contrasted with (counterfactual near-misses from the graph, the
best-ranked wrong rounds, and the other positives in the batch). Plain numpy, CPU, seconds.
"""

from __future__ import annotations

import io
import json
from dataclasses import asdict, dataclass

import numpy as np


@dataclass
class AdapterConfig:
    # Conservative by default: a small, strongly regularised update. On a synthetic check a
    # larger one (rank 32, 200 steps, l2 1e-3) fitted the training pairs and lost ground on
    # held-out ones; the sleep gate rejects such an adapter, but it is better not to make it.
    rank: int = 16
    steps: int = 100
    batch: int = 32
    lr: float = 1e-3
    temperature: float = 0.05
    l2: float = 1e-2


def _normalize(m: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(m, axis=-1, keepdims=True)
    n[n == 0] = 1.0
    return (m / n).astype(np.float32)


class Adapter:
    def __init__(self, A: np.ndarray, B: np.ndarray, meta: dict | None = None) -> None:
        self.A = A.astype(np.float32)
        self.B = B.astype(np.float32)
        self.meta = meta or {}

    @classmethod
    def identity(cls, d: int, rank: int = 32, seed: int = 0) -> Adapter:
        rng = np.random.default_rng(seed)
        A = rng.normal(0, 1 / np.sqrt(d), size=(rank, d)).astype(np.float32)
        return cls(A, np.zeros((d, rank), dtype=np.float32))

    @property
    def dim(self) -> int:
        return int(self.A.shape[1])

    def apply(self, q: np.ndarray) -> np.ndarray:
        q = np.asarray(q, dtype=np.float32)
        single = q.ndim == 1
        Q = q[None, :] if single else q
        if Q.shape[-1] != self.dim:          # vectors of another model: leave them alone
            return q
        U = Q + (Q @ self.A.T) @ self.B.T
        out = _normalize(U)
        return out[0] if single else out

    def dumps(self) -> bytes:
        buf = io.BytesIO()
        np.savez_compressed(buf, A=self.A, B=self.B, meta=np.array(json.dumps(self.meta)))
        return buf.getvalue()

    @classmethod
    def loads(cls, blob: bytes) -> Adapter:
        z = np.load(io.BytesIO(blob), allow_pickle=False)
        return cls(z["A"], z["B"], json.loads(str(z["meta"])))


def train_adapter(Q: np.ndarray, P: np.ndarray, negs: list[np.ndarray],
                  cfg: AdapterConfig | None = None, seed: int = 0,
                  init: Adapter | None = None,
                  groups: list[frozenset] | None = None) -> tuple[Adapter, dict]:
    """Q, P: n x d query and positive vectors (normalised). negs[i]: m_i x d negatives for
    example i (may be empty). groups[i]: the rounds example i's positive comes from; another
    example's positive is used as an in-batch negative only if it shares none of them and
    is not nearly the same vector (many facts can come from one long round, and a round
    must never be a negative for a question it answers). Returns the adapter and stats."""
    cfg = cfg or AdapterConfig()
    n, d = Q.shape
    ad = init or Adapter.identity(d, cfg.rank, seed)
    A, B = ad.A.copy(), ad.B.copy()
    rng = np.random.default_rng(seed)
    mA, vA = np.zeros_like(A), np.zeros_like(A)
    mB, vB = np.zeros_like(B), np.zeros_like(B)
    b1, b2, eps = 0.9, 0.999, 1e-8
    losses = []
    if n == 0:
        return Adapter(A, B, {"trained_on": 0}), {"steps": 0, "loss_first": None, "loss_last": None}
    for step in range(1, cfg.steps + 1):
        idx = rng.choice(n, size=min(cfg.batch, n), replace=False)
        gA, gB = np.zeros_like(A), np.zeros_like(B)
        loss = 0.0
        for i in idx:
            q = Q[i]
            cands = [P[i]] + [P[j] for j in idx if j != i
                              and not (groups is not None and groups[i] & groups[j])
                              and float(P[i] @ P[j]) < 0.98]
            if len(negs[i]):
                cands += list(negs[i])
            C = np.asarray(cands, dtype=np.float32)
            z = A @ q
            u = q + B @ z
            nu = float(np.linalg.norm(u)) or 1.0
            qn = u / nu
            s = (C @ qn) / cfg.temperature
            s -= s.max()
            p = np.exp(s)
            p /= p.sum()
            loss += -float(np.log(p[0] + 1e-12))
            gs = p.copy()
            gs[0] -= 1.0
            gs /= cfg.temperature
            gqn = C.T @ gs
            gu = (gqn - qn * float(qn @ gqn)) / nu
            gB += np.outer(gu, z)
            gA += np.outer(B.T @ gu, q)
        k = len(idx)
        gA = gA / k + 2 * cfg.l2 * A
        gB = gB / k + 2 * cfg.l2 * B
        losses.append(loss / k)
        for g, m, v, w in ((gA, mA, vA, A), (gB, mB, vB, B)):
            m *= b1
            m += (1 - b1) * g
            v *= b2
            v += (1 - b2) * g * g
            mh = m / (1 - b1 ** step)
            vh = v / (1 - b2 ** step)
            w -= cfg.lr * mh / (np.sqrt(vh) + eps)
    stats = {"steps": cfg.steps, "examples": int(n),
             "loss_first": round(float(np.mean(losses[:10])), 4),
             "loss_last": round(float(np.mean(losses[-10:])), 4),
             "update_norm": round(float(np.linalg.norm(B @ A)), 4), **asdict(cfg)}
    return Adapter(A, B, {"trained_on": int(n), "seed": seed, **asdict(cfg)}), stats
