"""Context scoring and human comparison. Inputs are supplied ratings, never audio."""
from crowd import *
from statistics import mean
from collections import defaultdict
from math import isfinite
axes=model.axes
def score(d,ratings,**context):
 if len(ratings)!=6 or any(not 1<=x<=5 for x in ratings):raise ValueError('여섯 축 모두 1~5 필요')
 w=model.adjust(d,**context)
 return round(sum((v-1)*p for p,v in zip(w,ratings))/4,2),w
def calibrate(rows):
 samples=defaultdict(list);seen=set();folds={}
 for r in rows:
  if len(r)!=8:raise ValueError('8열 필요')
  track,version,group,env,split,n,sim,human=r
  if not track or not version or group not in ['주','타'] or env not in model.scenes or split not in ['개발','검증']:raise ValueError(r)
  key=(track,version,group,env)
  if key in seen or folds.setdefault(track,split)!=split:raise ValueError('중복 또는 같은 곡의 분할 누출')
  seen.add(key)
  if int(n)<1:raise ValueError('응답수 확인')
  p,h=float(sim),float(human)
  if not (0<=p<=100 and 0<=h<=100):raise ValueError('0~100')
  samples[split,track].append((p,h,int(n)))
 train=[v for (s,t),v in samples.items() if s=='개발']
 test=[v for (s,t),v in samples.items() if s=='검증']
 if not train or not test:raise ValueError('서로 다른 개발곡과 검증곡 필요')
 bias=mean(mean(h-p for p,h,n in v) for v in train)
 def mae(b):return mean(mean(abs(h-min(100,max(0,p+b))) for p,h,n in v) for v in test)
 return len(train),len(test),round(bias,3),round(mae(0),3),round(mae(bias),3)
def main():
 import argparse
 p=argparse.ArgumentParser()
 p.add_argument('--id');p.add_argument('--env',choices=list(model.scenes));p.add_argument('--fatigue',type=int,choices=range(1,6))
 p.add_argument('--company',choices=['혼자','친구와 함께','지인과 함께']);p.add_argument('--state',choices=['들뜸','긴장','무기력','차분','호기심'])
 p.add_argument('--repeat',action='store_true');p.add_argument('--ratings',nargs=6,type=float)
 p.add_argument('--compare',type=Path);p.add_argument('--test',action='store_true')
 args=p.parse_args()
 if args.compare:
  with args.compare.open(encoding='utf-8-sig',newline='') as f:
   reader=csv.reader(f)
   if next(reader)!=['곡코드','버전','그룹','환경','분할','응답수','가상평균','실제평균']:raise ValueError('헤더 확인')
   print('개발곡 검증곡 보정후보 검증MAE전 검증MAE후',calibrate(reader))
  return
 with (base/'Profiles.csv').open(encoding='utf-8-sig',newline='') as f:
  d=next((x for x in csv.DictReader(f) if x['ID']==(args.id or 'C13-001')),None)
 if not d:raise ValueError('ID 확인')
 if args.test:
  for v in [1,3,5]:assert score(d,[v]*6)[0]==25*(v-1)
  assert calibrate([['A','v','주','집','개발',10,50,60],['B','v','주','집','검증',10,50,58]])==(1,1,10,8,2)
  try:calibrate([['A','v','주','집','개발',10,50,60],['A','w','타','집','검증',10,50,58]])
  except ValueError:pass
  else:raise AssertionError
  print('synthetic tests passed');return
 if not args.id:p.error('--id 필요')
 ctx=dict(env=args.env,fatigue=args.fatigue,company=args.company,state=args.state,repeat=args.repeat)
 def shown(v,k):return str(v) if v else d[k]+'(시작값)'
 print(d['ID'],d['장르'],'|',d['목표'],'|',d['접근요구'])
 print('회차 조건','환경',shown(args.env,'환경'),'· 피로',shown(args.fatigue,'피로'),'· 동행',shown(args.company,'동행'),'· 기분',shown(args.state,'시작기분'),'·','재청취' if args.repeat else '첫 청취')
 print('기본 가중치',{k:int(d[k]) for k in axes})
 print('회차 가중치',dict(zip(axes,model.adjust(d,**ctx))))
 if args.ratings:
  total=score(d,args.ratings,**ctx)[0];base_total=round(sum((v-1)*int(d[k]) for v,k in zip(args.ratings,axes))/4,2)
  print('가상 적합도 /100 회차',total,'· 기본 가중치 비교',base_total)
if __name__=='__main__':main()
