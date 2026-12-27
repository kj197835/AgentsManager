"""두 선율의 닮은 구간을 찾는다. 조옮김과 두 배·절반 속도에 영향받지 않는다. 파일을 수정하지 않는다.

py -3.13 -X utf8 melody.py A.mid B.mid [--line high|low]
입력은 .mid, .als(클립 ID를 '파일.als#ID'로 지정) 또는 [[시작, 음높이, 길이], ...] 형식의 .json이다.
"""
import argparse, json, sys
from pathlib import Path
import numpy as np

KEYS = np.arange(-24, 25)
SPEED = (1.0, 2.0, .5)
P_LIMIT, MIN_NOTES = .005, 7               # benchmark_melody.py의 개발용 문항으로 정했다.


def read_midi(path):
    d = Path(path).read_bytes()
    if d[:4] != b'MThd':
        sys.exit(f'MIDI 파일이 아닙니다: {path}')
    div, at, notes = int.from_bytes(d[12:14], 'big'), 8 + int.from_bytes(d[4:8], 'big'), []
    if div & 0x8000:
        sys.exit('SMPTE 시간 형식은 지원하지 않습니다.')
    while at + 8 <= len(d):
        end, i, t, run, held = at + 8 + int.from_bytes(d[at + 4:at + 8], 'big'), at + 8, 0, 0, {}
        kind, at = d[at:at + 4], end

        def number(i):
            v = 0
            while True:
                v = v << 7 | d[i] & 127
                i += 1
                if d[i - 1] < 128:
                    return v, i
        while kind == b'MTrk' and i < end:
            dt, i = number(i)
            t += dt
            if d[i] >= 128:
                run, i = d[i], i + 1
            if run in (0xFF, 0xF0, 0xF7):
                i += run == 0xFF
                n, i = number(i)
                i += n
                continue
            op, ch = run >> 4, run & 15
            a, b = d[i], d[i + 1] if op not in (12, 13) else 0
            i += 1 if op in (12, 13) else 2
            if op in (8, 9) and ch != 9:
                if (ch, a) in held:
                    s = held.pop((ch, a))
                    notes.append((s / div, a, (t - s) / div))
                if op == 9 and b:
                    held[ch, a] = t
    return sorted(notes)


def read(source):
    path, _, clip = str(source).partition('#')
    if path.lower().endswith('.json'):
        return sorted(tuple(x[:3]) for x in json.loads(Path(path).read_text(encoding='utf-8')))
    if path.lower().endswith('.als'):
        from liveset import inspect
        found = [n['notes'] for n in inspect(path, notes=True)['notes'] if n['clip_id'] == clip]
        if len(found) != 1:
            sys.exit(f'클립 ID가 {len(found)}개와 맞습니다. liveset.py --notes로 확인하세요: {source}')
        return found[0]
    return read_midi(path)


def line(notes, which='high'):
    """동시에 울리는 음 가운데 가장 높은(또는 낮은) 음으로 한 줄 선율을 만든다."""
    out = []
    for t, p, d in sorted(notes):
        if out and t - out[-1][0] < .05:
            if (p > out[-1][1]) == (which == 'high'):
                out[-1] = (out[-1][0], p, d)
        else:
            out.append((t, p, d))
    return out


def gaps(m):
    t = np.array([x[0] for x in m], float)
    return np.r_[np.diff(t), m[-1][2]]


def align(a, b, pb):
    """pb(묶음 수, 음 수)의 각 묶음에 대한 최고 국소 정렬 점수와 끝 위치"""
    pa, ga, gb = np.array([x[1] for x in a]), gaps(a), gaps(b)
    n = len(pb)
    best, where = np.zeros(n), [None] * n
    for si, sp in enumerate(SPEED):
        same = np.abs(np.log2(np.maximum(ga[:, None], .02) / np.maximum(gb[None] * sp, .02))) < .2
        old = np.zeros((n, len(KEYS), len(b) + 1), np.float32)
        for i in range(len(a)):
            new = np.zeros_like(old)
            hit = pb[:, None, :] + KEYS[None, :, None] == pa[i]
            gain = np.where(hit, 1 + .5 * same[i], -1.0)
            for j in range(len(b)):
                new[:, :, j + 1] = np.maximum(0, np.maximum(old[:, :, j] + gain[:, :, j],
                                                            np.maximum(old[:, :, j + 1], new[:, :, j]) - .7))
            flat = new.reshape(n, -1)
            top = flat.max(1)
            for k in np.flatnonzero(top > best):
                best[k] = top[k]
                key, j = np.unravel_index(flat[k].argmax(), new.shape[1:])
                where[k] = (si, int(key), i, int(j) - 1)
            old = new
    return best, where


def trace(a, b, spot):
    """최고 정렬에 쓰인 음 쌍을 되짚는다."""
    si, key, ei, ej = spot
    ga, gb, k = gaps(a), gaps(b) * SPEED[si], KEYS[key]
    h = np.zeros((ei + 2, ej + 2))
    for i in range(ei + 1):
        for j in range(ej + 1):
            same = abs(np.log2(max(ga[i], .02) / max(gb[j], .02))) < .2
            g = 1 + .5 * same if b[j][1] + k == a[i][1] else -1
            h[i + 1, j + 1] = max(0, h[i, j] + g, h[i, j + 1] - .7, h[i + 1, j] - .7)
    i, j, pairs = ei + 1, ej + 1, []
    while i and j and h[i, j] > 0:
        same = abs(np.log2(max(ga[i - 1], .02) / max(gb[j - 1], .02))) < .2
        hit = b[j - 1][1] + k == a[i - 1][1]
        if abs(h[i, j] - h[i - 1, j - 1] - (1 + .5 * same if hit else -1)) < 1e-6:
            if hit:
                pairs.append((i - 1, j - 1, bool(same)))
            i, j = i - 1, j - 1
        elif abs(h[i, j] - h[i - 1, j] + .7) < 1e-6:
            i -= 1
        else:
            j -= 1
    return pairs[::-1], int(k), SPEED[si]


def compare(a, b, trials=400, seed=0):
    if min(len(a), len(b)) < 4:
        return {'verdict': '자료 부족', 'notes': 0, 'p': 1.0, 'score': 0.0, 'pairs': [], 'key': 0, 'speed': 1.0, 'rhythm': 0}
    rng = np.random.default_rng(seed)
    p = np.array([x[1] for x in b])
    fake = np.array([rng.permutation(p) for _ in range(trials)])
    s, w = align(a, b, np.r_[p[None], fake])
    pairs, key, speed = trace(a, b, w[0]) if w[0] else ([], 0, 1.0)
    prob = (1 + (s[1:] >= s[0]).sum()) / (trials + 1)
    kinds = len({a[i][1] for i, _, _ in pairs})
    ok = prob <= P_LIMIT and len(pairs) >= MIN_NOTES and kinds >= 3
    return {'verdict': '닮은 구간 있음' if ok else '뚜렷한 유사 없음', 'notes': len(pairs), 'p': float(prob), 'score': float(s[0]),
            'pairs': pairs, 'key': key, 'speed': speed, 'rhythm': sum(x[2] for x in pairs)}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('a')
    p.add_argument('b')
    p.add_argument('--line', choices=('high', 'low'), default='high')
    o = p.parse_args()
    a, b = line(read(o.a), o.line), line(read(o.b), o.line)
    r = compare(a, b)
    print(f"결과: {r['verdict']}\nA {len(a)}음, B {len(b)}음\n이어진 정렬에서 같은 음 {r['notes']}개(리듬까지 같은 음 {r['rhythm']}개), "
          f"조옮김 {r['key']:+d}반음, B의 시간 배율 {r['speed']}\n음 순서를 섞은 대조군이 이 점수 이상일 비율: {r['p']:.3f}")
    if r['pairs']:
        (i, j, _), (k, m, _) = r['pairs'][0], r['pairs'][-1]
        print(f"A {a[i][0]:.2f}~{a[k][0]:.2f}박 ↔ B {b[j][0]:.2f}~{b[m][0]:.2f}박")
    print('흔한 음계 진행, 아르페지오와 장르 관용구도 닮게 나온다. 해당 구간의 창작성과 접근 가능성을 따로 검토한다. 침해 여부는 판단하지 않는다.')
