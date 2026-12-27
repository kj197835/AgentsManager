from pathlib import Path
import random,sys,csv,datetime,calendar,secrets,hashlib,json
root=Path(__file__).resolve().parent
base=root/'Persona Categories'
genres=[line.split('|') for line in (root/'genres.txt').read_text(encoding='utf-8-sig').splitlines()]
keys='ID 장르 한글 연령 성별 인종·민족배경 환경 장비 우선순위 보조관점 이탈요인 재청취조건 발견경로 청취습관 팬경력 생성일 검토예정'.split()
def months(d,n):
 y,m=divmod(d.year*12+d.month-1+n,12)
 return d.replace(year=y,month=m+1,day=min(d.day,calendar.monthrange(y,m+1)[1]))
today=datetime.date.today()
import model
def datafile(x):return base/x[1]/(x[0]+'.md')
def fields(p):
 return dict(l[2:].split(' = ',1) for l in p.read_text(encoding='utf-8-sig').splitlines() if l.startswith('- ') and ' = ' in l)
def full(rows):
 return [fields(datafile(x)) for x in rows]
def audit(profiles):
 for d in profiles:
  assert len(d)==len(profiles[0]) and all(d.values())
  assert sum(int(d[k]) for k in model.axes)==100 and min(int(d[k]) for k in model.axes)>0
  assert d['환경']!=d['비교환경'] and model.adjust(d)!=model.adjust(d,d['비교환경'])
  assert all(1<=int(d[k])<=5 for k in '개방성 성실성 외향성 우호성 정서민감성 피로 고역민감'.split())
  assert int(d['훈련연수'])<=int(d['연령'])-7
  assert model.adjust(d)==model.adjust({**d,'인종·민족배경':'다른 배경','성별':'다른 성별','연령':'50'})
 print('profiles,fields,unique basic weights',len(profiles),len(profiles[0]),len(set(tuple(d[k] for k in model.axes) for d in profiles)))
def export(rows):
 profiles=full(rows);audit(profiles)
 with (base/'Profiles.csv').open('w',encoding='utf-8-sig',newline='') as out:
  w=csv.DictWriter(out,fieldnames=list(profiles[0]));w.writeheader();w.writerows(profiles)
 cols='ID 한글 환경 동기 목표 접근요구 유행경로 비교환경'.split()+model.axes+['피로','주의집중','동행','시작기분']
 with (base/'Panel.tsv').open('w',encoding='utf8',newline='') as out:
  w=csv.writer(out,delimiter='\t',lineterminator='\n');w.writerow(cols)
  for d in profiles:w.writerow([d[k] for k in cols])
def read():
 rows=[]
 for name,ko,_ in genres:
  files=sorted((base/name).glob('*.md'))
  assert len(files)==100,name
  for p in files:
   data=dict(l[2:].split(' = ',1) for l in p.read_text(encoding='utf-8-sig').splitlines() if l.startswith('- ') and ' = ' in l)
   row=[data[k] for k in keys]
   assert all(row) and row[:3]==[p.stem,name,ko]
   rows.append(row)
 assert len(set(x[0] for x in rows))==len(rows)==len(set(tuple(x[1:]) for x in rows))
 return rows
def index(rows):
 with (base/'Roster.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f)
  w.writerow(keys)
  w.writerows(rows)
 with (base/'전체명단.md').open('w',encoding='utf8') as f:
  f.write('# 가상 청중 명단 · '+str(len(rows))+'명\n\n|ID|장르|나이|성별|환경|우선순위|재청취 조건|동기|비교환경|\n|---|---|---|---|---|---|---|---|---|\n')
  from urllib.parse import quote
  for x in rows:
   d=fields(datafile(x))
   f.write(f'|[{x[0]}]({quote(x[1])}/{x[0]}.md)|'+'|'.join(x[i] for i in [2,3,4,6,8,11])+f"|{d['동기']}|{d['비교환경']}|\n")
def stamp(rows):
 return hashlib.sha256(json.dumps(full(rows),ensure_ascii=False).encode()).hexdigest()[:16]
def draw(rows,target,seed):
 t=next((n for n,k,_ in genres if target.casefold() in [n.casefold(),k.casefold(),k.casefold().replace(' ','')]),None)
 if not t:raise ValueError('장르 확인: '+target)
 r=random.Random(seed)
 return r.sample([x for x in rows if x[1]==t],50)+r.sample([x for x in rows if x[1]!=t],50)
def size():
 total=sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
 print('Crowd',total,'bytes', '100 MB 초과' if total>100000000 else '')
 return total
if __name__=='__main__':
 cmd=sys.argv[1] if len(sys.argv)>1 else 'check'
 if cmd not in ('init','index','draw','check'):sys.exit('명령 확인: check, draw 장르 [seed], index')
 if cmd=='draw' and len(sys.argv)<3:sys.exit('사용법: crowd.py draw "Tech House" [seed]')
 if cmd=='init':sys.exit('Use model.doc for new profiles')
 rows=read()
 if cmd=='index': export(rows);index(rows)
 if cmd=='draw':
  seed=int(sys.argv[3]) if len(sys.argv)>3 else secrets.randbits(48)
  try:group=draw(rows,{'테크노하우스':'Tech House','테크노 하우스':'Tech House'}.get(sys.argv[2],sys.argv[2]),seed)
  except ValueError as e:sys.exit(str(e)+'\n등록 장르: '+', '.join(n for n,_,_ in genres))
  print('seed',seed)
  print('명단 Crowd 2.0',len(rows),'명 지문',stamp(rows))
  print('환경별 인원 주/타',' · '.join(f'{e} {sum(x[6]==e for x in group[:50])}/{sum(x[6]==e for x in group[50:])}' for e in model.scenes))
  print('그룹',' | '.join(keys))
  for i,x in enumerate(group):print('주' if i<50 else '타',' | '.join(x))
 if cmd=='check':
  audit(full(rows))
  for n,k,_ in genres:
   s=draw(rows,n,42)
   assert len(set(x[0] for x in s))==100 and sum(x[1]==n for x in s)==50
  print(len(rows),'validated',len(genres),'draws')
 print('review due',sum(x[-1]<=str(today) for x in rows))
 for p in (root/'records').rglob('*.md'):
  try: d=datetime.date.fromisoformat(p.name[:10])
  except ValueError:
   print('날짜 확인',p);continue
  if months(d,12)<=today:print('expired',p)
 size()
