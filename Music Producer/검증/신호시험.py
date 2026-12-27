"""로컬 WAV의 일부를 메모리에서 변형하고 수치만 보관한다."""
from pathlib import Path
import array, math, random, wave, hashlib

base=Path('D:/Ableton/AI Sample Lab/Bench')
rows=['# WAV 수치 검증', '',f'입력 {base} · 각 파일 첫 2초 이내 최대 진폭 부근 40ms · 44.1kHz 16비트 스테레오 좌측 사용. 원본 해시 앞 12자리로 식별한다.',
      '', '| 파일 | SHA256 | 시작 샘플 | 인위적 절단 전후 경계 차이 (PCM) | 모노 정상 / 역상 | 검출 지연 (샘플) |','|---|---|---|---|---|---|']
def power(x):
    return sum(i*i for i in x)
def mono_loss(l,r):
    return power([(a+b)/2 for a,b in zip(l,r)]) < .1*power(l)
def lag(x,y):
    return min(range(65),key=lambda d:sum((v-y[i+d])**2 for i,v in enumerate(x)))
rng=random.Random(727)
for stem in ['Bass','Kick','Hats','Snare_Clap','Vocals','Drums']:
    for k in [0,1]:
        f=base/f'{stem}{k}.wav'
        digest=hashlib.sha256(f.read_bytes()).hexdigest()
        with wave.open(str(f)) as w:
            assert (w.getframerate(),w.getsampwidth(),w.getnchannels())==(44100,2,2)
            data=array.array('h',w.readframes(88200))[::2]
        end=max(range(1764,len(data)),key=lambda i:abs(data[i]))
        start=end-1763
        x=list(data[start:end+1])
        assert abs(x[-1])>0
        fade=x.copy()
        for i in range(132):
            fade[-1-i]=round(x[-1-i]*i/131)
        assert fade[:-132]==x[:-132] and fade[-1]==0
        stereo=[(False,x),(True,[-i for i in x])]
        rng.shuffle(stereo)
        assert all(mono_loss(x,r)==truth for truth,r in stereo)
        delta=rng.randint(1,64)
        found=lag(x,[0]*delta+x+[0]*(64-delta))
        assert found==delta and lag(x,x+[0]*64)==0
        assert hashlib.sha256(f.read_bytes()).hexdigest()==digest
        rows.append(f'| {f.name} | {digest[:12]} | {start} | {abs(x[-1])} → {abs(fade[-1])} | 정상 / 상쇄 | {found} |')
print('PASS 12 WAV, 12 fades, 24 polarity, 24 lag, 12 unchanged')
Path(__file__).with_name('WAV-결과.md').write_text('\n'.join(rows)+'\n',encoding='utf8')
