"""믹스 안에서 속도·음높이가 바뀌거나 잘린 샘플을 찾는다. 파일을 수정하지 않는다.

py -3.13 -X utf8 find_sample.py 믹스.wav 샘플.wav [--b-start 0 --b-dur 8] [--a-start 0 --a-dur 600]
로그 주파수 무늬를 비교하고, 같은 샘플을 뒤섞은 가짜 질문들의 최고점과 견줘 점수를 낸다.
"""
import argparse, sys
import numpy as np
from scipy.fft import irfft2, next_fast_len, rfft2
from scipy.ndimage import uniform_filter
from scipy.signal import fftconvolve
from compare_audio import SR, decode, ncc

HOP, NFFT, BPO, FMIN, OCT = 512, 4096, 36, 82.4, 6
SHIFT = 5 * BPO // 12                      # 음높이 탐색 범위 ±5반음
RATIOS = np.round(np.arange(.90, 1.1201, .01), 3)
WHOLE, WAVE, PIECES = 1.18, 1.5, 1.5       # 개발용 문항으로 정한 기준. benchmark.py로 다시 확인한다.


def pattern(x):
    x = np.pad(x, (NFFT // 2, NFFT // 2))
    n = 1 + (len(x) - NFFT) // HOP
    frames = np.lib.stride_tricks.sliding_window_view(x, NFFT)[::HOP][:n]
    mag = np.abs(np.fft.rfft(frames * np.hanning(NFFT), axis=1)).astype(np.float32)
    freq = FMIN * 2 ** (np.arange(BPO * OCT) / BPO)
    pos = freq * NFFT / SR
    lo = pos.astype(int)
    w = (pos - lo).astype(np.float32)
    s = (mag[:, lo] * (1 - w) + mag[:, lo + 1] * w).T
    s = np.log1p(s / (np.median(s) + 1e-6))
    s = s - uniform_filter(s, (19, 1))      # 주파수 방향으로 두드러진 성분
    s = s - uniform_filter(s, (1, 65))      # 오래 지속되는 배경 성분을 낮춤
    return np.maximum(s, 0)


def stretch(q, ratio):
    n = max(int(round(q.shape[1] / ratio)), 4)
    at = np.linspace(0, q.shape[1] - 1, n)
    lo = np.minimum(at.astype(int), q.shape[1] - 2)
    w = (at - lo).astype(np.float32)
    return q[:, lo] * (1 - w) + q[:, lo + 1] * w


class Mix:
    def __init__(self, m, longest):
        self.m, self.bins, self.frames = m, m.shape[0], m.shape[1]
        self.shape = (next_fast_len(self.bins + 2 * SHIFT), next_fast_len(self.frames + longest, real=True))
        self.f = rfft2(m, self.shape)
        self.energy = np.cumsum(np.r_[0, (m ** 2).sum(0)])

    def scores(self, q):
        """(음높이 이동, 시작 프레임)별 정규화 점수"""
        n = q.shape[1]
        c = irfft2(self.f * np.conj(rfft2(q, self.shape)), self.shape)[:, :self.frames - n + 1]
        c = np.concatenate([c[-SHIFT:], c[:SHIFT + 1]])
        local = self.energy[n:] - self.energy[:-n]
        return c / (np.sqrt(np.maximum(local, local.max() * .02)) * np.linalg.norm(q) + 1e-9)


def whitener(mix):
    """믹스의 평균 음색을 평평하게 만드는 필터. 두 음원에 똑같이 적용해 배경의 영향을 줄인다."""
    n = 2048
    seg = np.lib.stride_tricks.sliding_window_view(np.pad(mix, (0, n)), n)[::n // 2] * np.hanning(n)
    mag = uniform_filter(np.sqrt((np.abs(np.fft.rfft(seg, axis=1)) ** 2).mean(0)), 9)
    ir = np.fft.irfft(1 / (mag + mag.max() * 1e-3), n)
    ir = np.roll(ir, n // 2) * np.hanning(n)
    return lambda x: fftconvolve(x, ir, 'same')


def decoys(q, count, rng):
    """음높이 분포는 유지하고 시간 순서만 깬 가짜 질문"""
    out = [q[:, ::-1]]
    size = max(q.shape[1] // 24, 4)
    blocks = [q[:, i:i + size] for i in range(0, q.shape[1], size)]
    while len(out) < count:
        out.append(np.concatenate([blocks[i][:, ::-1] for i in rng.permutation(len(blocks))], axis=1))
    return out


def find(mix, sample, pieces=True):
    rng = np.random.default_rng(0)
    M, Q = pattern(mix), pattern(sample)
    if Q.max() <= 0:
        sys.exit('비교 구간이 무음입니다.')
    grid = Mix(M, int(Q.shape[1] / RATIOS[0]) + 2)
    best = (-1, 1, 0, 0)
    for r in RATIOS:
        q = stretch(Q, r)
        if q.shape[1] >= M.shape[1]:
            continue
        s = grid.scores(q)
        k = np.unravel_index(s.argmax(), s.shape)
        if s[k] > best[0]:
            best = (float(s[k]), float(r), (int(k[0]) - SHIFT) * 12 / BPO, k[1] * HOP / SR)
    if best[0] < 0:
        sys.exit('샘플 구간이 믹스보다 깁니다.')
    fake = max(float(grid.scores(stretch(d, r)).max()) for d in decoys(Q, 4, rng) for r in RATIOS[::3]
               if Q.shape[1] / r < M.shape[1])
    whole = best[0] / fake
    flat = whitener(mix)
    mix, sample = flat(mix), flat(sample)
    peak = lambda q: np.abs(ncc(mix, q))
    wave = peak(sample)
    wave_score = float(wave.max() / peak(sample[::-1]).max())
    out = {'whole': whole, 'ratio': best[1], 'shift': best[2], 'time': best[3], 'wave': wave_score,
           'wave_time': float(wave.argmax()) / SR, 'pieces': [], 'piece_score': 0.0}
    if pieces:
        size = int(.45 * SR)               # 잘라 재배열한 경우를 위한 짧은 조각
        cuts = [(i, sample[i:i + size]) for i in range(0, len(sample) - size + 1, size)]
        loud = np.median([np.sqrt((c ** 2).mean()) for _, c in cuts]) if cuts else 0
        for i, c in cuts:
            if np.sqrt((c ** 2).mean()) >= .5 * loud and c.std() > 1e-6:
                v = peak(c)
                out['pieces'].append((float(v.max() / peak(c[::-1]).max()), i / SR, float(v.argmax()) / SR))
        if len(out['pieces']) >= 3:
            out['piece_score'] = float(np.quantile([x[0] for x in out['pieces']], .7))
    out['score'] = max(whole / WHOLE, wave_score / WAVE, out['piece_score'] / PIECES)
    out['verdict'] = '일치 후보' if out['score'] >= 1 else '미검출'
    return out


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mix')
    p.add_argument('sample')
    p.add_argument('--a-start', type=float, default=0)
    p.add_argument('--a-dur', type=float, default=600)
    p.add_argument('--b-start', type=float, default=0)
    p.add_argument('--b-dur', type=float, default=8)
    o = p.parse_args()
    r = find(decode(o.mix, o.a_start, o.a_dur), decode(o.sample, o.b_start, o.b_dur))
    print(f"결과: {r['verdict']}\n- 무늬 점수 {r['whole']:.2f}(기준 {WHOLE}): 위치 {o.a_start + r['time']:.2f}초, 시간 배율 {r['ratio']:.2f}, "
          f"음높이 {r['shift']:+.1f}반음\n- 파형 점수 {r['wave']:.2f}(기준 {WAVE}): 위치 {o.a_start + r['wave_time']:.2f}초\n"
          f"- 조각 점수 {r['piece_score']:.2f}(기준 {PIECES})")
    for s, a, b in r['pieces']:
        if s >= PIECES:
            print(f'  - 샘플 {o.b_start + a:.2f}초 → 믹스 {o.a_start + b:.2f}초, 점수 {s:.2f}')
    print('일치 후보는 직접 듣고 compare_audio.py와 원본 이력으로 확인한다. 미검출은 미사용의 증거가 아니다.')
