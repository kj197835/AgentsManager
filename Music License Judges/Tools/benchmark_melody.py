"""정답을 아는 가상 선율로 melody.py를 채점한다. py -3.13 -X utf8 benchmark_melody.py [--seed 1] [--count 20]"""
import argparse, os
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from melody import compare

SCALE = [0, 2, 3, 5, 7, 8, 10]
CASES = ('그대로', '조옮김 +5', '두 배 느리게', '음 20% 변경', '꾸밈음 추가', '8음만 차용', '리듬 변경', '무관한 선율', '리듬만 같음')


def make(rng, n):
    deg, t, out = int(rng.integers(3, 10)), 0.0, []
    for _ in range(n):
        d = float(rng.choice([.25, .5, .5, 1]))
        out.append((t, 57 + 12 * (deg // 7) + SCALE[deg % 7], d * .9))
        t += d
        deg = int(np.clip(deg + rng.choice([-3, -2, -1, -1, 0, 1, 1, 2, 4]), 0, 14))
    return out


def vary(m, case, rng):
    n = len(m)
    if case == '무관한 선율':
        return make(rng, n)
    if case == '리듬만 같음':
        return [(t, p, d) for (t, _, d), (_, p, _) in zip(m, make(rng, n))]
    if case == '조옮김 +5':
        return [(t, p + 5, d) for t, p, d in m]
    if case == '두 배 느리게':
        return [(t * 2, p - 3, d * 2) for t, p, d in m]
    if case == '음 20% 변경':
        k = set(rng.choice(n, n // 5, replace=False).tolist())
        return [(t, p + int(rng.choice([-2, 2, 3])) * (i in k), d) for i, (t, p, d) in enumerate(m)]
    if case == '꾸밈음 추가':
        return sorted(m + [(m[i][0] + m[i][2] * .6, m[i][1] + 2, .1) for i in rng.choice(n, n // 5, replace=False)])
    if case == '8음만 차용':
        i, new = int(rng.integers(0, n - 8)), make(rng, n)
        at = int(rng.integers(0, n - 8))
        shift = new[at][0] - m[i][0]
        part = [(t + shift, p + 2, d) for t, p, d in m[i:i + 8]]
        tail = part[-1][0] + part[-1][2] / .9 - new[at + 8][0]
        return new[:at] + part + [(t + tail, p, d) for t, p, d in new[at + 8:]]
    if case == '리듬 변경':
        t, out = 0.0, []
        for _, p, _ in m:
            d = float(rng.choice([.25, .5, 1]))
            out.append((t, p, d * .9))
            t += d
        return out
    return list(m)


def one(job):
    case, seed = job
    rng = np.random.default_rng(seed)
    m = make(rng, 24)
    r = compare(m, vary(m, case, rng), trials=400)
    return case, r['verdict'] == '닮은 구간 있음', r['notes'], r['p']


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seed', type=int, default=1)
    p.add_argument('--count', type=int, default=20)
    o = p.parse_args()
    seeds = np.random.default_rng(o.seed).integers(1 << 31, size=(len(CASES), o.count))
    with ProcessPoolExecutor(min(6, os.cpu_count() or 1)) as ex:
        rows = list(ex.map(one, [(c, int(s)) for c, row in zip(CASES, seeds) for s in row]))
    print(f'seed {o.seed}\n\n| 문항 | 닮음 판정 | 같은 음 중앙값 |\n|---|---|---|')
    for c in CASES:
        y = [r for r in rows if r[0] == c]
        print(f"| {c}{' (정답: 없음)' if c in CASES[-2:] else ''} | {sum(r[1] for r in y)}/{len(y)} | {np.median([r[2] for r in y]):.0f} |")
