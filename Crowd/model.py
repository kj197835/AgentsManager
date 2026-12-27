"""Crowd 2.0 – simulated preferences, not psychometric scores."""
import random,math,csv,statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parent
axes='그루브 기억성 전개 감정 음향 새로움'.split()
scenes={
'집':('퇴근·일과 후 쉬기','작은 음량에서 중심이 남는가','대화보다 작은 음량','감정'),
'헤드폰':('혼자 세부 듣기','좌우 이동이나 치찰음이 피곤한가','외부 소리 차단','음향'),
'공연장':('현장 반응 나누기','잔향 속 전환이 들리는가','주변 함성','감정'),
'클럽':('플로어에서 춤추기','저역이 다음 박을 덮는가','강한 서브와 군중','그루브'),
'카페':('대화나 독서 이어가기','작은 스피커에도 주제가 남는가','대화와 식기 소리','음향'),
'차량':('이동 중 흐름 유지','노면 소음에도 리듬이 남는가','도로 소음','전개'),
'대중교통':('짧은 이동 구간 채우기','안내 방송 뒤에도 주제를 찾는가','안내음과 끊김','기억성'),
'운동':('동작의 페이스 유지','전환에서 동작이 멈추는가','호흡과 발소리','그루브'),
'야외':('산책 중 기분 전환','작은 스피커에서 형태가 남는가','바람과 주변음','기억성'),
'작업실':('다른 재생계와 비교','악기 앞뒤가 구별되는가','반복으로 인한 피로','음향')}
motives=[
('활력','무기력한 흐름에서 벗어나기','자연스럽게 몸이 박자를 탄다','급격한 에너지 하락','그루브'),
('회복','긴장 풀기','끝까지 편하게 듣는다','불쑥 튀는 고역','음향'),
('집중','다른 활동의 흐름 지키기','하던 일을 멈추지 않는다','불규칙한 음량 도약','전개'),
('감정 탐색','내 기분에 맞는 정서 찾기','끝나고 특정 장면이 떠오른다','정서와 어긋나는 전환','감정'),
('교류','같이 즐길 순간 찾기','친구와 같은 부분을 알아본다','공유할 단서 부족','기억성'),
('발견','낯선 소리 발견하기','다시 확인할 디테일이 남는다','뻔한 전개','새로움')]
def scale(x):return min(5,max(1,round(x)))
def normalize(v):
 a=[100*i/sum(v) for i in v]; b=list(map(int,a))
 for i in sorted(range(len(a)),key=lambda j:a[j]-b[j],reverse=True)[:100-sum(b)]:b[i]+=1
 return b
def profile(x):
 uid,name,ko,age,gender,eth,env,device,a,b,dis,rep,source,habit,years,created,due=x
 r=random.Random('crowd2.0/'+uid)
 pick=lambda s:r.choice(s.split('/'))
 num=r.randint
 near=lambda x:scale(r.gauss(x,1.05))
 op,co,ex,ag,ne=[near(3) for _ in range(5)]
 seek=near((op+3)/2);social=near((ex+3)/2);emotion=near(3);mood=near(3);move=near(3)
 sensory=near(3); tolerance=near(6-sensory); novel=near(seek)
 work,pattern=pick('사무·기획:평일 낮 근무/제작·디자인:마감 집중형/교육·연구:준비와 수업 교차/서비스:교대 근무/자영업:탄력 근무/돌봄:짧은 휴식 반복/학업:수업 사이 이동/프리랜서:비정기 일정/휴식기:자율 일정').split(':')
 city,culture=pick('한국 서울:온라인 팬 커뮤니티/한국 부산:지역 공연/일본 도쿄:음반점/영국 런던:클럽 라디오/미국 시카고:로컬 DJ/브라질 상파울루:댄스 모임/독일 베를린:독립 공연장/남아공 요하네스버그:지역 파티/인도 뭄바이:영화와 공연/캐나다 토론토:다언어 플레이리스트/호주 멜버른:페스티벌/멕시코 멕시코시티:친구 모임').split(':')
 culture=pick('온라인 팬 커뮤니티/지역 공연/음반점/클럽 라디오/로컬 DJ/댄스 모임/독립 공연장/지역 파티/영화와 공연/다언어 플레이리스트/페스티벌/친구 모임')
 budget=pick('무료 위주/한정 지출/정기 구독/공연 우선/소장 우선')
 trade={'무료 위주':'무료 공개 시 청취','한정 지출':'다시 들은 뒤 가격 비교','정기 구독':'구독 라이브러리 우선','공연 우선':'라이브 기대 시 예매 검토','소장 우선':'반복 후 소장판 검토'}[budget]
 inst=pick('없음/없음/없음/건반/기타/타악기/보컬/베이스')
 train=0 if inst=='없음' else num(1,min(25,int(age)-7))
 dj=r.choices(['없음','취미 믹싱','현장 선곡'],[75,18,7])[0]
 active=near(2.3+int(years)/35+seek/7)
 rhythm=near(2.4+train/18+(dj!='없음')*.7);pitch=near(2.6+train/16)
 groove=near(move);memory=near(3);space=near(3);treble=near(sensory)
 access=r.choices(['별도 요구 없음','모노 호환 확인','가사 텍스트 병행','갑작스러운 피크 최소화','보청기 음악 모드 비교','짧게 나눠 듣기'],[54,10,10,10,6,10])[0]
 act,test,noise,focus=scenes[env]
 m=r.choices(motives,[z+3*(o[-1]==focus) for z,o in zip([move,mood,co,emotion,social,seek],motives)])[0]
 motive,goal,success,pain,priority=m
 alt=r.choice([k for k,v in scenes.items() if v[-1]!=focus and k!=env])
 trending=near((social+seek)/2);peer=near(social)
 attention=near(3+(env in ('작업실','헤드폰'))-(env in ('대중교통','카페')))
 repeat=near(6-novel)
 choice='직접 검색' if seek>=4 else pick('추천 순서/지인 선곡/편집 목록/저장 목록')
 companion='혼자' if env=='헤드폰' else ('친구와 함께' if social>=4 else pick('혼자/지인과 함께/혼자'))
 freq=num(max(1,active-1),7)
 state=pick('들뜸/긴장/무기력/차분/호기심')
 fatigue=num(1,5)
 weights=normalize([v+3*(k==priority)+r.random()*2 for k,v in zip(axes,[groove+rhythm/2,memory+social/2,co+attention/2,emotion+mood/2,treble+space/2,novel+seek/2])])
 groups=[
 ('생활과 문화 · 가상 배경',{'활동지역':city,'문화접점':culture,'일상역할':work,'생활리듬':pattern,'음악예산':budget,'소비기준':trade,'언어의존':pick('발음 중심/의미 중심/가사 없이도 충분/번역 참고'),'주당청취일':freq,'회당분':num(2,12)*5}),
 ('성향과 음악 보상 · 1~5',dict(zip('개방성 성실성 외향성 우호성 정서민감성 감각추구 탐색보상 정서유발 기분조절 사회보상 운동보상 몰입성향 음악기억 유행수용 또래영향 반복선호'.split(),[op,co,ex,ag,ne,near((move+op)/2),seek,emotion,mood,social,move,near(active),memory,trending,peer,repeat]))),
 ('청각과 경험',{'악기':inst,'훈련연수':train,'DJ경험':dj,'적극참여':active,'리듬인지':rhythm,'음높이인지':pitch,'저역선호':near(3),'고역민감':treble,'공간민감':space,'자극내성':tolerance,'당김음선호':r.choices(['단순','중간','복합'],[2,4,2])[0],'접근요구':access,'음색탐색':novel,'전환민감':near(attention)}),
 ('목적과 행동',{'동기':motive,'목표':goal,'성공신호':success,'방해요인':pain,'선택방식':choice,'저장결정':'첫인상 후 후보 등록' if '30초' in habit else ('재청취 후 결정' if co>=4 else '목표 충족 시 저장'),'공유결정':'대화에 맞으면 그룹 공유' if social>=4 else pick('가까운 한 명에게만/개인 보관 우선/요청 시 추천'),'구매결정':trade+' · '+pick('음질 확인/예산 확인/대안과 비교'),'스킵점검':'첫 30초와 첫 전환' if '30초' in habit else ('종료 후 다음 곡 선택' if '끝까지' in habit else '첫 전환과 반복 진입'),'재평가기준':'반복 안정성' if repeat>=4 else '두 번째 발견','유행경로':'초기 탐색' if trending>=4 else ('장기 검증' if trending<=2 else '주변 반응 확인'),'감정단서':pick('음색 대비/가사 의미/리듬 긴장/화성 변화/공간의 확장/익숙한 기억')}),
 ('기본 상황 · 회차별 변경 가능',{'활동':act,'소음조건':noise,'확인질문':test,'동행':companion,'시작기분':state,'피로':fatigue,'주의집중':attention,'비교환경':alt,'비교질문':scenes[alt][1],'초회관찰':a,'반복관찰':b}),
 ('기본 가중치 · 합계 100',dict(zip(axes,weights)))]
 return groups
def flatten(groups):return {k:str(v) for _,d in groups for k,v in d.items()}
def adjust(d,env=None,fatigue=None,company=None,state=None,repeat=False):
 env=env or d['환경'];focus=scenes[env][-1]
 fatigue=int(fatigue or d['피로']);company=company or d['동행']; state=state or d['시작기분']
 if not 1<=fatigue<=5:raise ValueError('피로 1~5')
 w={k:int(d[k]) for k in axes}
 w[focus]+=8
 w['음향']+=max(0,fatigue-3)*int(d['고역민감'])
 if company!='혼자':w['기억성']+=int(d['사회보상'])
 w[{'긴장':'음향','들뜸':'그루브','무기력':'감정','차분':'전개','호기심':'새로움'}[state]]+=3
 if repeat:w['전개']+=int(d['반복선호']);w['새로움']+=int(d['음색탐색'])
 return normalize(list(w.values()))
def doc(x,keys):
 groups=profile(x);d=dict(zip(keys,x));d.update(flatten(groups))
 s=f"# {x[0]} · {x[2]} 팬 | Crowd 2.0\n\n가상 청중 · 설계 가설 · 검사 결과 아님 · [근거와 한계](../../Research.md)\n\n"
 s+=f"**{d['목표']}** — {d['성공신호']}. {d['환경']}에서 ‘{x[8]}’에 주목한다. {d['확인질문']}\n\n"
 for title,data in [('기본 정보',dict(zip(keys,x)))]+groups:
  s+='## '+title+'\n\n'+''.join(f'- {k} = {v}\n' for k,v in data.items())+'\n'
 s+='## 비교 청취 계획\n\n'
 s+=f"첫 청취는 {d['발견경로']} 유입을 가정한다. ‘{d['이탈요인']}’ 발생 여부와 위치를 먼저 기록한다. 다시 들을 때는 ‘{x[9]}’와 ‘{x[11]}’에 대한 반응을 따로 본다.\n\n"
 s+=f"비교 장소는 {d['비교환경']}. {d['비교질문']} 나머지 조건을 유지해 장소 차이만 살핀다.\n\n"
 s+='|상황|'+'|'.join(axes)+'|\n|---|---|---|---|---|---|---|\n'
 for env in [d['환경'],d['비교환경']]:s+='|'+env+'|'+'|'.join(map(str,adjust(d,env)))+'|\n'
 return s

