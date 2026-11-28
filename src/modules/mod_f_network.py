from collections import deque


class _UnionFind:
    """Disjoint-Set Union with path compression and union by rank."""

    def __init__(self, nodes: list):
        self.parent = {u: u for u in nodes}
        self.rank = {u: 0 for u in nodes}
        self.find_steps = 0
        self.unions = 0

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.find_steps += 1
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        self.find_steps += 1
        return x

    def union(self, x: int, y: int) -> bool:
        rx, ry = self.find(x), self.find(y)
        if rx == ry:
            return False
        self.unions += 1
        if self.rank[rx] < self.rank[ry]:
            self.parent[rx] = ry
        elif self.rank[rx] > self.rank[ry]:
            self.parent[ry] = rx
        else:
            self.parent[ry] = rx
            self.rank[rx] += 1
        return True


def _get_reachable_subgraph(locations: list, roads: list, source: int, blocked: set) -> tuple:
    adj = {int(loc["loc_id"]): [] for loc in locations}
    active_roads = []
    for road in roads:
        r_no = int(road.get("road_no", road.get("road_id", -1)))
        if r_no in blocked:
            continue
        u, v = int(road["u"]), int(road["v"])
        if u in adj and v in adj:
            adj[u].append(v)
            adj[v].append(u)
            active_roads.append(road)

    if source not in adj:
        return set(), []

    visited = {source}
    q = deque([source])
    while q:
        u = q.popleft()
        for v in sorted(adj[u]):
            if v not in visited:
                visited.add(v)
                q.append(v)

    induced_roads = [
        r for r in active_roads if int(r["u"]) in visited and int(r["v"]) in visited
    ]
    return visited, induced_roads


def kruskal_mst_reachable(
    locations: list, roads: list, source: int = 0, blocked_road_nos: set = None
) -> dict:
    """
    Primary Algorithm (Module F): Kruskal's MST over all locations reachable from HQ.
    """
    blocked = set(blocked_road_nos or set())
    reachable, induced_roads = _get_reachable_subgraph(locations, roads, source, blocked)
    if not reachable:
        return {"mst_edges": [], "total_cable_cost": 0, "reachable_count": 0, "ops": 0, "prep_ops": 0}

    sorted_roads = sorted(
      induced_roads,
      key=lambda r: (
          int(r.get("cable", r.get("cable_cost", 0))),
          int(r.get("road_no", r.get("road_id", 0))),
      ),
  )
    uf = _UnionFind(sorted(reachable))
    mst_edges = []
    total_cost = 0
    edges_examined = 0

    for r in sorted_roads:
        edges_examined += 1
        u, v = int(r["u"]), int(r["v"])
        if uf.union(u, v):
            mst_edges.append(r)
            total_cost += int(r.get("cable", r.get("cable_cost", 0)))
            if len(mst_edges) == len(reachable) - 1:
                break

    assert len(mst_edges) == len(reachable) - 1, "MST failed to span all reachable locations."
    return {
        "mst_edges": mst_edges,
        "total_cable_cost": total_cost,
        "reachable_count": len(reachable),
        "ops": edges_examined + uf.find_steps + uf.unions,
        "prep_ops": len(sorted_roads),
    }


def prim_mst_reachable(
    locations: list, roads: list, source: int = 0, blocked_road_nos: set = None
) -> dict:
    """
    Baseline Algorithm (Module F): Prim's MST with custom binary min-heap on reachable subgraph.
    """
    blocked = set(blocked_road_nos or set())
    reachable, induced_roads = _get_reachable_subgraph(locations, roads, source, blocked)
    if not reachable:
        return {"mst_edges": [], "total_cable_cost": 0, "reachable_count": 0, "ops": 0, "prep_ops": 0}

    adj = {u: [] for u in reachable}
    for r in induced_roads:
        u, v = int(r["u"]), int(r["v"])
        c = int(r.get("cable", r.get("cable_cost", 0)))
        r_no = int(r.get("road_no", r.get("road_id", 0)))
        adj[u].append((c, r_no, v, r))
        adj[v].append((c, r_no, u, r))

    in_mst = {source}
    heap = []
    ops = 0

    def _push(item):
        nonlocal ops
        heap.append(item)
        idx = len(heap) - 1
        while idx > 0:
            p = (idx - 1) // 2
            ops += 1
            if heap[idx][:3] < heap[p][:3]:
                heap[idx], heap[p] = heap[p], heap[idx]
                idx = p
            else:
                break

    def _pop():
        nonlocal ops
        top = heap[0]
        last = heap.pop()
        if heap:
            heap[0] = last
            n = len(heap)
            idx = 0
            while True:
                s = idx
                l, r = 2 * idx + 1, 2 * idx + 2
                if l < n:
                    ops += 1
                    if heap[l][:3] < heap[s][:3]:
                        s = l
                if r < n:
                    ops += 1
                    if heap[r][:3] < heap[s][:3]:
                        s = r
                if s != idx:
                    heap[idx], heap[s] = heap[s], heap[idx]
                    idx = s
                else:
                    break
        return top

    for edge_tuple in adj[source]:
        _push(edge_tuple)

    mst_edges = []
    total_cost = 0
    while heap and len(in_mst) < len(reachable):
        c, r_no, v, road_obj = _pop()
        if v in in_mst:
            continue
        in_mst.add(v)
        mst_edges.append(road_obj)
        total_cost += c
        for next_edge in adj[v]:
            if next_edge[2] not in in_mst:
                _push(next_edge)

    assert len(mst_edges) == len(reachable) - 1, "Prim MST failed to span reachable locations."
    return {
        "mst_edges": mst_edges,
        "total_cable_cost": total_cost,
        "reachable_count": len(reachable),
        "ops": ops,
        "prep_ops": len(induced_roads),
    }