"""장르별 프로듀서 조회와 청중 장르표 대조. 읽기 전용."""
from pathlib import Path
import sys

home = Path(__file__).resolve().parent
crowd = next(p / 'Crowd' for p in home.parents if (p / 'Crowd/genres.txt').is_file())
folders = {p.name for p in (crowd / 'Persona Categories').iterdir() if p.is_dir()}
roles = {}
aliases = {}

def key(s):
    return ''.join(c for c in s.casefold() if c.isalnum())

def add(alias, name):
    if aliases.setdefault(key(alias), name) != name:
        raise ValueError('별칭 중복 ' + alias)

for line in (crowd / 'genres.txt').read_text(encoding='utf-8-sig').splitlines():
    if line.strip():
        name, ko, focus = line.split('|')
        if name in roles:
            raise ValueError(name)
        roles[name] = (ko, focus)
        for alias in (name, ko):
            add(alias, name)

for alias, name in [('테크노하우스','Tech House'), ('DnB','Drum & Bass'),
                    ('UKG','UK Garage'), ('알앤비','R&B'), ('EDM트랩','EDM Trap'),
                    ('드럼앤베이스','Drum & Bass'), ('힙합트랩','Trap')]:
    add(alias, name)

cards = {}
for line in (home / '장르별 프로듀서.md').read_text(encoding='utf-8-sig').splitlines():
    if line.startswith('| ') and not line.startswith('| 담당 |'):
        name, action, test = map(str.strip, line.strip('|').split('|'))
        if name in cards or not action or not test:
            raise ValueError(line)
        cards[name] = (action, test)

diagnoses = {}
for line in (home / '진단.md').read_text(encoding='utf-8-sig').splitlines():
    if line.startswith('| ') and not line.startswith('| 장르 |'):
        name, *fields = map(str.strip, line.strip('|').split('|'))
        if name in diagnoses or len(fields)!=7 or not all(fields) or ' / ' not in fields[2]:
            raise ValueError(line)
        diagnoses[name] = fields

valid = folders & roles.keys() & cards.keys() & diagnoses.keys()
mixes={}
for line in (home/'복합장르.md').read_text(encoding='utf8').splitlines():
    if line.startswith('| ') and not line.startswith('| 주 담당 |'):
        main,sub,brief,trial=map(str.strip,line.strip('|').split('|'))
        if main not in valid or sub not in valid or main==sub or (main,sub) in mixes:
            raise ValueError(line)
        mixes[main,sub]=(brief,trial)

def mixed(main,sub,locked=False):
    if main==sub:
        raise ValueError('서로 다른 장르를 지정하세요.')
    out=[f'주 담당 {main} · 보조 담당 {sub}', '주 담당 보존  '+diagnoses[main][-1],
         '보조 담당 검수  '+diagnoses[sub][-1]]
    if locked:
        out.append('편집 금지 · 기존 자료로만 검토')
    elif (main,sub) in mixes:
        brief,trial=mixes[main,sub]
        out.extend(['같은 제약일 때만 참고  '+brief,trial])
    else:
        out.append('전용 사례 없음. 주 담당 고정 조건을 먼저 확인하고 보조안이 충돌하면 적용 보류.')
    return '\n'.join(out)

def consult(name, result='전체', locked=False):
    ko, focus = roles[name]
    action, test = cards[name]
    scope, case, causes, probe, yes, no, goal = diagnoses[name]
    lines=[f'{name} ({ko}) AI 프로듀서 v2', '검토 항목  '+focus]
    if locked:
        return '\n'.join(lines+['편집 금지 · 기존 자료로만 검토',case, causes, '확인할 질문  '+probe, '보존  '+goal])
    if result=='전체':
        lines.extend(['기본 비교  '+action, '범위  '+scope,'기본 채택  '+test])
    lines.extend(['예외  '+case,'원인 후보  '+causes,'구분 시험  '+probe])
    if result in ('전체','예'):
        lines.append('예  '+yes)
    if result in ('전체','아니오'):
        lines.append('아니오  두 번째 원인 확인 시에만 '+no)
    if result not in ('예','아니오','전체'):
        lines.append('교정 보류 · 원인별 단독 신호와 문제 구간을 확인한다.')
    lines.extend(['검수  '+goal,'허용된 복사본에서 한 변수씩 같은 체감 음량으로 교차 비교. 두 원인 모두 미확인 시 보류. 개선이 없거나 보존 조건 위반 시 원복.'])
    return '\n'.join(lines)

if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('genre',nargs='*')
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--result',choices=['예','아니오','미확인','전체'],default='전체',help='해당 예외 구분 시험의 관찰 결과')
    parser.add_argument('--locked',action='store_true',help='편집 금지')
    parser.add_argument('--with',dest='secondary',help='보조 장르')
    args=parser.parse_args()
    query = ' '.join(args.genre)
    if args.check:
        missing = (folders | roles.keys() | cards.keys() | diagnoses.keys() | set(aliases.values())) - valid
        if missing or not valid:
            sys.exit('대조 필요 ' + str(sorted(missing)))
        print(f'{len(valid)}개 폴더·장르·담당 일치, 조회 키 {len(aliases)}개')
    else:
        name = aliases.get(key(query))
        if name not in valid:
            sys.exit('미등록 또는 복합 장르입니다. 주 장르를 확인하세요.')
        if args.secondary is not None:
            sub=aliases.get(key(args.secondary))
            if sub not in valid or sub==name or args.result!='전체':
                parser.error('유효한 별도 보조 장르를 지정하고 구분 시험은 장르별로 조회하세요.')
            print(mixed(name,sub,args.locked))
        else:
            print(consult(name,args.result,args.locked))
        for report in sorted((home / '트렌드').glob('????-??.md'), reverse=True):
            row = next((s for s in report.read_text(encoding='utf-8-sig').splitlines()
                        if s.startswith(f'| {name} |')), None)
            if row and not args.locked:
                print('최근 조사 참고', report.stem, row)
                break
