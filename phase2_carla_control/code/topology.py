"""Network topologies for the abstract model and per-junction configs for K-hop coordination (T3).
Through movements only: a vehicle keeps its direction (A1 east, A3 west, A0 south, A2 north), so the K-hop neighbourhood of an
approach is the chain of links along that direction (BFS over the through-movement graph; turning movements are not modelled).
corridor(n): only A1 is connected, ids identical to toy_sim.make_cfg (L12, L23, ..., entry LIN).  grid(r, c): all four directions."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from junction_model import JunctionConfig

APPS = ("A0", "A1", "A2", "A3")
PHASES = {0: ("A0", "A2"), 1: ("A1", "A3")}
DIR = {"A0": (1, 0), "A1": (0, 1), "A2": (-1, 0), "A3": (0, -1)}      # (row step, column step)
TRAVEL = 10.0


@dataclass(frozen=True)
class Net:
    kind: str
    rows: int
    cols: int
    nxt: Dict[Tuple[int, str], Optional[int]]     # (junction, approach) -> junction reached by the through movement (None = leaves)
    prv: Dict[Tuple[int, str], Optional[int]]     # (junction, approach) -> junction feeding that approach (None = external entry)

    @property
    def n(self) -> int:
        return self.rows * self.cols

    @property
    def names(self) -> Tuple[str, ...]:
        return tuple(f"J{i + 1}" for i in range(self.n))


def corridor(n: int) -> Net:
    nxt = {(j, a): (j + 1 if a == "A1" and j < n - 1 else None) for j in range(n) for a in APPS}
    prv = {(j, a): (j - 1 if a == "A1" and j > 0 else None) for j in range(n) for a in APPS}
    return Net("corridor", 1, n, nxt, prv)


def grid(rows: int, cols: int) -> Net:
    def idx(r, c):
        return r * cols + c if (0 <= r < rows and 0 <= c < cols) else None
    nxt, prv = {}, {}
    for r in range(rows):
        for c in range(cols):
            for a, (dr, dc) in DIR.items():
                nxt[(idx(r, c), a)] = idx(r + dr, c + dc)
                prv[(idx(r, c), a)] = idx(r - dr, c - dc)
    return Net("grid", rows, cols, nxt, prv)


def link_id(net: Net, i: int, j: int) -> str:
    return f"L{i + 1}{j + 1}" if net.kind == "corridor" else f"L{i + 1}_{j + 1}"


def chain(net: Net, j: int, a: str, k: int):
    """Links and receiving junctions along approach a's through movement, at most k hops."""
    links, dests, cur = [], [], j
    for _ in range(k):
        nx = net.nxt[(cur, a)]
        if nx is None:
            break
        links.append(link_id(net, cur, nx)); dests.append(nx); cur = nx
    return links, dests


def make_cfg_net(net: Net, j: int, k: int, hop2_weight: float = 0.5, hop2_notices: bool = True,
                 hop_weights: Tuple[float, ...] = (), travel: float = TRAVEL) -> JunctionConfig:
    nm = net.names
    in_link, out_link, out_links, up, down, tt = {}, {}, {}, {}, {}, {}
    for a in APPS:
        u = net.prv[(j, a)]
        if u is not None:
            in_link[a] = link_id(net, u, j)
            up[in_link[a]] = nm[u]
        elif net.kind == "corridor" and j == 0 and a == "A1":
            in_link[a] = "LIN"
        links, dests = chain(net, j, a, k)
        if links:
            out_link[a] = links[0]
            out_links[a] = tuple(links)
            for l, d in zip(links, dests):
                down[l] = nm[d]
                tt[l] = travel
    return JunctionConfig(name=nm[j], phases=dict(PHASES), in_link=in_link, out_link=out_link, upstream_of=up,
                          downstream_of=down, link_travel_s=tt, out_links=out_links, hop_range=k, hop2_weight=hop2_weight,
                          hop2_notices=hop2_notices, hop_weights=tuple(hop_weights))
