"""MPR-018. python -B -X utf8 검증/v3.3-재시험.py  # 읽기 전용"""
from pathlib import Path
import re, sys
root=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(root))
import producer as p
old=root/'검증/v3.3-적용전'
assert not p.errors and len(p.valid)==40,p.errors
fields=['템포','리듬','베이스','화성','음색','구간 시작안']
def parse(t): return dict(l[2:].rstrip('\r').split(' = ',1) for l in t.split('\n') if l.startswith('- ') and ' = ' in l)
changed=0
for g,d in p.profiles.items():
    t=(p.base/g/(d['ID']+'.md')).read_bytes().decode()
    prev=old/(d['ID']+'.txt')
    if not prev.exists():
        assert d['버전']=='3.2',g; continue
    changed+=1; before=parse(prev.read_bytes().decode())
    # 기존 판단은 버전 외에 그대로여야 한다.
    assert before['버전']=='3.2' and d['버전']=='3.3' and all(d[k]==v for k,v in before.items() if k!='버전'),g
    if g=='Hard Techno':
        assert set(d)-set(before)=={'리듬'}; continue
    assert set(d)-set(before)==set(fields),g
    part=t.split('## 장르 제작 기준 · v3.3')[1].split('## 첫 비교')[0]
    urls=re.findall(r'\]\((https://[^)]+)\)',part)
    assert urls and not any('ableton.com' in u for u in urls) and '미검증' in part,g
assert changed==33
# 40명 모두 템포 범위와 전곡 구성을 갖고, 실습 템포가 자기 범위 안에 있어야 한다.
for g,d in p.profiles.items():
    tempo=next(v for k,v in d.items() if k.endswith('템포') and k!='시험 템포')
    trial=int(d['시험 템포'].split()[0])
    spans=[(int(a),int(b)) for a,b in re.findall(r'(\d+)~(\d+)',tempo)]
    assert spans and any(a<=trial<=b for a,b in spans),(g,trial,spans)
    assert '구간 시작안' in d and ('마디' in d['구간 시작안'] or g=='Ambient'),g
    for design in (False,True):
        pre='추가 ' if design else ''
        y,n,goal=(d[pre+k] for k in ('예','아니오','검수'))
        for ans,take,skip in (('예',y,[n]),('아니오',n,[y]),('미확인','교정 보류',[y,n])):
            m=p.consult(g,ans,False,design)
            assert take in m and goal in m and '원복' in m and not any(s in m for s in skip),g
        assert all(s not in p.consult(g,'전체',True,design) for s in (y,n)),g
for (a,b),(_,trial) in p.mixes.items():
    assert trial in p.mixed(a,b) and trial not in p.mixed(a,b,True)
print('PASS 40개 조회, 33개 보강, 7개 유지, 기존 판단 보존, 실습 템포 범위 일치, 분기 240, 복합',len(p.mixes))
