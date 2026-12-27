"""두 결과를 같은 규칙으로 검사하고 순서를 섞어 봉인한다. 봉인.py P결과 Q결과"""
import base64,hashlib,json,secrets,sys
from pathlib import Path
here=Path(__file__).resolve().parent
KIT={36,37,38,39,42,44,45,46,47,48,51}
LIM={'drums':(36,51,20,115),'bass':(28,55,70,110),'chords':(43,84,40,100),'lead':(60,96,40,100)}
def check(d):
    bad=[]
    if set(d)!={str(i) for i in range(1,11)}: return ['주문 번호']
    for i,song in d.items():
        if set(song)!=set(LIM): bad.append((i,'파트')); continue
        for part,notes in song.items():
            lo,hi,vl,vh=LIM[part]; last={}; ends=[]
            for p,s,l,v in sorted(notes,key=lambda n:(n[1],n[0])):
                if not(isinstance(p,int) and lo<=p<=hi and 0<=s<32 and l>=.05 and s+l<=32.0001 and vl<=v<=vh): bad.append((i,part,'범위',p,s,l,v))
                if part=='drums' and (p not in KIT or (p==36)!=(100<=v and p==36) or (p!=36 and v>110)): bad.append((i,part,'킷',p,s,v))
                k=0 if part=='bass' else p
                if last.get(k,-1)>s+1e-4: bad.append((i,part,'겹침',p,s))
                last[k]=max(last.get(k,-1),s+l)
                ends=[e for e in ends if e>s+1e-4]+[s+l]
                if part=='chords' and len(ends)>6: bad.append((i,part,'성부 수',s))
        if not song['drums'] or not song['bass']: bad.append((i,'빈 파트'))
        if i=='5' and song['lead']: bad.append((i,'리드 금지'))
        if i=='10' and not song['lead']: bad.append((i,'리드 필수'))
    return bad
if __name__=='__main__':
    arms=[json.loads(Path(p).read_text(encoding='utf-8')) for p in sys.argv[1:3]]
    for n,a in zip('PQ',arms):
        b=check(a); print(n,'규격 위반',len(b),b[:8])
        if b: sys.exit(1)
    out=here/'비교곡.json'; seal=here/'봉인.txt'
    if out.exists() or seal.exists(): sys.exit('이미 봉인됨. 덮어쓰지 않는다.')
    key={}; songs={}
    for i in range(1,11):
        first=secrets.randbelow(2); key[str(i)]='PQ'[first]   # 1번 자리에 놓인 쪽
        for slot,arm in ((1,first),(2,1-first)): songs[f'{i:02}-{slot}']=arms[arm][str(i)]
    text=json.dumps({'1번 자리':key,'P':'프로필 있음','Q':'프로필 없음','salt':secrets.token_hex(16)},ensure_ascii=False)
    out.write_text(json.dumps(songs),encoding='utf-8'); seal.write_text(base64.b64encode(text.encode()).decode(),encoding='ascii')
    print('봉인 SHA256',hashlib.sha256(text.encode()).hexdigest()); print('비교곡 SHA256',hashlib.sha256(out.read_bytes()).hexdigest())
