"""두 음원에 같은 녹음이 들어 있는지 시간 정렬 후 비교한다. 파일을 수정하지 않는다.

py -3.13 -X utf8 compare_audio.py 기준.wav 비교.wav [--a-start 60 --a-dur 30] [--b-start 0 --b-dur 8] [--ratio 125/122]
비교 구간(b)은 기준 구간(a)보다 짧거나 같아야 한다. ratio는 비교본을 빠르게(1 초과) 재생한 배율이며 음높이도 함께 바뀐다.
"""
import argparse, hashlib, json, shutil, subprocess, sys
from fractions import Fraction
import numpy as np
from scipy.signal import fftconvolve, resample_poly

SR = 22050


def tool(name):
    path = shutil.which(name)
    if not path:
        sys.exit(f'{name}을 찾을 수 없습니다.')
    return path


def info(path):
    out = subprocess.run([tool('ffprobe'), '-v', 'error', '-select_streams', 'a:0', '-show_entries',
                          'stream=sample_rate,channels,codec_name:format=duration', '-of', 'json', str(path)],
                         capture_output=True, text=True, encoding='utf-8')
    data = json.loads(out.stdout or '{}')
    if out.returncode or not data.get('streams'):
        sys.exit(f'음원을 읽을 수 없습니다: {path}\n{out.stderr.strip()}')
    s = data['streams'][0]
    return {'sample_rate': int(s['sample_rate']), 'channels': s['channels'], 'codec': s['codec_name'],
            'duration': float(data['format']['duration'])}


def decode(path, start, dur):
    out = subprocess.run([tool('ffmpeg'), '-v', 'error', '-ss', str(start), '-t', str(dur), '-i', str(path), '-map', '0:a:0',
                          '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True)
    if out.returncode or not out.stdout:
        sys.exit(f'구간을 읽을 수 없습니다: {path}\n{out.stderr.decode("utf-8", "replace").strip()}')
    return np.frombuffer(out.stdout, np.float32).astype(np.float64)


def ncc(a, b):
    """b를 a 위에서 밀며 구한 정규화 상관. 값은 -1~1이다."""
    b = b - b.mean()
    n, energy = len(b), np.sqrt((b * b).sum())
    if energy < 1e-9:
        sys.exit('비교 구간이 무음입니다.')
    c1, c2 = np.cumsum(np.r_[0, a]), np.cumsum(np.r_[0, a * a])
    var = (c2[n:] - c2[:-n]) - (c1[n:] - c1[:-n]) ** 2 / n
    floor = max(var.max() * 1e-6, 1e-12)
    out = fftconvolve(a, b[::-1], 'valid') / (np.sqrt(np.maximum(var, floor)) * energy)
    return np.where(var > floor, out, 0)


def compare(a, b):
    r = ncc(a, b)
    k = int(np.abs(r).argmax())
    x, y = a[k:k + len(b)], b
    gain = (x @ y) / (y @ y)
    local = []
    step = SR
    for i in range(0, len(b) - step // 2, step):
        u, v = x[i:i + step] - x[i:i + step].mean(), y[i:i + step] - y[i:i + step].mean()
        d = np.sqrt((u @ u) * (v @ v))
        if d > 1e-9:
            local.append(abs(u @ v) / d)
    return {'offset': k / SR, 'corr': float(r[k]), 'gain_db': float(20 * np.log10(max(abs(gain), 1e-9))),
            'residual_db': float(10 * np.log10(max(1 - r[k] ** 2, 1e-12))),
            'control': float(np.abs(ncc(a, b[::-1])).max()),
            'windows': (sum(v > .9 for v in local), len(local))}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('a')
    p.add_argument('b')
    for k in 'ab':
        p.add_argument(f'--{k}-start', type=float, default=0)
        p.add_argument(f'--{k}-dur', type=float, default=600 if k == 'a' else 30)
    p.add_argument('--ratio', type=Fraction, default=Fraction(1))
    o = p.parse_args()
    if not Fraction(1, 4) <= o.ratio <= 4:
        sys.exit('ratio는 0.25~4 사이여야 합니다.')
    ratio = o.ratio.limit_denominator(1000)
    x, y = decode(o.a, o.a_start, o.a_dur), decode(o.b, o.b_start, o.b_dur)
    if ratio != 1:
        y = resample_poly(y, ratio.denominator, ratio.numerator)
    if len(y) > len(x):
        sys.exit('비교 구간이 기준 구간보다 깁니다. 두 파일의 순서나 구간을 바꾸세요.')
    r = compare(x, y)
    print('# 녹음 비교\n')
    for label, path, start, wave in (('기준', o.a, o.a_start, x), ('비교', o.b, o.b_start, y)):
        i = info(path)
        with open(path, 'rb') as f:
            digest = hashlib.file_digest(f, 'sha256').hexdigest()
        print(f"- {label}: {path}\n  - SHA-256 {digest}\n  - {i['codec']}, {i['sample_rate']}Hz, {i['channels']}채널, "
              f"전체 {i['duration']:.2f}초, 분석 {start:.2f}초부터 {len(wave) / SR:.2f}초")
    print(f"- 설정: 모노 {SR}Hz, 재생 배율 {ratio}, numpy {np.__version__}\n")
    print(f"- 가장 잘 맞는 위치: 기준 파일 {o.a_start + r['offset']:.4f}초\n- 파형 상관: {r['corr']:+.4f} (음수는 위상 반전)\n"
          f"- 대조값(비교본을 거꾸로 재생): {r['control']:.4f}\n- 정렬 후 남는 차이: {r['residual_db']:.1f}dB, 음량 차이 {r['gain_db']:+.1f}dB\n"
          f"- 1초 구간 중 상관 0.9 초과: {r['windows'][0]}/{r['windows'][1]}\n")
    print('해석: 상관이 대조값보다 뚜렷하게 높고 여러 구간에서 유지되면 같은 녹음이 들어 있을 가능성을 검토한다. '
          '낮은 값은 미사용의 증거가 아니다. 워프·음높이 변경, 다른 악기와의 혼합, 잔향은 값을 낮춘다. '
          '같은 샘플 팩을 함께 쓴 경우에도 높게 나온다. 선율·화성의 유사성과 이용 허락은 판단하지 않는다.')
