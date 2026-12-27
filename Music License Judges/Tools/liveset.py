"""Live 세트(.als)와 랙·프리셋(.adg, .adv)의 소재 목록을 만든다. 파일을 수정하지 않는다.

py -3.13 -X utf8 liveset.py "세트.als" [--search D:\\Ableton] [--hash] [--notes] [--json]
"""
import argparse, gzip, hashlib, json, os, re
from pathlib import Path
from xml.parsers import expat

TRACKS = {'MidiTrack', 'AudioTrack', 'GroupTrack', 'ReturnTrack', 'MainTrack', 'MasterTrack', 'PreHearTrack'}
CLIPS = {'AudioClip', 'MidiClip'}


class Node:
    __slots__ = ('tag', 'attrs', 'off', 'parent', 'children')

    def __init__(self, tag, attrs, off, parent):
        self.tag, self.attrs, self.off, self.parent, self.children = tag, attrs, off, parent, []

    def find(self, path):
        node = self
        for part in path.split('/'):
            node = next((c for c in node.children if c.tag == part), None)
            if node is None:
                return None
        return node

    def value(self, path, default=''):
        node = self.find(path)
        return default if node is None else node.attrs.get('Value', default)

    def iter(self, *tags):
        stack = [self]
        while stack:
            node = stack.pop()
            if not tags or node.tag in tags:
                yield node
            stack.extend(reversed(node.children))

    def up(self, tags):
        node = self.parent
        while node is not None and node.tag not in tags:
            node = node.parent
        return node


def parse(xml):
    """XML 바이트를 읽어 각 요소의 바이트 위치가 있는 트리를 돌려준다."""
    parser, top, stack = expat.ParserCreate(), [], []

    def start(tag, attrs):
        node = Node(tag, attrs, parser.CurrentByteIndex, stack[-1] if stack else None)
        (stack[-1].children if stack else top).append(node)
        stack.append(node)

    parser.StartElementHandler = start
    parser.EndElementHandler = lambda tag: stack.pop()
    parser.Parse(xml, True)
    return top[0]


def load(path):
    data = Path(path).read_bytes()
    xml = gzip.decompress(data) if data[:2] == b'\x1f\x8b' else data
    return data, xml, parse(xml)


def sha256(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def project_dir(path):
    path = Path(path).resolve()
    return next((p for p in path.parents if (p / 'Ableton Project Info').is_dir()), path.parent)


def track_name(track):
    if track is None:
        return '(트랙 밖)'
    return track.value('Name/EffectiveName') or track.tag


def is_on(track):
    return track is None or track.value('DeviceChain/Mixer/Speaker/Manual', 'true') == 'true'


def sample_refs(root):
    """현재 재생에 연결된 SampleRef만 돌려준다. SourceContext의 이전 출처 기록은 제외한다."""
    return [r for r in root.iter('SampleRef') if r.find('FileRef') is not None and r.up({'SourceContext'}) is None]


def ref_paths(ref):
    f = ref.find('FileRef')
    return f.value('Path'), f.value('RelativePath')


def libraries():
    """설치된 Live의 기본 라이브러리와 사용자 라이브러리"""
    root = Path(os.environ.get('PROGRAMDATA', 'C:/ProgramData')) / 'Ableton'
    found = [p for v in root.glob('Live*') for p in (v / 'Resources/Core Library', v / 'Resources/Builtin') if p.is_dir()]
    return found + [p for p in [Path.home() / 'Documents/Ableton/User Library'] if p.is_dir()]


LIBRARIES = libraries()


def locate(ref, base, index):
    path, rel = ref_paths(ref)
    size = int(ref.value('FileRef/OriginalFileSize', '0') or 0)
    if path and Path(path).is_file():
        return '저장된 절대 경로', [path]
    if rel and (base / rel).is_file():
        return '프로젝트 상대 경로', [str((base / rel).resolve())]
    tail = re.split(r'Core Library/|User Library/', path.replace('\\', '/'))[-1]
    for lib in LIBRARIES:
        for part in {rel, tail} - {''}:
            if not Path(part).is_absolute() and '..' not in Path(part).parts and (lib / part).is_file():
                return '설치된 Live 라이브러리', [str(lib / part)]
    found = index.get(os.path.basename(path or rel).lower(), [])
    if found:
        same = [p for p in found if size and os.path.getsize(p) == size]
        return ('누락. 이름·크기 일치 후보' if same else '누락. 이름만 일치 후보'), same or found
    return '누락', []


def inspect(path, search=None, hashes=False, notes=False):
    data, _, root = load(path)
    base, index = project_dir(path), {}
    if search:
        for folder, _, names in os.walk(search):
            for n in names:
                index.setdefault(n.lower(), []).append(os.path.normpath(os.path.join(folder, n)))
    tracks = [t for t in root.iter(*TRACKS)]
    groups = {t.attrs.get('Id'): t for t in tracks}

    def audible(track):
        seen = set()
        while track is not None and id(track) not in seen:
            seen.add(id(track))
            if not is_on(track):
                return False
            track = groups.get(track.value('TrackGroupId', '-1'))
        return True

    out = {'file': str(Path(path).resolve()), 'sha256': hashlib.sha256(data).hexdigest(),
           'creator': root.attrs.get('Creator', ''), 'project': str(base), 'tracks': [], 'samples': [],
           'presets': [], 'packs': [], 'plugins': [], 'notes': []}
    for t in tracks:
        devices = sorted({d.tag for box in t.iter('Devices') for d in box.children})
        out['tracks'].append({'id': t.attrs.get('Id', ''), 'type': t.tag, 'name': track_name(t), 'on': is_on(t),
                              'group': t.value('TrackGroupId', '-1'), 'frozen': t.value('Freeze', 'false') == 'true',
                              'output': t.value('DeviceChain/AudioOutputRouting/Target'), 'devices': devices})
    cache = {}
    for r in sample_refs(root):
        track, clip = r.up(TRACKS), r.up(CLIPS)
        how, files = locate(r, base, index)
        row = {'track': track_name(track), 'track_id': '' if track is None else track.attrs.get('Id', ''),
               'track_on': audible(track), 'stored': ref_paths(r)[0] or ref_paths(r)[1], 'located': how, 'files': files}
        if clip is not None:
            view = '프리즈' if clip.up({'FreezeSequencer'}) else '세션' if clip.up({'ClipSlot'}) else '어레인지'
            row.update(where=view, clip=clip.value('Name'), clip_id=clip.attrs.get('Id', ''),
                       start=clip.value('CurrentStart'), end=clip.value('CurrentEnd'),
                       disabled=clip.value('Disabled', 'false') == 'true')
        else:
            device = r.up({'OriginalSimpler', 'MultiSampler'})
            row.update(where=device.tag if device is not None else r.parent.tag, clip='', clip_id='', start='', end='',
                       disabled=False)
        if hashes and len(files) == 1:
            if files[0] not in cache:
                cache[files[0]] = sha256(files[0])
            row['sha256'] = cache[files[0]]
        out['samples'].append(row)
    refs = [f for f in root.iter('FileRef') if f.parent.tag in {'FilePresetRef', 'AbletonDefaultPresetRef'}]
    out['presets'] = sorted({f.value('Path') or f.value('RelativePath') for f in refs} - {''})
    out['packs'] = sorted({f'{n.value("LivePackName")} ({n.value("LivePackId")})' for n in root.iter()
                           if n.value('LivePackName')})
    for d in root.iter('VstPluginInfo', 'Vst3PluginInfo', 'AuPluginInfo'):
        out['plugins'].append(d.value('PlugName') or d.value('Name') or d.tag)
    out['plugins'] = sorted(set(out['plugins']))
    if notes:
        for c in root.iter('MidiClip'):
            events = sorted((float(e.attrs['Time']), int(k.value('MidiKey')), float(e.attrs['Duration']))
                            for k in c.iter('KeyTrack') for e in k.iter('MidiNoteEvent'))
            out['notes'].append({'track': track_name(c.up(TRACKS)), 'clip': c.value('Name'),
                                 'clip_id': c.attrs.get('Id', ''), 'start': c.value('CurrentStart'), 'notes': events})
    return out


def cell(x):
    return str(x).replace('|', '\\|').replace('\n', ' ')


def table(head, rows):
    print('| ' + ' | '.join(head) + ' |\n|' + '---|' * len(head))
    for r in rows:
        print('| ' + ' | '.join(cell(x) for x in r) + ' |')
    print()


def report(d):
    print(f"# 세트 소재 목록\n\n- 파일: {d['file']}\n- SHA-256: {d['sha256']}\n- 저장 프로그램: {d['creator']}\n"
          f"- 프로젝트 폴더: {d['project']}\n")
    yes = lambda b: '예' if b else '아니요'
    print('## 트랙\n')
    table(['ID', '종류', '이름', '켜짐', '그룹', '프리즈', '출력', '장치'],
          [(t['id'], t['type'], t['name'], yes(t['on']), t['group'], yes(t['frozen']), t['output'],
            ', '.join(t['devices'])) for t in d['tracks']])
    print('## 샘플 참조\n\n위치는 박 단위다.\n')
    table(['트랙(ID)', '위치', '클립(ID)', '시작~끝', '트랙·그룹 켜짐', '클립 끔', '저장된 경로', '확인', '파일', 'SHA-256'],
          [(f"{s['track']}({s['track_id']})", s['where'], f"{s['clip']}({s['clip_id']})" if s['clip_id'] else '',
            f"{s['start']}~{s['end']}" if s['start'] else '', yes(s['track_on']), yes(s['disabled']), s['stored'],
            s['located'], ' ; '.join(s['files']), s.get('sha256', '')) for s in d['samples']])
    for title, key in (('프리셋·랙 참조', 'presets'), ('팩 표시', 'packs'), ('플러그인', 'plugins')):
        print(f'## {title}\n')
        print('\n'.join('- ' + x for x in d[key]) or '- 없음', '\n')
    for n in d['notes']:
        print(f"## MIDI {n['track']} / {n['clip']}({n['clip_id']}) 시작 {n['start']}\n\n시간, 음높이, 길이: {n['notes']}\n")
    print('한계: 저장된 파일 기준이다. 오토메이션, 장치 끔, 라우팅과 잔향 때문에 실제 출력 포함 여부는 바운스와 대조해야 한다. '
          '랙·프리셋이 가리키는 별도 파일은 그 파일을 다시 검사한다. 이용 허락은 판단하지 않는다.')


if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('file')
    a.add_argument('--search', help='누락된 샘플을 이름으로 찾을 폴더')
    a.add_argument('--hash', action='store_true')
    a.add_argument('--notes', action='store_true', help='MIDI 노트 표시')
    a.add_argument('--json', action='store_true')
    o = a.parse_args()
    result = inspect(o.file, o.search, o.hash, o.notes)
    print(json.dumps(result, ensure_ascii=False, indent=1)) if o.json else report(result)
