"""평가서 양식 생성과 집계. 의견과 점수는 사람이나 AI가 직접 적으며 이 도구는 만들지 않는다.

python -X utf8 report.py new "곡명" "버전" "장르" [--seed N] [--crd CRD-016]
python -X utf8 report.py sum "records/곡명/버전/YYYY-MM-DD-001.md"
python -X utf8 report.py --test
"""
import argparse
import os
import re
import secrets
import sys
from collections import Counter
from pathlib import Path
from statistics import median

import crowd
import evaluate
import model

axes = model.axes
START, END = '<!-- 집계 시작 -->', '<!-- 집계 끝 -->'
MIN_GROUP = 3  # 용어와 적용 기준: 3명 미만이면 개별 의견으로 적는다
FIT = ['적합', '조건부', '부적합', '보류']
WILL = ['예', '조건부', '아니오', '보류']
INTENTS = ['재청취', '저장', '공유', '구매']
OPINION = ['그룹', 'ID', '프로필 요약', '근거', '구간', '장소 적합성', '장점', '단점', '제안'] + INTENTS
SCORE = ['ID', '환경', '기기', '피로', '동행', '기분', '회차'] + axes + ['기본 가중치', '회차 가중치', '총점']
TRAITS = ['ID', '장르', '연령', '성별', '인종·민족배경', '환경', '장비', '우선순위', '보조관점', '이탈요인',
          '재청취조건', '청취습관', '팬경력', '성공신호', '방해요인']
ALIAS = {'테크노하우스': 'Tech House', '테크노 하우스': 'Tech House'}


class ReportError(Exception):
    pass


def line(cells):
    return '|' + '|'.join(str(c).replace('|', '\\|') for c in cells) + '|'


def table(cols, rows):
    return '\n'.join([line(cols), '|' + '---|' * len(cols)] + [line(r) for r in rows])


def safe(name):
    if (not name.strip() or name != name.strip() or name.endswith('.') or re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
            or re.fullmatch(r'(con|prn|aux|nul|com\d|lpt\d)(\..*)?', name, re.I)):
        raise ReportError(f'폴더 이름으로 쓸 수 없습니다: {name!r}')
    return name


# ---------- 양식 ----------

def build(song, version, target, seed, crd, rows):
    try:
        group = crowd.draw(rows, ALIAS.get(target, target), seed)
    except ValueError as e:
        raise ReportError(str(e))
    people = crowd.full(group)
    genre = group[0][1]
    opinions, scores = [], []
    for i, d in enumerate(people):
        summary = f"{d['한글']} 팬 {d['팬경력']}년 · {d['우선순위']} · {d['목표']} · {d['접근요구']}"
        opinions.append(['주' if i < 50 else '타', d['ID'], summary] + [''] * (len(OPINION) - 3))
        scores.append([d['ID'], d['환경'], d['장비'], d['피로'], d['동행'], d['시작기분'], '첫']
                      + [''] * 6 + ['/'.join(d[k] for k in axes), '', ''])
    today = crowd.today
    return f"""# {song} · {version} 청중 평가

**가상 평가다. 실청중 조사가 아니다.** 한 AI가 가상 인물 100명의 관점으로 작성하며 응답은 서로 독립적이지 않다.

## 1. 대상과 한계

- 업무 ID = {crd or '미정'}
- 상태 = 작성 중
- 평가일 = {today}
- 만료일 = {crowd.months(today, 12)}
- 곡명 = {song}
- 버전 = {version}
- 음원 경로 =
- 목적 =
- 평가 구간 =
- 청취·측정 방법 =
- 장르 = {genre}
- 장르 선정 근거 =
- seed = {seed}
- 명단 = Crowd 2.0
- 명단 지문 = {crowd.stamp(rows)}

한계와 보류 사유:

-

## 2. 핵심 권고



## 3. 그룹·장소별 결과

{START}
아직 집계하지 않았다. `python -X utf8 report.py sum` 으로 채운다.
{END}

### 해석과 소수 의견



## 4. 개인별 의견과 점수

근거는 `청취` 또는 `자료`로 적는다. 비어 있으면 미작성이다. `자료`는 가상 추정이며 점수를 적지 않는다.
장소 적합성은 {'/'.join(FIT)}, 재청취·저장·공유·구매 의향은 {'/'.join(WILL)} 중 하나다.
좋거나 불편한 점이 없으면 비워 두고 억지로 만들지 않는다.

### 의견

{table(OPINION, opinions)}

### 회차 조건과 점수

조건은 명단의 시작값이다. 바꾸면 기기도 맞추고 이유를 한계에 적는다. 회차는 `첫` 또는 `재`다. 가중치는 {'/'.join(axes)} 순서다.
여섯 축은 1~5의 정수로 적고 확인할 수 없으면 비운다. 회차 가중치와 총점은 집계 때 채워진다.

{table(SCORE, scores)}

### 참여자 당시 특성

{table(TRAITS, [[d[k] for k in TRAITS] for d in people])}

## 5. 튜닝 우선순위와 승인 상태

|순위|구간|트랙|유지할 매력|문제|제안 변경량|예상 이득|부작용|A/B 확인 기준|
|---|---|---|---|---|---|---|---|---|

- 승인 상태 = 의견만 제시. 수정 승인 없음
"""


def create(song, version, target, seed=None, crd=None, root=None):
    folder = (root or crowd.root / 'records') / safe(song) / safe(version)
    if crd and not re.fullmatch(r'CRD-\d{3,}', crd):
        raise ReportError('업무 ID는 CRD-016 형식입니다')
    seed = secrets.randbits(48) if seed is None else seed
    text = build(song, version, target, seed, crd, crowd.read())
    folder.mkdir(parents=True, exist_ok=True)
    for n in range(1, 1000):
        path = folder / f'{crowd.today}-{n:03d}.md'
        try:
            with path.open('x', encoding='utf-8', newline='\n') as f:
                f.write(text)
            return path
        except FileExistsError:
            continue
    raise ReportError('일련번호가 가득 찼습니다')


# ---------- 읽기와 검사 ----------

def cells(row):
    return [c.strip().replace('\\|', '|') for c in re.split(r'(?<!\\)\|', row.strip())[1:-1]]


def find_table(lines, heading, cols):
    try:
        i = lines.index('### ' + heading)
    except ValueError:
        raise ReportError(f'‘{heading}’ 제목을 찾을 수 없습니다')
    while i < len(lines) and not lines[i].startswith('|'):
        i += 1
    if i >= len(lines) or cells(lines[i]) != cols:
        raise ReportError(f'‘{heading}’ 표의 열 이름이 양식과 다릅니다')
    first = i + 2
    rows, i = [], first
    while i < len(lines) and lines[i].startswith('|'):
        c = cells(lines[i])
        if len(c) != len(cols):
            raise ReportError(f'{i + 1}행: 칸이 {len(c)}개입니다({len(cols)}개 필요). 내용의 | 는 \\| 로 적으세요')
        rows.append(dict(zip(cols, c)))
        i += 1
    return first, rows


def meta(text, key):
    m = re.search(rf'^- {re.escape(key)} =[ \t]*(.*)$', text, re.M)
    if not m:
        raise ReportError(f'‘{key}’ 항목이 없습니다')
    return m[1].strip()


def check(ops, scs, people):
    """입력 오류는 모두 모아 알린다. 반환값은 확인이 필요한 경고다."""
    errors, notes = [], []
    want = [('주' if i < 50 else '타', d['ID']) for i, d in enumerate(people)]
    if [(o['그룹'], o['ID']) for o in ops] != want:
        errors.append('의견 표의 참여자가 seed로 추첨한 명단과 다릅니다')
    if [s['ID'] for s in scs] != [w[1] for w in want]:
        errors.append('점수 표의 참여자가 seed로 추첨한 명단과 다릅니다')
    if errors:
        raise ReportError('\n'.join(errors))
    for o, s, d in zip(ops, scs, people):
        uid, bad = o['ID'], lambda m: errors.append(f"{o['ID']}: {m}")
        rated = [k for k in axes if s[k]]
        body = [o[k] for k in OPINION[4:] if o[k]]
        if o['근거'] not in ('', '청취', '자료'):
            bad('근거는 청취 또는 자료')
        if not o['근거'] and (body or rated):
            bad('내용이 있는데 근거가 비어 있음')
        if rated and o['근거'] != '청취':
            bad('청취하지 않은 의견에는 점수를 적을 수 없음')
        if rated and not o['구간']:
            bad('점수에 해당하는 구간이 없음')
        if any(s[k] not in '12345' or len(s[k]) != 1 for k in rated):
            bad('점수는 1~5의 정수')
        if o['장소 적합성'] not in [''] + FIT:
            bad('장소 적합성은 ' + '/'.join(FIT))
        for k in INTENTS:
            if o[k] not in [''] + WILL:
                bad(f'{k} 의향은 ' + '/'.join(WILL))
        if s['환경'] not in model.scenes:
            bad('환경은 ' + '/'.join(model.scenes))
        if s['피로'] not in list('12345'):
            bad('피로는 1~5')
        if s['동행'] not in ('혼자', '친구와 함께', '지인과 함께'):
            bad('동행 값 확인')
        if s['기분'] not in ('들뜸', '긴장', '무기력', '차분', '호기심'):
            bad('기분 값 확인')
        if s['회차'] not in ('첫', '재'):
            bad('회차는 첫 또는 재')
        if o['근거']:
            if not any(o[k] for k in ('장점', '단점', '제안')):
                notes.append(f'{uid}: 장점·단점·제안이 모두 비어 있음')
            if not o['장소 적합성']:
                notes.append(f'{uid}: 장소 적합성 없음')
            if not o['구간']:
                notes.append(f'{uid}: 구간 없음')
        if s['환경'] != d['환경'] and s['기기'] == d['장비']:
            notes.append(f"{uid}: 환경을 {s['환경']}(으)로 바꿨지만 기기가 {d['장비']} 그대로임")
    if errors:
        raise ReportError('\n'.join(errors))
    return notes


# ---------- 집계 ----------

def num(x):
    return f'{x:.2f}'.rstrip('0').rstrip('.')


def middle(values):
    return num(median(values)) if len(values) >= MIN_GROUP else '개별 의견 참조' if values else '-'


def score_rows(ops, scs, people):
    for o, s, d in zip(ops, scs, people):
        ctx = dict(env=s['환경'], fatigue=int(s['피로']), company=s['동행'], state=s['기분'], repeat=s['회차'] == '재')
        s['기본 가중치'] = '/'.join(d[k] for k in axes)
        s['회차 가중치'] = '/'.join(map(str, model.adjust(d, **ctx))) if o['근거'] else ''
        s['총점'], s['_총점'], s['_기본'] = '', None, None
        if all(s[k] for k in axes):
            v = [int(s[k]) for k in axes]
            s['_총점'] = evaluate.score(d, v, **ctx)[0]
            s['_기본'] = sum((x - 1) * int(d[k]) for x, k in zip(v, axes)) / 4
            s['총점'] = num(s['_총점'])
        elif o['근거']:
            s['총점'] = '보류'


def summarize(ops, scs, people, notes):
    pairs = list(zip(ops, scs, people))
    by = {g: [p for p in pairs if p[0]['그룹'] == g] for g in '주타'}
    out = [f'집계일 {crowd.today}. 아래 수치는 가상 응답을 정리한 것이며 실측이나 통계 추정치가 아니다.']

    out += ['', '**작성 인원**', '', table(
        ['그룹', '추첨', '작성(분모)', '청취', '자료(가상 추정)', '미작성', '총점 산출', '총점 보류'],
        [[g, len(p), sum(bool(o['근거']) for o, _, _ in p), sum(o['근거'] == '청취' for o, _, _ in p),
          sum(o['근거'] == '자료' for o, _, _ in p), sum(not o['근거'] for o, _, _ in p),
          sum(s['_총점'] is not None for _, s, _ in p), sum(s['총점'] == '보류' for _, s, _ in p)]
         for g, p in by.items()])]

    rows = []
    for k in axes:
        for g, p in by.items():
            v = [int(s[k]) for _, s, _ in p if s[k]]
            c = Counter(v)
            rows.append([k, g, len(v), middle(v), '/'.join(str(c[n]) for n in range(1, 6))])
    out += ['', '**축별 점수** (청취한 응답만, 분포는 1/2/3/4/5점 인원)', '', table(['축', '그룹', '인원', '중앙값', '분포'], rows)]

    rows = []
    for g, p in by.items():
        t = [s['_총점'] for _, s, _ in p if s['_총점'] is not None]
        b = [s['_기본'] for _, s, _ in p if s['_총점'] is not None]
        rows.append([g, len(t), middle(t), f'{num(min(t))}~{num(max(t))}' if len(t) >= MIN_GROUP else '-', middle(b)])
    out += ['', '**총점** (100점, 여섯 축이 모두 있는 응답만)', '',
            table(['그룹', '인원', '회차 가중치 중앙값', '범위', '기본 가중치 중앙값'], rows)]

    rows, empty = [], []
    for env in model.scenes:
        found = False
        for basis in ('청취', '자료'):
            for g, p in by.items():
                q = [x for x in p if x[1]['환경'] == env and x[0]['근거'] == basis]
                if not q:
                    continue
                found = True
                label = '청취' if basis == '청취' else '자료(가상 추정)'
                if len(q) < MIN_GROUP:
                    rows.append([env, label, g, len(q)] + ['개별 의견 참조: ' + ', '.join(o['ID'] for o, _, _ in q), ''])
                    continue
                c = Counter(o['장소 적합성'] or '미기재' for o, _, _ in q)
                rows.append([env, label, g, len(q), ' · '.join(f'{k} {c[k]}' for k in FIT + ['미기재'] if c[k]),
                             middle([s['_총점'] for _, s, _ in q if s['_총점'] is not None])])
        if not found:
            empty.append(env)
    out += ['', f'**환경별 결과** (그룹별 {MIN_GROUP}명 미만은 개별 의견으로 본다)', '',
            table(['환경', '근거', '그룹', '인원', '장소 적합성', '총점 중앙값'], rows)]
    if empty:
        out += ['', '작성된 의견이 없는 환경: ' + ', '.join(empty) + '. 필요하면 별도 가설로 적는다.']

    rows = []
    for k in INTENTS:
        for g, p in by.items():
            for basis in ('청취', '자료'):
                c = Counter(o[k] or '미응답' for o, _, _ in p if o['근거'] == basis)
                if c:
                    rows.append([k, g, '청취' if basis == '청취' else '자료(가상 추정)', sum(c.values())]
                                + [c[w] for w in WILL + ['미응답']])
    out += ['', '**의향** (행동 관찰이 아닌 가상 의향)', '', table(['항목', '그룹', '근거', '인원'] + WILL + ['미응답'], rows)]

    access = [f"{o['ID']}({d['접근요구']}, {s['환경']}, {o['장소 적합성'] or '미기재'})" for o, s, d in pairs
              if o['근거'] and d['접근요구'] != '별도 요구 없음' and (o['단점'] or o['장소 적합성'] in ('조건부', '부적합'))]
    low = [f"{o['ID']}({', '.join(k + ' ' + s[k] for k in axes if s[k] in ('1', '2'))})" for o, s, _ in pairs
           if any(s[k] in ('1', '2') for k in axes)]
    out += ['', '**평균에 묻히면 안 되는 의견**', '',
            '- 접근 요구가 있고 불편을 적은 응답: ' + (', '.join(access) or '없음'),
            '- 2점 이하가 있는 응답: ' + (', '.join(low) or '없음')]

    vectors = Counter(tuple(s[k] for k in axes) for _, s, _ in pairs if s['_총점'] is not None)
    if vectors and max(vectors.values()) > 1:
        notes = notes + [f'점수 {sum(vectors.values())}건 중 조합은 {len(vectors)}종, 가장 많은 동일 조합은 '
                         f'{max(vectors.values())}건. 복사한 점수인지 확인']
    out += ['', '**확인할 점**', ''] + ([f'- {n}' for n in notes] or ['- 없음'])
    return '\n'.join(out)


def aggregate(path):
    text = path.read_text(encoding='utf-8-sig')
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise ReportError('집계 시작·끝 표시가 양식과 다릅니다')
    rows = crowd.read()
    if meta(text, '명단 지문') != crowd.stamp(rows):
        raise ReportError('명단이 평가 당시와 달라 다시 집계할 수 없습니다. 기존 집계를 유지합니다')
    try:
        people = crowd.full(crowd.draw(rows, meta(text, '장르'), int(meta(text, 'seed'))))
    except ValueError as e:
        raise ReportError(f'장르 또는 seed 확인: {e}')
    lines = text.split('\n')
    _, ops = find_table(lines, '의견', OPINION)
    first, scs = find_table(lines, '회차 조건과 점수', SCORE)
    notes = check(ops, scs, people)
    score_rows(ops, scs, people)
    for i, s in enumerate(scs):
        lines[first + i] = line([s[k] for k in SCORE])
    result = summarize(ops, scs, people, notes)
    text = '\n'.join(lines)
    text = text[:text.index(START) + len(START)] + '\n' + result + '\n' + text[text.index(END):]
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(text, encoding='utf-8', newline='\n')
    os.replace(tmp, path)
    return result


# ---------- 시험 ----------

def self_test():
    import tempfile

    rows = crowd.read()  # 시험 중 명단은 바뀌지 않으므로 한 번만 읽는다
    crowd.read = lambda: rows
    mark = crowd.stamp(rows)
    crowd.stamp = lambda _: mark

    def fill(path, change):
        """시험용 값을 넣는다. change(번호, 의견, 점수)"""
        lines = path.read_text(encoding='utf-8').split('\n')
        a, ops = find_table(lines, '의견', OPINION)
        b, scs = find_table(lines, '회차 조건과 점수', SCORE)
        for i, (o, s) in enumerate(zip(ops, scs)):
            change(i, o, s)
            lines[a + i], lines[b + i] = line([o[k] for k in OPINION]), line([s[k] for k in SCORE])
        path.write_text('\n'.join(lines), encoding='utf-8', newline='\n')

    def refused(path, change, word):
        before = path.read_bytes()
        fill(path, change)
        broken = path.read_bytes()
        try:
            aggregate(path)
        except ReportError as e:
            assert word in str(e), str(e)
        else:
            raise AssertionError('거부되지 않음: ' + word)
        assert path.read_bytes() == broken  # 오류 시 파일을 바꾸지 않는다
        path.write_bytes(before)

    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        p = create('시험곡', 'v1', 'UK 개러지', 42, 'CRD-999', root)
        assert p.name == f'{crowd.today}-001.md'
        assert create('시험곡', 'v1', 'UK 개러지', 42, None, root).name.endswith('-002.md')
        ids = [x[0] for x in crowd.draw(crowd.read(), 'UK Garage', 42)]
        _, ops = find_table(p.read_text(encoding='utf-8').split('\n'), '의견', OPINION)
        assert [o['ID'] for o in ops] == ids
        for bad in ('a/b', '..', 'con', 'x.', ' '):
            try:
                create(bad, 'v1', 'Techno', 1, None, root)
            except ReportError:
                continue
            raise AssertionError(bad)

        out = aggregate(p)  # 빈 양식
        assert '|주|50|0|0|0|50|0|0|' in out and '- 없음' in out

        def sample(i, o, s):
            if i < 10 or 50 <= i < 54:  # 청취, 점수 있음
                o.update({'근거': '청취', '구간': '0:30~1:00', '장소 적합성': '적합', '장점': '시험 a|b', '재청취': '예'})
                s.update({k: '5' if i < 10 else '3' for k in axes})
            elif i < 15:  # 자료만
                o.update({'근거': '자료', '구간': '전체', '장소 적합성': '보류', '제안': '시험'})
            elif i == 15:  # 한 축 결측
                o.update({'근거': '청취', '구간': '0:00', '장소 적합성': '조건부', '단점': '시험'})
                s.update({k: '2' for k in axes[:5]})
        fill(p, sample)
        out = aggregate(p)
        assert '|주|50|16|11|5|34|10|6|' in out and '|타|50|4|4|0|46|4|0|' in out
        assert '|주|10|100|100~100|100|' in out and '|타|4|50|50~50|50|' in out
        assert '|새로움|주|10|5|0/0/0/0/10|' in out and '|그루브|주|11|5|0/1/0/0/10|' in out
        assert ids[15] in out and '가장 많은 동일 조합은 10건' in out
        once = p.read_bytes()
        aggregate(p)
        assert p.read_bytes() == once and 'a\\|b' in once.decode('utf-8')  # 다시 집계해도 같은 결과

        refused(p, lambda i, o, s: i == 20 and s.update({'그루브': '4'}), '근거가 비어')
        refused(p, lambda i, o, s: i == 12 and s.update({'그루브': '4'}), '청취하지 않은')
        refused(p, lambda i, o, s: i == 0 and s.update({'그루브': '6'}), '1~5의 정수')
        refused(p, lambda i, o, s: i == 0 and o.update({'재청취': '아마'}), '재청취 의향')
        refused(p, lambda i, o, s: i == 0 and o.update({'ID': 'C01-001'}), '추첨한 명단과 다릅니다')
        p.write_text(p.read_text(encoding='utf-8').replace('- 명단 지문 = ', '- 명단 지문 = x'), encoding='utf-8')
        refused(p, lambda i, o, s: None, '명단이 평가 당시와')
    print('report tests passed')


def main():
    p = argparse.ArgumentParser(description='청중 평가서 양식과 집계')
    p.add_argument('--test', action='store_true', help='임시 폴더에서 시험')
    sub = p.add_subparsers(dest='cmd')
    n = sub.add_parser('new', help='패널을 추첨해 빈 평가서를 만든다')
    n.add_argument('song')
    n.add_argument('version')
    n.add_argument('genre')
    n.add_argument('--seed', type=int, help='이미 추첨했을 때 같은 패널을 쓴다')
    n.add_argument('--crd', help='업무 ID')
    s = sub.add_parser('sum', help='작성한 평가서를 검사하고 집계를 채운다')
    s.add_argument('file', type=Path)
    a = p.parse_args()
    try:
        if a.test:
            self_test()
        elif a.cmd == 'new':
            print('평가서', create(a.song, a.version, a.genre, a.seed, a.crd))
        elif a.cmd == 'sum':
            path = a.file.resolve()
            if (crowd.root / 'records').resolve() not in path.parents or not path.is_file():
                raise ReportError('records 폴더 안의 평가서 경로가 필요합니다')
            print(aggregate(path))
        else:
            p.print_help()
    except ReportError as e:
        sys.exit(str(e))


if __name__ == '__main__':
    main()
