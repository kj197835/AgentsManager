"""합성 자료로 도구를 시험한다. 사용자 음악을 읽거나 바꾸지 않는다. py -3.13 -X utf8 test_tools.py"""
import gzip, hashlib, json, subprocess, sys, tempfile, unittest, wave
from pathlib import Path
import numpy as np
from compare_audio import SR, compare
from find_sample import find
from liveset import inspect
from melody import compare as melody, line, read

HERE = Path(__file__).parent


def ref(path, rel=''):
    return (f'<SampleRef><FileRef><RelativePathType Value="1" /><RelativePath Value="{rel}" /><Path Value="{path}" />'
            '<LivePackName Value="" /><LivePackId Value="" /><OriginalFileSize Value="88244" /><OriginalCrc Value="7" /></FileRef>'
            f'<SourceContext><SourceContext><OriginalFileRef><FileRef><Path Value="{path}" /></FileRef></OriginalFileRef>'
            '</SourceContext></SourceContext><DefaultDuration Value="44100" /><DefaultSampleRate Value="44100" /></SampleRef>')


def clip(i, start, path, rel=''):
    return (f'<AudioClip Id="{i}" Time="{start}"><CurrentStart Value="{start}" /><CurrentEnd Value="{start + 4}" />'
            f'<Name Value="A &amp; B" /><Disabled Value="false" />{ref(path, rel)}</AudioClip>')


def track(i, body):
    return (f'<AudioTrack Id="{i}"><Name><EffectiveName Value="T{i}" /></Name><TrackGroupId Value="-1" /><DeviceChain><Mixer>'
            '<Speaker><Manual Value="true" /></Speaker></Mixer><MainSequencer><Sample><ArrangerAutomation><Events>'
            f'{body}</Events></ArrangerAutomation></Sample></MainSequencer></DeviceChain></AudioTrack>')


def wav(path, seconds, seed):
    x = (np.random.default_rng(seed).normal(0, .1, int(44100 * seconds)).clip(-1, 1) * 32767).astype('<i2')
    with wave.open(str(path), 'wb') as w:
        w.setparams((1, 2, 44100, 0, 'NONE', ''))
        w.writeframes(x.tobytes())


class Tools(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name).resolve()
        (self.d / 'Ableton Project Info').mkdir()
        wav(self.d / 'old.wav', 1, 1), wav(self.d / '새 소재.wav', 1, 2), wav(self.d / 'long.wav', 2, 3)
        xml = ('<?xml version="1.0" encoding="UTF-8"?><Ableton Creator="시험"><LiveSet><Tracks>'
               + track(8, clip(0, 0, 'X:/gone/old.wav', 'old.wav') + clip(1, 4, 'X:/gone/missing.wav'))
               + track(9, clip(0, 0, 'X:/gone/old.wav', 'old.wav')) + '</Tracks></LiveSet></Ableton>')
        self.src = self.d / 'song.als'
        self.src.write_bytes(gzip.compress(xml.encode()))
        self.sha = hashlib.sha256(self.src.read_bytes()).hexdigest()

    def tearDown(self):
        self.tmp.cleanup()

    def run_plan(self, ops, *extra, record=None, **over):
        plan = {'id': 'TEST', 'source': str(self.src), 'source_sha256': self.sha, 'output': str(self.d / 'new.als'), 'ops': ops}
        f = self.d / 'plan.json'
        f.write_text(json.dumps(dict(plan, **over), ensure_ascii=False), encoding='utf-8')
        args = [sys.executable, '-X', 'utf8', str(HERE / 'revise.py'), str(f)]
        if record is not None:
            r = self.d / 'approval.md'
            r.write_text(record.replace('HASH', hashlib.sha256(f.read_bytes()).hexdigest()), encoding='utf-8')
            args += ['--apply', '--approval', str(r)]
        return subprocess.run(args + list(extra), capture_output=True, text=True, encoding='utf-8')

    OK = '- 승인 상태: 승인\n- 계획 SHA-256: HASH\n'

    def test_inspect(self):
        s = inspect(self.src, hashes=True)['samples']
        self.assertEqual([(x['track_id'], x['located'], x['start']) for x in s],
                         [('8', '프로젝트 상대 경로', '0'), ('8', '누락', '4'), ('9', '프로젝트 상대 경로', '0')])
        self.assertEqual(s[0]['sha256'], hashlib.sha256((self.d / 'old.wav').read_bytes()).hexdigest())

    def test_revise(self):
        ops = [{'op': 'replace_sample', 'from': 'X:\\gone\\old.wav', 'to': str(self.d / '새 소재.wav'), 'track': '8'},
               {'op': 'disable_clip', 'track': '8', 'clip': '1', 'start': '4'}, {'op': 'mute_track', 'track': '9'}]
        r = self.run_plan(ops, record=self.OK)
        self.assertEqual(r.returncode, 0, r.stderr)
        s = inspect(self.d / 'new.als')['samples']
        self.assertTrue(s[0]['stored'].endswith('새 소재.wav') and s[1]['disabled'])
        self.assertEqual((s[2]['stored'], s[2]['track_on']), ('X:/gone/old.wav', False))
        self.assertEqual(hashlib.sha256(self.src.read_bytes()).hexdigest(), self.sha)
        self.assertNotEqual(self.run_plan(ops, record=self.OK).returncode, 0, '기존 출력 덮어쓰기')

    def test_refusals(self):
        mute = [{'op': 'mute_track', 'track': '9'}]
        long = [{'op': 'replace_sample', 'from': 'X:/gone/old.wav', 'to': str(self.d / 'long.wav')}]
        cases = {'승인 없음': self.run_plan(mute, '--apply'), '대기': self.run_plan(mute, record='- 승인 상태: 수정 대기\n- 계획 SHA-256: HASH'),
                 '다른 계획': self.run_plan(mute, record='- 승인 상태: 승인\n- 계획 SHA-256: ' + '0' * 64),
                 '원본 변경': self.run_plan(mute, record=self.OK, source_sha256='0' * 64),
                 '대상 없음': self.run_plan([{'op': 'mute_track', 'track': '77'}], record=self.OK),
                 '길이 차이': self.run_plan(long, record=self.OK), '원본 덮어쓰기': self.run_plan(mute, record=self.OK, output=str(self.src))}
        for name, r in cases.items():
            self.assertTrue(r.returncode and '중단' in r.stderr, f'{name}: {r.stderr}')
        self.assertEqual(self.run_plan(mute).returncode, 0)
        self.assertFalse((self.d / 'new.als').exists())

    def test_compare(self):
        rng = np.random.default_rng(0)
        a, other = rng.normal(0, .1, SR * 20), rng.normal(0, .1, SR * 3)
        b = -.5 * a[SR * 7:SR * 10]
        r = compare(a + np.pad(other, (SR * 7, len(a) - SR * 10)) * .3, b)
        self.assertAlmostEqual(r['offset'], 7, places=3)
        self.assertLess(r['corr'], -.9)
        self.assertLess(r['control'], .1)
        self.assertLess(abs(compare(a, other)['corr']), .1)

    def test_melody(self):
        a = [(i * .5, p, .4) for i, p in enumerate((60, 64, 62, 67, 65, 71, 69, 64, 72, 62, 66, 59))]
        r = melody(a, [(t * 2 + 3, p - 7, d) for t, p, d in a])
        self.assertEqual((r['verdict'], r['notes'], r['key'], r['speed']), ('닮은 구간 있음', 12, 7, .5))
        self.assertEqual(melody(a, [(t, 60 + i % 2, d) for i, (t, _, d) in enumerate(a)])['verdict'], '뚜렷한 유사 없음')
        self.assertEqual(line([(0, 60, 1), (0, 67, 1), (1, 62, 1)]), [(0, 67, 1), (1, 62, 1)])
        body = bytes([0, 0x90, 60, 90, 96, 60, 0, 0, 64, 90, 48, 0x80, 64, 0, 0, 0xFF, 0x2F, 0])   # 러닝 스테이터스 포함
        f = self.d / 'm.mid'
        f.write_bytes(b'MThd' + bytes([0, 0, 0, 6, 0, 0, 0, 1, 0, 96]) + b'MTrk' + len(body).to_bytes(4, 'big') + body)
        self.assertEqual(read(f), [(0.0, 60, 1.0), (1.0, 64, .5)])

    def test_find_sample(self):
        rng, t = np.random.default_rng(4), np.arange(SR // 4 * 24) / SR
        def tune(up):
            r = np.random.default_rng(9)
            f = np.repeat(220 * 2 ** ((r.integers(0, 15, 24) + up) / 12), SR // 4)
            return sum(np.sin(2 * np.pi * np.cumsum(f * k) / SR) / k for k in (1, 2, 3)) * np.exp(-6 * (t % .25)) * .1
        mix = rng.normal(0, .02, SR * 16)
        self.assertEqual(find(mix, tune(0))['verdict'], '미검출')
        mix[SR * 5:SR * 5 + len(t)] += tune(2)
        r = find(mix, tune(0))
        self.assertEqual(r['verdict'], '일치 후보')
        self.assertAlmostEqual(r['time'], 5, delta=.1)
        self.assertAlmostEqual(r['shift'], 2, delta=.4)


if __name__ == '__main__':
    unittest.main()
