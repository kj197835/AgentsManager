"""MPR-019. 일반 시험은 읽기 전용. --stage로 격리본, --sets로 로컬 저장본 통계 확인."""
from pathlib import Path
import sys, math, subprocess, runpy
from unittest.mock import patch
here=Path(__file__).resolve().parent
root=here/'v3.4-격리' if '--stage' in sys.argv else here.parent
sys.path.insert(0,str(root))
import producer as p
assert len(p.valid)==40 and not p.errors,p.errors
assert len({d['제약'] for d in p.profiles.values()})==40
for g,d in p.profiles.items():
    assert d['버전']=='3.4'
    assert all(p.aliases[p.key(s)]==g for s in (g,d['한글'],d['ID']))
    plan=p.consult(g,plan=True)
    for k in ['제약','대조','반려',*p.plan_fields(d)]:
        assert d[k] in plan,(g,k)
    for k in ['버전',*p.plan_fields(d)]:
        bad=d.copy()
        bad[k]='오류' if k=='버전' else ''
        try:p.verify(bad,g,p.index)
        except ValueError:pass
        else:raise AssertionError((g,k))
    for design in (False,True):
        pre='추가 ' if design else ''
        y,n,goal=[d[pre+k] for k in ['예','아니오','검수']]
        for ans,alt,take,skip in [('예',False,y,n),('아니오',True,n,y)]:
            m=p.consult(g,ans,False,design,alt)
            assert take in m and skip not in m and goal in m and '원복' in m,g
        for ans in ('미확인','아니오','예','전체'):
            for locked in (True,False):
                if not locked and ans not in ('아니오','미확인'):continue
                m=p.consult(g,ans,locked,design)
                assert ('편집 금지' if locked else '교정 보류') in m
                assert not any(d[k] in m for k in ('예','아니오','기본 비교','구분 시험','추가 예','추가 아니오','추가 시험','대조','구간 시작안')),g
    assert d['구간 시작안'] not in p.consult(g,locked=True,plan=True)
for (a,b),(_,trial) in p.mixes.items():
    assert trial in p.mixed(a,b) and trial not in p.mixed(a,b,True)
assert len(p.mixes)==20
for q in ['힙합 + 트랩','테크노 / 하우스','테크노 | 하우스','힙합·트랩','힙합×트랩','테크노＋하우스','힙합＆트랩','힙합, 트랩']:
    assert p.key(q) not in p.aliases,q
assert p.aliases[p.key('R＆B')]=='R&B'
assert p.aliases[p.key('테크노하우스')]=='Tech House'
orig=Path.read_text
def mock_read(f,*args,**kwargs):
    text=orig(f,*args,**kwargs)
    if f.name=='복합장르.md':return text.replace('| House | Breaks |','| Typo | Breaks |')
    if f.name=='전체명단.md':return text.replace('| House | 하우스 |','| Trap | 하우스 |')
    return text
with patch.object(Path,'read_text',mock_read):
    t=runpy.run_path(str(root/'producer.py'))
    assert t['valid']==p.valid-{'House'} and len(t['errors'])>=2 and 'Trap' in t['consult']('Trap')
for args,needle in [(['--check'],'40개'),(['P06-001','--plan'],'16.25Hz'),(['R＆B','--locked'],'편집 금지'),(['House','--result','아니오'],'교정 보류'),(['Trap','--result','아니오','--alternate-confirmed'],'겹침'),(['P08-001','--design','--result','미확인'],'교정 보류')]:
    assert needle in subprocess.check_output([sys.executable,'-B','-X','utf8',str(root/'producer.py'),*args]).decode()
print('PASS 40 profiles, 120 names, 80 cases, 160 outcomes, 160 holds, 360 locks, 20 pairs, 8 ambiguous names, metadata + fault isolation')

# 시간·음정과 신호 연산은 합성 숫자 예시만 사용한다. 곡을 재생하거나 생성하지 않는다.
assert 8-10<0 and 65/(2**2)==16.25
assert 60000/120/4/2==62.5 and round(60000/144/4,2)==104.17
assert math.lcm(7,16)==112 and math.lcm(3,16)==48
for width in [0,.25,.5,1]:
    for mid,side in [(0,1),(.5,.25)]:
        left,right=mid+side*width,mid-side*width
        assert (left+right)/2==mid
print('PASS legato, octave, shaker, kick timing, 2 loop periods, 8 mono sums')
if '--sets' in sys.argv:
    import gzip,xml.etree.ElementTree as ET
    for f in Path('D:/Ableton/Projects').rglob('*.als'):
        if 'Backup' in f.parts or f.name not in ['202504_House.als','House_20261227 - Compose 3 FISHER 125.als']:continue
        with gzip.open(f) as stream:tracks=ET.parse(stream).find('.//Tracks')
        for t in tracks:
            a,b=[len(t.findall('.//'+v+'//MidiNoteEvent')) for v in ('ArrangerAutomation','ClipSlotList')]
            if a+b:print(f.name,t.find('Name/EffectiveName').get('Value'),a,b)
