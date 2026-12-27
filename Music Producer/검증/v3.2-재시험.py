"""MPR-017. python -B -X utf8 검증/v3.2-재시험.py [--stage]"""
from pathlib import Path
import math, subprocess, sys
folder=Path(__file__).resolve().parent
root=folder/'v3.2-격리' if '--stage' in sys.argv else folder.parent
sys.path.insert(0,str(root))
import producer as p

# 새 사례의 두 경로를 바꾸거나 다른 프로필을 잘못 읽는 오류 탐지용이다.
expected="""샘플/베이스
셸프/어택
병렬/루트
타격/롤
패드/더블
반음/원키
내성/코러스
늘린/고역
편차/건반
리듬/탐
경로/공진
킥/햇
감쇠/찹
음역/생략
보컬/베이스
마지막/근음
기준점/시작
서브/릴리스
강약/쉼
근음/패드
지연/재시작
리미터/성부
오프셋/정점
아르페지오/베이스
발진기/꼬리
스탭/서브
중앙/디튠
성부/센드
서브/저역
FM/필터
기준점/마커
왜곡/더블
서브/종점
백비트/브라스
탐/콩가
측면/옥타브
더블/필터
피드백/고음
저음/내성
더블/노트""".splitlines()
assert not p.errors and len(p.valid)==len(expected)==40,p.errors
assert len(set(d['추가 상황'] for d in p.profiles.values()))==40
for num,pair in enumerate(expected,1):
    ident=f'P{num:02}-001'
    name=p.aliases[p.key(ident)]
    d=p.profiles[name]
    prev=(folder/'v3.2-적용전'/(ident+'.txt')).read_text(encoding='utf8')
    assert all(p.aliases[p.key(q)]==name for q in [name,d['한글'],ident])
    assert d['버전']=='3.2' and '- 장르 = '+name+'\n' in prev
    assert d['추가 상황']!=d['예외 상황'] and d['추가 시험'].endswith('가')
    assert all(tok in d[k] for tok,k in zip(pair.split('/'),['추가 예','추가 아니오'])),name
    assert int(d['시험 템포'].split()[0])>0
    for design in [False,True]:
        prefix='추가 ' if design else ''
        y,n,goal=[d[prefix+k] for k in ('예','아니오','검수')]
        assert y!=n and y in p.consult(name,design=design) and n in p.consult(name,design=design)
        for answer,take,skip in [('예',y,[n]),('아니오',n,[y]),('미확인','교정 보류',[y,n])]:
            msg=p.consult(name,answer,False,design)
            assert take in msg and goal in msg and '원복' in msg and not any(s in msg for s in skip),name
            locked=p.consult(name,answer,True,design)
            assert '편집 금지' in locked and all(s not in locked for s in (y,n,d['소리와 화성'],d['기본 비교'])),name
    assert d['소리와 화성'] in p.consult(name,design=True)
    assert d['구간 실습'] in p.consult(name,design=True)
for (a,b),(_,trial) in p.mixes.items():
    assert trial in p.mixed(a,b) and trial not in p.mixed(a,b,True) and '적용 보류' in p.mixed(b,a)
assert len(p.mixes)==20
assert math.lcm(15,16)==240 and '240칸' in p.profiles['Hypnotic Techno']['소리와 화성']
assert '126~135' in p.profiles['Latin Electronic']['소리와 화성']
assert all(t in p.profiles['Brazilian Funk']['소리와 화성'] for t in ('킥','탐','콩가'))
for args,phrase in [(['--check'],'40개'),(['P12-001','--design'],'중복 킥'),
                    (['테크하우스','--design','--result','미확인'],'교정 보류'),
                    (['Drill','--design','--locked'],'편집 금지')]:
    assert phrase in subprocess.check_output([sys.executable,'-B','-X','utf8',str(root/'producer.py'),*args]).decode()
print('PASS',root,'40 profiles / 80 scenarios / 160 results / 80 holds / 240 locked / 20 pairs / 4 CLI')
