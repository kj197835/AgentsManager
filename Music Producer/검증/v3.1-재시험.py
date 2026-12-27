"""python -B -X utf8 검증/v3.1-재시험.py  # 읽기 전용. 기존 재시험.py는 v2 격리본 전용이다."""
from pathlib import Path
import sys, re
root=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(root))
import producer as p
changed={'House','Organic House','Hard Techno','Breaks','Ambient','Drill','Latin Electronic','Brazilian Funk'}
def table(name,head):
    rows=[[c.strip() for c in s.strip('|').split('|')] for s in (root/'검증/v2'/name).read_text(encoding='utf-8-sig').splitlines() if s.startswith('| ') and not s.startswith(head)]
    return {r[0]:r[1:] for r in rows}
diag,cards=table('진단.md','| 장르 |'),table('장르별 프로듀서.md','| 담당 |')
assert not p.errors and len(p.valid)==40, p.errors
for g in p.valid:
    d=p.profiles[g]
    same=diag[g]==p.diagnoses[g] and tuple(cards[g])==p.cards[g]
    assert same!=(g in changed) and d['버전']==('3.1' if g in changed else '3.0'), g
    scope,case,causes,probe,yes,no,goal=p.diagnoses[g]
    assert yes!=no and probe.endswith('가') and causes.count(' / ')==1, g
    for flag,take,avoid in [('예',yes,no),('아니오',no,yes),('미확인','교정 보류',yes)]:
        s=p.consult(g,flag)
        assert take in s and avoid not in s and goal in s and '원복' in s, g
    locked=p.consult(g,'전체',True)
    assert all(x not in locked for x in (yes,no,p.cards[g][0],d['전개 전략'])), g
    if g in changed:
        text=(p.base/g/(d['ID']+'.md')).read_text(encoding='utf-8')
        old=(root/'검증/v3.0'/(d['ID']+'.txt')).read_text(encoding='utf-8')
        assert '- 버전 = 3.0' in old and f"- 장르 = {g}\n" in old
        assert all(h in text for h in ('## 작곡 설계','## 보조 진단','## 근거와 한계','미검증')) and len(re.findall(r'\]\(https://',text))>=2, g
        assert 'BPM' in text and '구간 시작안' in d, g
index=(p.base/'전체명단.md').read_text(encoding='utf-8')
for g,d in p.profiles.items():
    assert f"| {d['검토 항목']} |" in index, g
for (a,b),(brief,trial) in p.mixes.items():
    assert trial in p.mixed(a,b) and trial not in p.mixed(a,b,True) and '적용 보류' in p.mixed(b,a)
print('PASS 40개 조회, 32개 유지, 8개 v3.1, 편집 금지 40, 복합 20')
