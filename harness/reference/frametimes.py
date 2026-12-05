import bisect, csv, json, sys

WINDOW, RATIO, MIN_MS = 61, 2.0, 4.0


def read(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [float(r["msBetweenPresents"]) for r in csv.DictReader(f) if r.get("msBetweenPresents")]


def local_medians(ft):
    h = WINDOW // 2; n = len(ft); win = sorted(ft[:min(n, h + 1)]); out = []
    for i in range(n):
        out.append(win[len(win) // 2])
        add, drop = i + h + 1, i - h
        if add < n: bisect.insort(win, ft[add])
        if drop >= 0: del win[bisect.bisect_left(win, ft[drop])]
    return out


def stats(ft):
    n = len(ft); total = sum(ft); minutes = total / 60000
    s = sorted(ft); k = max(1, n // 100)
    pct = lambda q: s[min(n - 1, int(q * n))]
    med = local_medians(ft)
    lost = [t - m for t, m in zip(ft, med) if t >= RATIO * m and t - m >= MIN_MS]
    return {
        "frames": n, "seconds": round(total / 1000, 2),
        "avgFps": round(n / (total / 1000), 1),
        "low1P99": round(1000 / pct(0.99), 1),
        "low1Avg": round(1000 * k / sum(s[-k:]), 1),
        "low01": round(1000 / pct(0.999), 1),
        "stuttersPerMin": round(len(lost) / minutes, 2),
        "stutterMsPerMin": round(sum(lost) / minutes, 1),
        "worstFrameMs": round(s[-1], 1),
    }


def clamp(x):
    return min(4.0, max(0.25, x))


def scene_score(client, vanilla, weights=(0.4, 0.4, 0.2), floor=100.0):
    speed = clamp(client["avgFps"] / vanilla["avgFps"])
    lows = clamp(client["low1P99"] / vanilla["low1P99"])
    smooth = clamp((vanilla["stutterMsPerMin"] + floor) / (client["stutterMsPerMin"] + floor))
    return 100 * speed ** weights[0] * lows ** weights[1] * smooth ** weights[2]


if __name__ == "__main__":
    for p in sys.argv[1:]: print(p, json.dumps(stats(read(p))))
