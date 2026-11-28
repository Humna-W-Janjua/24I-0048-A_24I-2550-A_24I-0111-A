class _AlarmMaxHeap:
    """Custom Binary Max-Heap ordered by (priority desc, tick asc, alarm_id asc)."""

    def __init__(self):
        self.data = []
        self.ops = 0

    def _key(self, alarm: dict) -> tuple:
        return (-int(alarm["priority"]), int(alarm["tick"]), int(alarm["alarm_id"]))

    def push(self, alarm: dict) -> None:
        self.data.append((self._key(alarm), alarm))
        self.ops += 1
        idx = len(self.data) - 1
        while idx > 0:
            parent = (idx - 1) // 2
            self.ops += 1
            if self.data[idx][0] < self.data[parent][0]:
                self.data[idx], self.data[parent] = self.data[parent], self.data[idx]
                idx = parent
            else:
                break

    def pop(self) -> dict:
        self.ops += 1
        top = self.data[0][1]
        last = self.data.pop()
        if self.data:
            self.data[0] = last
            n = len(self.data)
            idx = 0
            while True:
                best = idx
                left = 2 * idx + 1
                right = 2 * idx + 2
                if left < n:
                    self.ops += 1
                    if self.data[left][0] < self.data[best][0]:
                        best = left
                if right < n:
                    self.ops += 1
                    if self.data[right][0] < self.data[best][0]:
                        best = right
                if best != idx:
                    self.data[idx], self.data[best] = self.data[best], self.data[idx]
                    idx = best
                else:
                    break
        return top

    def __len__(self) -> int:
        return len(self.data)


def release_alarms_max_heap(incidents: list) -> dict:
    """
    Primary Algorithm (Module D): Releases one alarm per tick using a custom Binary Max-Heap.
    """
    if not incidents:
        return {"release_order": [], "ops": 0, "prep_ops": 0}

    arrivals = sorted(incidents, key=lambda a: (int(a["tick"]), int(a["alarm_id"])))
    n = len(arrivals)
    heap = _AlarmMaxHeap()
    release_order = []

    idx = 0
    curr_tick = int(arrivals[0]["tick"])

    while idx < n or len(heap) > 0:
        if len(heap) == 0 and idx < n and int(arrivals[idx]["tick"]) > curr_tick:
            curr_tick = int(arrivals[idx]["tick"])
        while idx < n and int(arrivals[idx]["tick"]) <= curr_tick:
            heap.push(arrivals[idx])
            idx += 1
        if len(heap) > 0:
            alarm = heap.pop()
            release_order.append({
                "release_tick": curr_tick,
                "alarm_id": int(alarm["alarm_id"]),
                "arrival_tick": int(alarm["tick"]),
                "priority": int(alarm["priority"]),
            })
        curr_tick += 1

    return {"release_order": release_order, "ops": heap.ops, "prep_ops": n}


def release_alarms_linear_scan(incidents: list) -> dict:
    """
    Baseline Algorithm (Module D): Linear scan of pending arrived alarms at every tick.
    """
    if not incidents:
        return {"release_order": [], "ops": 0, "prep_ops": 0}

    arrivals = sorted(incidents, key=lambda a: (int(a["tick"]), int(a["alarm_id"])))
    n = len(arrivals)
    pending = []
    release_order = []
    ops = 0

    idx = 0
    curr_tick = int(arrivals[0]["tick"])

    while idx < n or pending:
        if not pending and idx < n and int(arrivals[idx]["tick"]) > curr_tick:
            curr_tick = int(arrivals[idx]["tick"])
        while idx < n and int(arrivals[idx]["tick"]) <= curr_tick:
            pending.append(arrivals[idx])
            idx += 1
            ops += 1
        if pending:
            best_i = 0
            best_key = (-int(pending[0]["priority"]), int(pending[0]["tick"]), int(pending[0]["alarm_id"]))
            for j in range(1, len(pending)):
                ops += 1
                cand_key = (-int(pending[j]["priority"]), int(pending[j]["tick"]), int(pending[j]["alarm_id"]))
                if cand_key < best_key:
                    best_key = cand_key
                    best_i = j
            alarm = pending.pop(best_i)
            release_order.append({
                "release_tick": curr_tick,
                "alarm_id": int(alarm["alarm_id"]),
                "arrival_tick": int(alarm["tick"]),
                "priority": int(alarm["priority"]),
            })
        curr_tick += 1

    return {"release_order": release_order, "ops": ops, "prep_ops": n}