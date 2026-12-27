"""승인된 계획에 따라 Live 세트의 새 버전을 만든다. 원본은 읽기만 한다.

py -3.13 -X utf8 revise.py 계획.json                          변경 예정 내용과 계획 SHA-256 표시(파일 생성 없음)
py -3.13 -X utf8 revise.py 계획.json --apply --approval 승인기록.md   새 .als 생성

계획.json 예시
{"id": "MLJ-000", "source": "D:/.../곡.als", "source_sha256": "...", "output": "D:/.../곡_MLJ-000.als",
 "ops": [{"op": "replace_sample", "from": "세트에 저장된 경로", "to": "D:/.../새소재.wav", "track": "8"},
         {"op": "disable_clip", "track": "14", "clip": "3", "start": "32"},
         {"op": "mute_track", "track": "18"}]}
replace_sample의 track을 빼면 세트 전체에서 바꾼다. 길이가 다르면 "allow_length_change": true가 필요하다.
승인 기록에는 '승인 상태: 승인'과 '계획 SHA-256: <값>' 줄이 있어야 한다.
"""
import argparse, gzip, hashlib, json, os, re, sys
from pathlib import Path
from xml.sax.saxutils import escape
from compare_audio import info
from liveset import CLIPS, TRACKS, load, parse, project_dir, ref_paths, sample_refs, track_name

KEYS = {'replace_sample': {'from', 'to'}, 'disable_clip': {'track', 'clip', 'start'}, 'mute_track': {'track'}}


def norm(p):
    return p.replace('\\', '/').lower()


def fail(msg):
    sys.exit('중단: ' + msg)


def edits_for(op, root, base):
    """작업 하나를 (요소, 새 값) 목록과 설명으로 바꾼다."""
    kind = op.get('op')
    if kind not in KEYS or not KEYS[kind] <= op.keys():
        fail(f'작업 형식이 잘못됐습니다: {op}')
    out, notes = [], []

    def put(parent, path, value):
        node = parent.find(path)
        if node is not None and 'Value' in node.attrs:
            out.append((node, value))
        return node is not None

    in_track = lambda n: 'track' not in op or (n.up(TRACKS) is not None and n.up(TRACKS).attrs.get('Id') == str(op['track']))
    if kind == 'replace_sample':
        new = Path(op['to'])
        if not new.is_file():
            fail(f'대체 파일이 없습니다: {new}')
        new, meta = new.resolve(), info(new)
        frames = round(meta['duration'] * meta['sample_rate'])
        refs = [r for r in sample_refs(root) if norm(op['from']) in map(norm, ref_paths(r)) and in_track(r)]
        for r in refs:
            old = int(r.value('DefaultDuration', '0') or 0) / max(int(r.value('DefaultSampleRate', '0') or 0), 1)
            if (not old or abs(meta['duration'] - old) > .01) and not op.get('allow_length_change'):
                fail(f'길이가 다릅니다(기존 {old:.3f}초, 대체 {meta["duration"]:.3f}초). 워프와 루프가 어긋날 수 있습니다.')
            f = r.find('FileRef')
            try:
                rel = os.path.relpath(new, base).replace('\\', '/')
            except ValueError:
                rel = ''
            for key, value in (('RelativePathType', '1' if rel else '0'), ('RelativePath', rel), ('Path', new.as_posix()),
                               ('LivePackName', ''), ('LivePackId', ''), ('OriginalFileSize', str(new.stat().st_size)),
                               ('OriginalCrc', '0')):
                put(f, key, value)
            put(r, 'DefaultDuration', str(frames))
            put(r, 'DefaultSampleRate', str(meta['sample_rate']))
            notes.append(f'{track_name(r.up(TRACKS))}: {op["from"]} → {new}')
    elif kind == 'disable_clip':
        for c in root.iter(*CLIPS):
            if in_track(c) and c.attrs.get('Id') == str(op['clip']) and c.value('CurrentStart') == str(op['start']):
                put(c, 'Disabled', 'true')
                notes.append(f'{track_name(c.up(TRACKS))}: 클립 {c.value("Name")} ({op["start"]}박) 끔')
        if len(notes) > 1:
            fail(f'조건에 맞는 클립이 둘 이상입니다: {op}')
    else:
        for t in root.iter(*TRACKS):
            if t.attrs.get('Id') == str(op['track']):
                put(t, 'DeviceChain/Mixer/Speaker/Manual', 'false')
                notes.append(f'{track_name(t)}: 트랙 끔')
    if not out:
        fail(f'대상을 찾지 못했습니다: {op}')
    return out, notes


def build(plan):
    source, output = Path(plan['source']), Path(plan['output'])
    data, xml, root = load(source)
    if hashlib.sha256(data).hexdigest() != plan['source_sha256'].lower():
        fail('원본이 계획 작성 후 바뀌었습니다. 다시 검토하고 승인받으세요.')
    if output.suffix.lower() != '.als' or output.resolve().parent != source.resolve().parent:
        fail('출력은 원본과 같은 폴더의 새 .als 파일이어야 합니다. 상대 경로 참조를 유지하기 위해서입니다.')
    if output.exists():
        fail(f'같은 이름의 파일이 있습니다: {output}')
    if not plan.get('ops'):
        fail('작업이 없습니다.')
    changes, notes = {}, []
    for op in plan['ops']:
        found, text = edits_for(op, root, project_dir(source))
        notes += text
        for node, value in found:
            if changes.setdefault(node.off, (node, value))[1] != value:
                fail(f'작업끼리 충돌합니다: {node.tag}')
    parts, at = [], 0
    for off, (node, value) in sorted(changes.items()):
        m = re.compile(rb'<' + node.tag.encode() + rb'\s[^>]*?\bValue="([^"]*)"').match(xml, off)
        if not m:
            fail(f'{node.tag} 값을 찾지 못했습니다.')
        parts += [xml[at:m.start(1)], escape(value, {'"': '&quot;'}).encode()]
        at = m.end(1)
    new = b''.join(parts) + xml[at:]
    # 계획한 값 외에는 바뀌지 않았는지 요소 단위로 대조한다.
    before, after = list(root.iter()), list(parse(new).iter())
    if len(before) != len(after):
        fail('변경 후 구조가 원본과 다릅니다.')
    for x, y in zip(before, after):
        want = dict(x.attrs, Value=changes[x.off][1]) if x.off in changes else x.attrs
        if x.tag != y.tag or y.attrs != want:
            fail(f'계획에 없는 변경이 생겼습니다: {x.tag}')
    return source, output, new, notes


def approved(record, digest):
    text = Path(record).read_text(encoding='utf-8-sig')
    ok = re.search(r'^[\s\-*]*승인 상태\s*:\s*승인\s*$', text, re.M)
    return bool(ok and re.search(r'^[\s\-*]*계획 SHA-256\s*:\s*' + digest + r'\s*$', text, re.M | re.I))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('plan')
    p.add_argument('--apply', action='store_true')
    p.add_argument('--approval')
    o = p.parse_args()
    raw = Path(o.plan).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    plan = json.loads(raw.decode('utf-8-sig'))
    missing = {'id', 'source', 'source_sha256', 'output', 'ops'} - plan.keys()
    if missing:
        fail(f'계획에 빠진 항목: {", ".join(sorted(missing))}')
    if o.apply and not (o.approval and approved(o.approval, digest)):
        fail("승인 기록에 '승인 상태: 승인'과 이 계획의 SHA-256이 없습니다.")
    source, output, xml, notes = build(plan)
    print(f'계획 {plan["id"]}\n계획 SHA-256: {digest}\n원본: {source}\n새 버전: {output}')
    print('\n'.join('- ' + n for n in notes))
    if not o.apply:
        print('미적용. 사용자 최종 승인 후 --apply --approval로 실행합니다.')
        sys.exit()
    with open(output, 'xb') as f:
        f.write(gzip.compress(xml, mtime=0))
    if load(output)[1] != xml or hashlib.sha256(source.read_bytes()).hexdigest() != plan['source_sha256'].lower():
        fail('저장 결과나 원본 보존 확인에 실패했습니다. 새 파일을 사용하지 마세요.')
    print(f'저장 완료. 새 버전 SHA-256: {hashlib.sha256(output.read_bytes()).hexdigest()}\n'
          'Live에서 열어 누락 파일, 워프·루프, 소리를 확인한 뒤 재감정합니다.')
