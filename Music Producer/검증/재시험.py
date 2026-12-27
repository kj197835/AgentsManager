"""python -B -X utf8 검증/재시험.py [v2]  # v2 인수는 격리본"""
from pathlib import Path
import sys, subprocess, re

folder=Path(__file__).resolve().parent
root=folder/'v2' if sys.argv[1:]==['v2'] else folder.parent
sys.path.insert(0,str(root))
import producer as p

expected="""Hip Hop|더블|딜레이
Boom Bap|페이드아웃|페이드인
Trap|활주|이전 음
Drill|종점 고정|킥 꼬리
K-Pop|리턴|타격
Dance Pop|가이드|화음
R&B|최저 성부|내성
Alternative R&B|웨트|레벨
Neo Soul|스네어|베이스
Disco|낮은 음|윗음
Nu Disco|페이드|센드
House|코드|셰이커
Tech House|리턴|빌드
Deep House|최저음|차저음
Afro House|보조|기준
Progressive House|패드|필터
Organic House|꼬리|센드
Bass House|덕킹|어택
Minimal Deep Tech|크로스페이드|리턴
Melodic House & Techno|필터|더블
Techno|극성|확장기
Hard Techno|라이드|오픈햇
Hypnotic Techno|길이 고정|드론
Trance|필터|릴리스
Psytrance|복귀|어택
UK Garage|약박 햇|고스트
Drum & Bass|햇|필인
Liquid DnB|레벨|편집 없이
Jungle|페이드|트리거
Dubstep|단축|셸프
Breaks|잔향|필인
Hardstyle|어택 고정|분리 불가
Amapiano|로그 드럼|서브
Latin Electronic|필인|딜레이
Brazilian Funk|자음|센드
Electro House|폭|극성
Future Bass|코드|압축
Ambient|큐 고정|리턴
Downtempo|긴 음|릴리스
EDM Trap|라이저|리턴"""
old={r.split('|')[1].strip():r.split('|')[3].strip() for r in (folder/'2026-12-27.md').read_text(encoding='utf8').splitlines() if r.startswith('| ') and r.count('|')==5}
before={r.split('|')[1].strip():r.split('|')[2].strip() for r in (folder/'v1'/'장르별 프로듀서.md').read_text(encoding='utf8').splitlines() if r.startswith('| ')}
changed={g for g in p.valid if before[g]!=p.cards[g][0]}
assert changed=={'Drill','R&B','Disco','Hypnotic Techno','Psytrance','Breaks','Hardstyle'}
assert len(p.valid)==40 and p.valid=={s.split('|')[0] for s in expected.splitlines()}
report=['# v2 장르별 회귀시험 기록','', '각 행은 기존 반례, 예로 관찰한 경우, 아니오 후 두 번째 원인이 확인된 경우, 보호 목표를 표시한다.','', '| 장르 | 기존 반례 | 예 | 아니오 | 검수 |','|---|---|---|---|---|']
for line in expected.splitlines():
    name,a,b=line.split('|')
    ko=p.roles[name][0]
    assert all(p.aliases[p.key(x)]==name for x in (name,ko))
    scope,case,causes,probe,y,n,goal=p.diagnoses[name]
    assert a in y and b in n and y!=n and probe.endswith('가'),name
    for flag,take,avoid in [('예',y,n),('아니오',n,y),('미확인','교정 보류',y)]:
        s=p.consult(name,flag)
        assert take in s and avoid not in s and '원복' in s and goal in s
        assert flag!='미확인' or n not in s
        locked=p.consult(name,flag,True)
        assert '편집 금지' in locked and all(x not in locked for x in (y,n,p.cards[name][0]))
    assert p.cards[name][0] in p.consult(name) and scope in p.consult(name)
    report.append(f'| {name} | {old[name]} | {y} | {n} | {goal} |')
assert len(p.mixes)==20 and {g for pair in p.mixes for g in pair}==p.valid
for (main,sub),(brief,trial) in p.mixes.items():
    assert trial in p.mixed(main,sub) and trial not in p.mixed(main,sub,True)
    assert '적용 보류' in p.mixed(sub,main)
print('PASS 20 mixed, 20 reversed, 20 locked pairs')
for query in ['Trap + House','비등록','']:
    assert p.key(query) not in p.aliases
for args,phrase in [(['--check'],'40개'),(['테크노하우스','--result','예'],'직전 1박 효과음'),(['드릴','--locked'],'편집 금지'),(['드릴','--result','미확인'],'교정 보류')]:
    assert phrase in subprocess.check_output([sys.executable,'-B','-X','utf8',str(root/'producer.py'),*args]).decode()
print('PASS',root,'40 roles, 80 names, 7 revised, 80 branches, 40 unknown, 120 locked, 4 CLI')
(root if root.name=='v2' else folder).joinpath('v2-결과.md').write_text('\n'.join(report)+'\n',encoding='utf8')
