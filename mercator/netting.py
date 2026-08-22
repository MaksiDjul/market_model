"""Multilateral netting: obligation graph cycle cancellation.

Uses Tarjan SCC to find cycles in the obligation graph,
then cancels the minimum obligation around each cycle.
"""
from __future__ import annotations
from collections import defaultdict
import numpy as np


class ObligationGraph:
    """Directed weighted graph of who owes whom."""

    def __init__(self):
        self.edges: dict[int, dict[int, float]] = defaultdict(lambda: defaultdict(float))
        self.gross_total = 0.0
        self.cancelled_total = 0.0

    def add_obligation(self, debtor: int, creditor: int, amount: float):
        if amount <= 0:
            return
        self.edges[debtor][creditor] += amount
        self.gross_total += amount

    def _tarjan_scc(self) -> list[list[int]]:
        """Find all strongly connected components."""
        index_counter = [0]
        stack = []
        on_stack = set()
        index = {}
        lowlink = {}
        result = []
        nodes = set(self.edges.keys())
        for targets in self.edges.values():
            nodes.update(targets.keys())

        def strongconnect(v):
            index[v] = index_counter[0]
            lowlink[v] = index_counter[0]
            index_counter[0] += 1
            stack.append(v)
            on_stack.add(v)

            for w in self.edges.get(v, {}):
                if w not in index:
                    strongconnect(w)
                    lowlink[v] = min(lowlink[v], lowlink[w])
                elif w in on_stack:
                    lowlink[v] = min(lowlink[v], index[w])

            if lowlink[v] == index[v]:
                component = []
                while True:
                    w = stack.pop()
                    on_stack.discard(w)
                    component.append(w)
                    if w == v:
                        break
                if len(component) > 1:
                    result.append(component)

        for v in nodes:
            if v not in index:
                strongconnect(v)
        return result

    def cancel_cycles(self) -> float:
        """Find and cancel cycles. Returns total cancelled."""
        sccs = self._tarjan_scc()
        total_cancelled = 0.0

        for scc in sccs:
            scc_set = set(scc)
            cancelled = self._cancel_in_scc(scc, scc_set)
            total_cancelled += cancelled

        self.cancelled_total += total_cancelled
        return total_cancelled

    def _cancel_in_scc(self, scc: list[int], scc_set: set[int]) -> float:
        """Greedy cycle cancellation within an SCC."""
        total = 0.0
        for _ in range(len(scc)):
            cycle = self._find_cycle(scc, scc_set)
            if cycle is None or len(cycle) < 2:
                break
            min_edge = float("inf")
            for i in range(len(cycle)):
                a = cycle[i]
                b = cycle[(i + 1) % len(cycle)]
                min_edge = min(min_edge, self.edges[a].get(b, 0.0))
            if min_edge <= 0:
                break
            for i in range(len(cycle)):
                a = cycle[i]
                b = cycle[(i + 1) % len(cycle)]
                self.edges[a][b] -= min_edge
                if self.edges[a][b] <= 1e-10:
                    del self.edges[a][b]
            total += min_edge
        return total

    def _find_cycle(self, scc: list[int], scc_set: set[int]) -> list[int] | None:
        """BFS to find a cycle within the SCC."""
        if not scc:
            return None
        start = scc[0]
        visited = {start: None}
        queue = [start]
        while queue:
            node = queue.pop(0)
            for neighbor, amount in self.edges.get(node, {}).items():
                if amount <= 0 or neighbor not in scc_set:
                    continue
                if neighbor == start:
                    path = [start]
                    cur = node
                    while cur is not None and cur != start:
                        path.append(cur)
                        cur = visited[cur]
                    path.reverse()
                    return path
                if neighbor not in visited:
                    visited[neighbor] = node
                    queue.append(neighbor)
        return None

    @property
    def netting_efficiency(self) -> float:
        if self.gross_total <= 0:
            return 0.0
        return self.cancelled_total / self.gross_total
