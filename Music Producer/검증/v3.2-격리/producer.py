"""장르별 프로듀서 조회와 청중 장르표 대조. 읽기 전용."""
from pathlib import Path
import sys, re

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

catalog = {line.split('|')[0]:line.split('|')[1] for line in
           (crowd/'genres.txt').read_text(encoding='utf-8-sig').splitlines() if line.strip()}
base = home/'Producer Categories'
profiles, cards, diagnoses, errors = {}, {}, {}, []
diagnostic_fields = ['시험 범위','예외 상황','원인 후보','구분 시험','예','아니오','검수']
design_fields = ['보완 분야','시험 템포','소리와 화성','구간 실습','추가 상황','추가 시험','추가 예','추가 아니오','추가 검수']
schema = ['ID','장르','한글','버전','검토 항목','작곡가 질문','전개 전략','기본 비교','기본 채택'] + diagnostic_fields + design_fields
for folder in sorted(base.iterdir()):
    if not folder.is_dir():
        continue
    name = folder.name
    try:
        files = [f for f in folder.glob('*.md') if f.name!='HISTORY.md']
        if len(files)!=1 or not (folder/'HISTORY.md').is_file():
            raise ValueError('담당 원본 또는 이력 확인 필요')
        path = files[0]
        data = {}
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            if line.startswith('- ') and ' = ' in line:
                label,value=line[2:].split(' = ',1)
                if label in data:
                    raise ValueError('중복 필드 '+label)
                data[label]=value.strip()
        if any(not data.get(k) for k in schema) or ' / ' not in data['원인 후보']:
            raise ValueError('필수 진단 항목 확인 필요')
        ident, ko = data['ID'], data['한글']
        if (data['장르']!=name or catalog.get(name)!=ko or path.stem!=ident
                or not re.fullmatch(r'P\d{2,}-\d{3}',ident)):
            raise ValueError('장르 또는 ID 불일치')
        for alias in (name,ko,ident):
            add(alias,name)
        profiles[name]=data
        roles[name]=(ko,data['검토 항목'])
        cards[name]=(data['기본 비교'],data['기본 채택'])
        diagnoses[name]=[data[k] for k in diagnostic_fields]
    except (OSError,ValueError) as exc:
        errors.append(f'{name} {exc}')

for alias, name in [('테크노하우스','Tech House'), ('DnB','Drum & Bass'),
                    ('UKG','UK Garage'), ('알앤비','R&B'), ('EDM트랩','EDM Trap'),
                    ('드럼앤베이스','Drum & Bass'), ('힙합트랩','Trap')]:
    add(alias, name)

valid = folders & roles.keys() & cards.keys() & diagnoses.keys()
mixes={}
for line in (home/'복합장르.md').read_text(encoding='utf8').splitlines():
    if line.startswith('| ') and not line.startswith('| 주 담당 |'):
        main,sub,brief,trial=map(str.strip,line.strip('|').split('|'))
        if main not in catalog or sub not in catalog or main==sub or (main,sub) in mixes:
            raise ValueError(line)
        mixes[main,sub]=(brief,trial)

def mixed(main,sub,locked=False):
    if main==sub:
        raise ValueError('서로 다른 장르를 지정하세요.')
    out=[f"주 담당 {main} {profiles[main]['ID']} · 보조 담당 {sub} {profiles[sub]['ID']}", '주 담당 보존  '+diagnoses[main][-1],
         '보조 담당 검수  '+diagnoses[sub][-1]]
    if locked:
        out.append('편집 금지 · 기존 자료로만 검토')
    elif (main,sub) in mixes:
        brief,trial=mixes[main,sub]
        out.extend(['같은 제약일 때만 참고  '+brief,trial])
    else:
        out.append('전용 사례 없음. 주 담당 고정 조건을 먼저 확인하고 보조안이 충돌하면 적용 보류.')
    return '\n'.join(out)

def consult(name, result='전체', locked=False, design=False):
    ko, focus = roles[name]
    action, test = cards[name]
    scope, case, causes, probe, yes, no, goal = diagnoses[name]
    person=profiles[name]
    lines=[f"{name} ({ko}) AI 프로듀서 {person['ID']} v{person['버전']}",
           str(base/name/(person['ID']+'.md')), '검토 항목  '+focus,
           '작곡가 질문  '+person['작곡가 질문']]
    if design:
        topic,bpm,sound,section,scenario,check,positive,other,criterion=(person[k] for k in design_fields)
        lines += ['보완 분야  '+topic,'상황  '+scenario,'확인 질문  '+check,'검수  '+criterion]
        if locked:
            return '\n'.join(lines+['편집 금지 · 기존 자료로만 확인'])
        if result=='전체':
            lines += ['실습 시작값  '+bpm+' · 기존 곡의 템포 우선',sound,section]
        if result in ('전체','예'):
            lines.append('예  '+positive)
        if result in ('전체','아니오'):
            lines.append('아니오  다른 원인이 확인될 때만 '+other)
        if result=='미확인':
            lines.append('교정 보류 · 비교 구간과 보존 조건을 먼저 확인한다.')
        return '\n'.join(lines+['한 변수씩 같은 체감 음량에서 비교한다. 검수 조건을 잃으면 원복한다.'])
    if locked:
        return '\n'.join(lines+['편집 금지 · 기존 자료로만 검토',case, causes, '확인할 질문  '+probe, '보존  '+goal])
    if result=='전체':
        lines.extend(['전개 전략  '+person['전개 전략'],'작곡 설계 (--design)  '+person['보완 분야'],'기본 비교  '+action, '범위  '+scope,'기본 채택  '+test])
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
    parser.add_argument('--design',action='store_true',help='장르별 작곡 실습과 별도 진단 사례')
    parser.add_argument('--with',dest='secondary',help='보조 장르')
    args=parser.parse_args()
    query = ' '.join(args.genre)
    if args.check:
        from urllib.parse import quote
        index=(base/'전체명단.md').read_text(encoding='utf8')
        for genre,person in profiles.items():
            ident=person['ID']
            if index.count(f'[{ident}]({quote(genre)}/{ident}.md)')!=1:
                errors.append(genre+' 명단 링크 확인 필요')
        missing = (folders | catalog.keys() | roles.keys() | set(aliases.values())) - valid
        if missing or errors or not valid:
            sys.exit('대조 필요 ' + str(sorted(missing)+errors))
        print(f'{len(valid)}개 폴더·장르·담당 일치, 조회 키 {len(aliases)}개')
    else:
        name = aliases.get(key(query))
        if name not in valid:
            sys.exit('미등록 또는 복합 장르입니다. 주 장르를 확인하세요.')
        if args.secondary is not None:
            sub=aliases.get(key(args.secondary))
            if sub not in valid or sub==name or args.result!='전체' or args.design:
                parser.error('유효한 별도 보조 장르를 지정하고 구분 시험은 장르별로 조회하세요.')
            print(mixed(name,sub,args.locked))
        else:
            print(consult(name,args.result,args.locked,args.design))
        if not args.locked and args.result=='전체':
            for genre in ([name,sub] if args.secondary is not None else [name]):
                for report in sorted((home / '트렌드').glob('????-??.md'), reverse=True):
                    row = next((s for s in report.read_text(encoding='utf-8-sig').splitlines()
                                if s.startswith(f'| {genre} |')), None)
                    if row:
                        print('최근 조사 참고', profiles[genre]['ID'], report.stem, row)
                        break
