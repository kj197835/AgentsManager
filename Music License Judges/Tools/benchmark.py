"""정답을 아는 혼합 음원을 만들어 샘플 탐지 능력을 채점한다. 원본은 읽기만 하고 혼합물은 메모리와 임시 폴더에만 둔다.

py -3.13 -X utf8 benchmark.py --samples 샘플폴더 --backs 배경폴더 --use "이름1,이름2" --engine compare|match [--seed 1]
같은 곡 배경에 해당 샘플이 있으면 정답은 '있음', 다른 샘플만 있으면 '없음'이다. 변형은 음량, 재생 속도, 시간 늘이기, 음높이, 필터·잔향, 조각 재배열이다.
"""
import argparse, os, subprocess, sys, tempfile, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from compare_audio import SR, compare, decode

CASES = {  # 이름: (배경 대비 음량 dB, ffmpeg 필터, 시간 배율)
    '그대로 0dB': (0, '', 1), '그대로 -8dB': (-8, '', 1), '그대로 -14dB': (-14, '', 1),
    '재생속도 125/122': (-4, 'asetrate=22050*125/122,aresample=22050', 125 / 122),
    '시간만 122→128': (-4, 'atempo=128/122', 128 / 122),
    '음높이 +2반음': (-4, 'rubberband=pitch=1.122462', 1),
    '음높이 -3·속도 118': (-4, 'rubberband=pitch=0.840896:tempo=0.967213', 118 / 122),
    '필터·잔향': (-4, 'highpass=f=250,lowpass=f=5000,aecho=0.8:0.7:60|110|190:0.45|0.3|0.2', 1),
    '1박 조각 재배열': (-4, 'CHOP', 1)}


def filt(x, f):
    if not f:
        return x
    if f == 'CHOP':
        n = int(SR * 60 / 122)
        parts = [x[i:i + n] for i in range(0, len(x) - n + 1, n)]
        return np.concatenate([parts[i] for i in np.random.default_rng(len(x)).permutation(len(parts))])
    f = f.replace('128/122', str(128 / 122))
    p = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-af', f, '-ar', str(SR),
                        '-f', 'f32le', '-'], input=x.astype(np.float32).tobytes(), capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.float32).astype(float)


def rms(x):
    return np.sqrt((x ** 2).mean()) + 1e-9


def mix(back, sample, db, f, rng):
    s = filt(sample, f)
    s = s / rms(s) * rms(back) * 10 ** (db / 20)
    at = int(rng.uniform(0, max(len(back) - len(s), 1)))
    out = back.copy()
    s = s[:len(out) - at]
    out[at:at + len(s)] += s
    return out / (np.abs(out).max() + 1e-9) * .9


def active(path, dur=8, skip=0):
    """소리가 있는 구간 중 skip번째로 큰 곳을 고른다."""
    x = decode(path, 0, 600)
    n = dur * SR
    if len(x) <= n:
        return x
    starts = range(0, len(x) - n + 1, SR * 2)
    order = sorted(starts, key=lambda i: -rms(x[i:i + n]))
    return x[order[min(skip, len(order) - 1)]:][:n]


def judge(engine, m, q, tmp):
    if engine == 'compare':
        r = compare(m, q)
        return abs(r['corr']) > 1.5 * r['control'], abs(r['corr']) / r['control']
    from find_sample import find
    r = find(m, q)
    return r['verdict'] == '일치 후보', r['score']


def one(job):
    engine, name, target, other, back, spec, seed = job
    rng = np.random.default_rng(seed)
    q = active(target, skip=seed % 3)
    b = np.tile(decode(back, 0, 16), 2)[:SR * 24]
    present = other is None
    m = mix(b, q if present else active(other), *spec[:2], rng)
    hit, score = judge(engine, m, q, None)
    return name, present, bool(hit), float(score), Path(target).stem, Path(other or target).stem


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--samples', required=True)
    p.add_argument('--backs', required=True)
    p.add_argument('--use', required=True, help='시험할 샘플 이름. 쉼표로 구분')
    p.add_argument('--back-use', default='')
    p.add_argument('--engine', default='match')
    p.add_argument('--seed', type=int, default=1)
    p.add_argument('--verbose', action='store_true')
    o = p.parse_args()
    rng = np.random.default_rng(o.seed)
    pick = lambda root, names: [str(next(Path(root).rglob(n + '.wav'))) for n in names.split(',') if n]
    qs = pick(o.samples, o.use)
    backs = pick(o.backs, o.back_use) or sorted(map(str, Path(o.backs).rglob('*.wav')))
    jobs = []
    for name, spec in CASES.items():
        for q in qs:
            for other in (None, qs[(qs.index(q) + 1 + int(rng.integers(len(qs) - 1))) % len(qs)]):
                jobs.append((o.engine, name, q, other, backs[int(rng.integers(len(backs)))], spec, int(rng.integers(1 << 31))))
    t = time.time()
    with ProcessPoolExecutor(min(6, os.cpu_count() or 1)) as ex:
        rows = list(ex.map(one, jobs))
    print(f'엔진 {o.engine}, seed {o.seed}, 샘플 {len(qs)}개, 문항 {len(rows)}개, {time.time() - t:.0f}초\n\n| 변형 | 찾음 | 오탐 |\n|---|---|---|')
    for name in CASES:
        y = [r for r in rows if r[0] == name]
        print(f"| {name} | {sum(r[2] for r in y if r[1])}/{sum(r[1] for r in y)} | {sum(r[2] for r in y if not r[1])}/{sum(not r[1] for r in y)} |")
    P, N = [r for r in rows if r[1]], [r for r in rows if not r[1]]
    print(f"| 합계 | {sum(r[2] for r in P)}/{len(P)} | {sum(r[2] for r in N)}/{len(N)} |")
    if o.verbose:
        for r in sorted(rows, key=lambda r: -r[3]):
            print(f"{r[3]:7.2f} {'있음' if r[1] else '없음'} {'탐지' if r[2] else '  - '} {r[0]} 질문={r[4]} 혼합={r[5]}")
