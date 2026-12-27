"""장르별 프로듀서 조회와 청중 장르표 대조. 읽기 전용."""
from pathlib import Path
import sys

home = Path(__file__).resolve().parent
crowd = home.parent / 'Crowd'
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

valid = folders & roles.keys() & cards.keys()
if __name__ == '__main__':
    query = ' '.join(sys.argv[1:])
    if query == '--check':
        missing = (folders | roles.keys() | cards.keys() | set(aliases.values())) - valid
        if missing or not valid:
            sys.exit('대조 필요 ' + str(sorted(missing)))
        print(f'{len(valid)}개 폴더·장르·담당 일치, 조회 키 {len(aliases)}개')
    else:
        name = aliases.get(key(query))
        if name not in valid:
            sys.exit('미등록 또는 복합 장르입니다. 주 장르를 확인하세요.')
        ko, focus = roles[name]
        action, test = cards[name]
        print(f'{name} ({ko}) AI 프로듀서 v1\n검토 항목  {focus}\n비교안  {action}\n채택 기준  {test}')
        for report in sorted((home / '트렌드').glob('????-??.md'), reverse=True):
            row = next((s for s in report.read_text(encoding='utf-8-sig').splitlines()
                        if s.startswith(f'| {name} |')), None)
            if row:
                print('최근 조사 참고', report.stem, row)
                break
