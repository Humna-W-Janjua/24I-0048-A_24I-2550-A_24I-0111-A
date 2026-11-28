from collections import deque
from src.validator import directed_step_cost, verify_route_invariant


class _MinHeap:
    """Custom Binary Min-Heap implemented from first principles."""

    def __init__(self):
        self.data = []
        self.ops = 0

    def push(self, key: int, node: int) -> None:
        self.data.append((key, node))
        self.ops += 1
        self._sift_up(len(self.data) - 1)

    def pop(self) -> tuple:
        self.ops += 1
        top = self.data[0]
        last = self.data.pop()
        if self.data:
            self.data[0] = last
            self._sift_down(0)
        return top

    def _sift_up(self, idx: int) -> None:
        while idx > 0:
            parent = (idx - 1) // 2
            self.ops += 1
            if self.data[idx] < self.data[parent]:
                self.data[idx], self.data[parent] = self.data[parent], self.data[idx]
                idx = parent
            else:
                break

    def _sift_down(self, idx: int) -> None:
        n = len(self.data)
        while True:
            smallest = idx
            left = 2 * idx + 1
            right = 2 * idx + 2
            if left < n:
                self.ops += 1
                if self.data[left] < self.data[smallest]:
                    smallest = left
            if right < n:
                self.ops += 1
                if self.data[right] < self.data[smallest]:
                    smallest = right
            if smallest != idx:
                self.data[idx], self.data[smallest] = self.data[smallest], self.data[idx]
                idx = smallest
            else:
                break

    def __len__(self) -> int:
        return len(self.data)


def _build_directed_graph(locations: list, roads: list, blocked_road_nos: set) -> tuple:
    penalties = {int(loc["loc_id"]): int(loc["penalty"]) for loc in locations}
    adj = {int(loc["loc_id"]): [] for loc in locations}
    active_edges = set()

    for road in roads:
        r_no = int(road.get("road_no", road.get("road_id", -1)))
        if r_no in blocked_road_nos:
            continue
        u, v = int(road["u"]), int(road["v"])
        mins = int(road["minutes"])
        if u in penalties and v in penalties:
            adj[u].append((v, directed_step_cost(mins, penalties[v])))
            adj[v].append((u, directed_step_cost(mins, penalties[u])))
            active_edges.add((u, v))
            active_edges.add((v, u))

    # Sort neighbor lists by destination loc_id ascending (Section 4.4)
    for u in adj:
        adj[u].sort(key=lambda item: item[0])

    return adj, active_edges


def dijkstra_heap_and_bfs(
    locations: list, roads: list, source: int, target: int, blocked_road_nos: set = None
) -> dict:
    """
    Primary Algorithm (Module B):
    1. Custom Binary Min-Heap Dijkstra for cheapest directed route.
    2. Iterative BFS (ascending neighbor id) for reachable locations & fewest-roads route.
    """
    blocked = set(blocked_road_nos or set())
    adj, active_edges = _build_directed_graph(locations, roads, blocked)

    if source not in adj:
        return {
            "reachable": False,
            "cost": None,
            "cheapest_path": [],
            "fewest_roads_path": [],
            "reachable_nodes": [],
            "ops": 0,
            "prep_ops": len(roads),
        }

    # 1. Iterative BFS for reachability & fewest-roads route
    bfs_visited = {source}
    bfs_parent = {source: None}
    q = deque([source])
    queue_ops = 1
    edges_examined = 0

    while q:
        u = q.popleft()
        queue_ops += 1
        for v, _ in adj[u]:
            edges_examined += 1
            if v not in bfs_visited:
                bfs_visited.add(v)
                bfs_parent[v] = u
                q.append(v)
                queue_ops += 1

    reachable_nodes = sorted(bfs_visited)
    fewest_roads_path = []
    if target in bfs_visited:
        curr = target
        while curr is not None:
            fewest_roads_path.append(curr)
            curr = bfs_parent[curr]
        fewest_roads_path.reverse()

    # 2. Custom Binary Min-Heap Dijkstra
    INF = 10**18
    dist = {node: INF for node in adj}
    parent = {node: None for node in adj}
    dist[source] = 0

    heap = _MinHeap()
    heap.push(0, source)
    nodes_visited = 0
    relaxations = 0

    while len(heap) > 0:
        d_u, u = heap.pop()
        if d_u > dist[u]:
            continue
        nodes_visited += 1
        for v, w in adj[u]:
            edges_examined += 1
            relaxations += 1
            nd = d_u + w
            if nd < dist[v] or (nd == dist[v] and parent[v] is not None and u < parent[v]):
                dist[v] = nd
                parent[v] = u
                heap.push(nd, v)

    is_reachable = target in adj and dist[target] < INF
    cheapest_path = []
    if is_reachable:
        curr = target
        while curr is not None:
            cheapest_path.append(curr)
            curr = parent[curr]
        cheapest_path.reverse()
        verify_route_invariant(cheapest_path, source, target, active_edges)
        verify_route_invariant(fewest_roads_path, source, target, active_edges)

    total_ops = nodes_visited + edges_examined + relaxations + queue_ops + heap.ops
    return {
        "reachable": is_reachable,
        "cost": int(dist[target]) if is_reachable else None,
        "cheapest_path": cheapest_path,
        "fewest_roads_path": fewest_roads_path,
        "reachable_nodes": reachable_nodes,
        "ops": total_ops,
        "prep_ops": len(roads),
    }


def bellman_ford_route(
    locations: list, roads: list, source: int, target: int, blocked_road_nos: set = None
) -> dict:
    """
    Baseline Algorithm (Module B): Bellman-Ford over directed steps.
    """
    blocked = set(blocked_road_nos or set())
    adj, active_edges = _build_directed_graph(locations, roads, blocked)

    if source not in adj:
        return {"reachable": False, "cost": None, "cheapest_path": [], "ops": 0, "prep_ops": 0}

    directed_edges = []
    for u in sorted(adj.keys()):
        for v, w in adj[u]:
            directed_edges.append((u, v, w))

    INF = 10**18
    dist = {node: INF for node in adj}
    parent = {node: None for node in adj}
    dist[source] = 0

    V = len(adj)
    edges_examined = 0
    relaxations = 0

    for _ in range(V - 1):
        updated = False
        for u, v, w in directed_edges:
            edges_examined += 1
            if dist[u] < INF:
                relaxations += 1
                nd = dist[u] + w
                if nd < dist[v] or (nd == dist[v] and parent[v] is not None and u < parent[v]):
                    dist[v] = nd
                    parent[v] = u
                    updated = True
        if not updated:
            break

    is_reachable = target in adj and dist[target] < INF
    cheapest_path = []
    if is_reachable:
        curr = target
        while curr is not None:
            cheapest_path.append(curr)
            curr = parent[curr]
        cheapest_path.reverse()
        verify_route_invariant(cheapest_path, source, target, active_edges)

    return {
        "reachable": is_reachable,
        "cost": int(dist[target]) if is_reachable else None,
        "cheapest_path": cheapest_path,
        "ops": edges_examined + relaxations,
        "prep_ops": len(directed_edges),
    }