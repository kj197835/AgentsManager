"""장르별 프로듀서 조회와 청중 장르표 대조. 읽기 전용."""
from pathlib import Path
import sys, re, unicodedata
from urllib.parse import quote

home = Path(__file__).resolve().parent
crowd = next(p / 'Crowd' for p in home.parents if (p / 'Crowd/genres.txt').is_file())
folders = {p.name for p in (crowd / 'Persona Categories').iterdir() if p.is_dir()}
roles = {}
aliases = {}

def key(s):
    s=''.join(unicodedata.normalize('NFKC',s).casefold().split())
    if s in {'r&b','alternativer&b','drum&bass','melodichouse&techno','멜로딕하우스·테크노'}:
        return ''.join(c for c in s if c.isalnum())
    if s in ('k-pop','케이-팝') or re.fullmatch(r'p\d+-\d+',s):
        return s.replace('-','')
    return s if s.isalnum() else ''

def add(alias, name):
    if aliases.setdefault(key(alias), name) != name:
        raise ValueError('별칭 중복 ' + alias)

catalog = {line.split('|')[0]:line.split('|')[1] for line in
           (crowd/'genres.txt').read_text(encoding='utf-8-sig').splitlines() if line.strip()}
base = home/'Producer Categories'
profiles, cards, diagnoses, errors = {}, {}, {}, []
diagnostic_fields = ['시험 범위','예외 상황','원인 후보','구분 시험','예','아니오','검수']
design_fields = ['보완 분야','시험 템포','소리와 화성','구간 실습','추가 상황','추가 시험','추가 예','추가 아니오','추가 검수']
schema = ['ID','장르','한글','버전','검토 항목','작곡가 질문','전개 전략','기본 비교','기본 채택','구간 시작안','제약','대조','반려'] + diagnostic_fields + design_fields
index=(base/'전체명단.md').read_text(encoding='utf-8-sig').splitlines()
def plan_fields(data):
    keys=list(data)
    return keys[keys.index('전개 전략')+1:keys.index('구간 시작안')+1]

plan_types={
    'Ambient':'템포|화성|음색|공간|층 관리',
    'Brazilian Funk':'하위 스타일과 템포|기본 리듬|저음|구호|화성과 음색',
    'Breaks':'템포|브레이크 선택|슬라이스|레이어|베이스와 화성',
    'Drill':'템포|리듬|킥|808과 활주|화성과 음색',
    'Hard Techno':'템포|리듬|킥|럼블|스탭과 스크리치|퍼커션',
    'House':'템포|리듬|베이스|화성과 스탭|음색',
    'Latin Electronic':'하위 스타일|템포|뎀보우|클라베|베이스와 악기',
    'Organic House':'템포|리듬|베이스|화성과 선율|음색',
}

def verify(data, name, index):
    if any(not data.get(k) for k in schema) or not re.fullmatch(r'\d+\.\d+',data['버전']):
        raise ValueError('필수 항목 또는 버전 오류')
    fields=plan_fields(data)
    tempo=[k for k in fields if k.endswith('템포')]
    required=plan_types.get(name,'템포|리듬|베이스|화성|음색').split('|')
    if len(tempo)!=1 or any(k not in fields or not data[k].strip() for k in required):
        raise ValueError('장르 설계 누락')
    ident=data['ID']
    line=f"| [{ident}]({quote(name)}/{ident}.md) | {name} | {data['한글']} | {data['검토 항목']} |"
    if index.count(line)!=1 or sum(r.startswith('| ['+ident+']') for r in index)!=1:
        raise ValueError('명단의 ID·장르·전문 분야 불일치')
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
        verify(data,name,index)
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
        parts=[s.strip() for s in line.strip('|').split('|')]
        if len(parts)!=4 or not all(parts):
            errors.append('복합 사례 형식 오류 '+line)
            continue
        main,sub,brief,trial=parts
        if main not in valid or sub not in valid or main==sub or (main,sub) in mixes:
            errors.append('복합 사례 확인 필요 '+line)
            continue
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

def consult(name, result='전체', locked=False, design=False, alternate=False, plan=False):
    ko, focus = roles[name]
    action, test = cards[name]
    scope, case, causes, probe, yes, no, goal = diagnoses[name]
    person=profiles[name]
    lines=[f"{name} ({ko}) AI 프로듀서 {person['ID']} v{person['버전']}",
           str(base/name/(person['ID']+'.md')), '검토 항목  '+focus,
           '작곡가 질문  '+person['작곡가 질문']]
    if locked or result=='미확인' or (result=='아니오' and not alternate):
        label='편집 금지 · 기존 자료로만 검토' if locked else '교정 보류 · 기존 관찰 자료 확인'
        reason='다른 원인이 별도로 확인됐나요?' if result=='아니오' else '현재 구간과 대조 구간의 차이가 무엇인가요?'
        return '\n'.join(lines+[label,reason,'보존  '+person['추가 검수' if design else '검수']])
    if result=='전체':
        lines.extend(['제약  '+person['제약'],'대조  '+person['대조'],'반려  '+person['반려']])
        if plan:
            return '\n'.join(lines+['기존 곡의 의도와 템포 우선 · 새 곡용 출발 예시']+
                              [k+'  '+person[k] for k in plan_fields(person)])
    if design:
        topic,bpm,sound,section,scenario,check,positive,other,criterion=(person[k] for k in design_fields)
        lines += ['보완 분야  '+topic,'상황  '+scenario,'확인 질문  '+check,'검수  '+criterion]
        if result=='전체':
            lines += ['실습 시작값  '+bpm+' · 기존 곡의 템포 우선',sound,section]
        if result in ('전체','예'):
            lines.append('예  '+positive)
        if result in ('전체','아니오'):
            lines.append('아니오  다른 원인이 확인될 때만 '+other)
        return '\n'.join(lines+['한 변수씩 같은 체감 음량에서 비교한다. 검수 조건을 잃으면 원복한다.'])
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
    parser.add_argument('--plan',action='store_true',help='새 곡의 장르 설계와 전곡 구성')
    parser.add_argument('--alternate-confirmed',action='store_true',help='아니오 이후 다른 원인을 별도로 확인한 경우')
    parser.add_argument('--with',dest='secondary',help='보조 장르')
    args=parser.parse_args()
    query = ' '.join(args.genre)
    if args.check:
        missing = (folders | catalog.keys() | roles.keys() | set(aliases.values())) - valid
        if missing or errors or not valid:
            sys.exit('대조 필요 ' + str(sorted(missing)+errors))
        print(f'{len(valid)}개 폴더·장르·담당 일치, 조회 키 {len(aliases)}개')
    else:
        name = aliases.get(key(query))
        if name not in valid:
            sys.exit('미등록 또는 복합 장르입니다. 주 장르와 --with 보조 장르를 구분하세요.')
        if args.alternate_confirmed and args.result!='아니오':
            parser.error('다른 원인 확인은 --result 아니오와 함께 사용하세요.')
        if args.plan and (args.design or args.secondary or args.result!='전체'):
            parser.error('--plan은 단일 담당의 전체 설계 전용입니다.')
        if args.secondary is not None:
            sub=aliases.get(key(args.secondary))
            if sub not in valid or sub==name or args.result!='전체' or args.design:
                parser.error('유효한 별도 보조 장르를 지정하고 구분 시험은 장르별로 조회하세요.')
            print(mixed(name,sub,args.locked))
        else:
            print(consult(name,args.result,args.locked,args.design,args.alternate_confirmed,args.plan))
        if not args.locked and args.result=='전체':
            for genre in ([name,sub] if args.secondary is not None else [name]):
                for report in sorted((home / '트렌드').glob('????-??.md'), reverse=True):
                    row = next((s for s in report.read_text(encoding='utf-8-sig').splitlines()
                                if s.startswith(f'| {genre} |')), None)
                    if row:
                        print('최근 조사 참고', profiles[genre]['ID'], report.stem, row)
                        break
