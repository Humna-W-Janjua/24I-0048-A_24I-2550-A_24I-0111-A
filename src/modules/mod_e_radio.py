from collections import Counter


# 1. PHRASE SEARCH (OVERLAPS INCLUDED)
def kmp_search_overlapping(text: str, pattern: str) -> dict:
    """Primary Algorithm (Module E1): Knuth-Morris-Pratt overlapping search in O(m + p)."""
    m, p = len(text), len(pattern)
    if p == 0 or p > m:
        return {"positions": [], "ops": 0, "prep_ops": 0}

    lps = [0] * p
    prep_ops = 0
    length = 0
    i = 1
    while i < p:
        prep_ops += 1
        if pattern[i] == pattern[length]:
            length += 1
            lps[i] = length
            i += 1
        elif length != 0:
            length = lps[length - 1]
        else:
            lps[i] = 0
            i += 1

    positions = []
    ops = 0
    i = 0
    j = 0
    while i < m:
        ops += 1
        if text[i] == pattern[j]:
            i += 1
            j += 1
            if j == p:
                positions.append(i - j)
                j = lps[j - 1]
        elif j != 0:
            j = lps[j - 1]
        else:
            i += 1

    return {"positions": positions, "ops": ops, "prep_ops": prep_ops}


def naive_search_overlapping(text: str, pattern: str) -> dict:
    """Baseline Algorithm (Module E1): Naive O(m * p) overlapping search."""
    m, p = len(text), len(pattern)
    if p == 0 or p > m:
        return {"positions": [], "ops": 0, "prep_ops": 0}

    positions = []
    ops = 0
    for start in range(m - p + 1):
        matched = True
        for k in range(p):
            ops += 1
            if text[start + k] != pattern[k]:
                matched = False
                break
        if matched:
            positions.append(start)

    return {"positions": positions, "ops": ops, "prep_ops": 0}


# 2. REPORT COMPARISON (LEVENSHTEIN DISTANCE + EDIT SCRIPT)
def edit_distance_dp(report_a: str, report_b: str) -> dict:
    """Primary Algorithm (Module E2): Wagner-Fischer DP with full edit script traceback."""
    a, b = len(report_a), len(report_b)
    dp = [[0] * (b + 1) for _ in range(a + 1)]
    for i in range(a + 1):
        dp[i][0] = i
    for j in range(b + 1):
        dp[0][j] = j

    ops = 0
    for i in range(1, a + 1):
        for j in range(1, b + 1):
            ops += 1
            if report_a[i - 1] == report_b[j - 1]:
                dp[i][j] = dp[i - 1][j - 1]
            else:
                dp[i][j] = 1 + min(dp[i - 1][j], dp[i][j - 1], dp[i - 1][j - 1])

    script = []
    i, j = a, b
    while i > 0 or j > 0:
        if i > 0 and j > 0 and report_a[i - 1] == report_b[j - 1]:
            i -= 1
            j -= 1
        elif i > 0 and j > 0 and dp[i][j] == dp[i - 1][j - 1] + 1:
            script.append(f"REPLACE('{report_a[i - 1]}'->'{report_b[j - 1]}' at {i - 1})")
            i -= 1
            j -= 1
        elif i > 0 and dp[i][j] == dp[i - 1][j] + 1:
            script.append(f"DELETE('{report_a[i - 1]}' at {i - 1})")
            i -= 1
        else:
            script.append(f"INSERT('{report_b[j - 1]}' at {i})")
            j -= 1
    script.reverse()

    return {"distance": dp[a][b], "script": script, "ops": ops, "prep_ops": 0}


def edit_distance_memoized(report_a: str, report_b: str) -> dict:
    """Baseline Algorithm (Module E2): Top-down recursive memoized edit distance."""
    memo = {}
    ops = 0

    def _solve(i: int, j: int) -> int:
        nonlocal ops
        ops += 1
        if (i, j) in memo:
            return memo[(i, j)]
        if i == 0:
            res = j
        elif j == 0:
            res = i
        elif report_a[i - 1] == report_b[j - 1]:
            res = _solve(i - 1, j - 1)
        else:
            res = 1 + min(_solve(i - 1, j), _solve(i, j - 1), _solve(i - 1, j - 1))
        memo[(i, j)] = res
        return res

    dist = _solve(len(report_a), len(report_b))
    return {"distance": dist, "ops": ops, "prep_ops": 0}


# 3. COMPACT TRANSMISSION (HUFFMAN PREFIX-FREE CODE)
def huffman_encode(log_text: str) -> dict:
    """Primary Algorithm (Module E3): Huffman prefix-free binary code built with custom min-heap."""
    if not log_text:
        return {"codes": {}, "total_bits": 0, "ops": 0, "prep_ops": 0}

    freqs = Counter(log_text)
    if len(freqs) == 1:
        sym = next(iter(freqs))
        return {"codes": {sym: "0"}, "total_bits": len(log_text), "ops": 1, "prep_ops": len(log_text)}

    # Custom min-heap list of (freq, tie_id, symbol_or_none, left, right)
    heap = []
    ops = 0

    def _push(node):
        nonlocal ops
        heap.append(node)
        idx = len(heap) - 1
        while idx > 0:
            p = (idx - 1) // 2
            ops += 1
            if heap[idx][:2] < heap[p][:2]:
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
                    if heap[l][:2] < heap[s][:2]:
                        s = l
                if r < n:
                    ops += 1
                    if heap[r][:2] < heap[s][:2]:
                        s = r
                if s != idx:
                    heap[idx], heap[s] = heap[s], heap[idx]
                    idx = s
                else:
                    break
        return top

    tie = 0
    for sym in sorted(freqs.keys()):
        _push((freqs[sym], tie, sym, None, None))
        tie += 1

    while len(heap) > 1:
        left = _pop()
        right = _pop()
        _push((left[0] + right[0], tie, None, left, right))
        tie += 1

    root = _pop()
    codes = {}

    def _assign(node, prefix: str):
        if node[2] is not None:
            codes[node[2]] = prefix
            return
        _assign(node[3], prefix + "0")
        _assign(node[4], prefix + "1")

    _assign(root, "")
    total_bits = sum(freqs[sym] * len(codes[sym]) for sym in freqs)
    return {"codes": codes, "total_bits": total_bits, "ops": ops, "prep_ops": len(log_text)}


def fixed_6bit_encode(log_text: str) -> dict:
    """Baseline Algorithm (Module E3): Fixed 6-bit encoding over the 38-symbol alphabet."""
    return {
        "bits_per_symbol": 6,
        "total_bits": 6 * len(log_text),
        "ops": len(log_text),
        "prep_ops": 0,
    }