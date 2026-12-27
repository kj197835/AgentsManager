"""비교곡을 새로 연 빈 Live 세트에 넣는다. 저장한 적 있거나 클립·장치가 있는 세트는 거부한다.
D:/Ableton/AI Sample Lab/.ableton-mcp/Scripts/python.exe -B -X utf8 적재.py [--check]"""
import asyncio,json,sys
from pathlib import Path
here=Path(__file__).resolve().parent
PARTS=[('drums','드럼','query:Drums#FileId_40981'),('bass','베이스','query:Sounds#Bass:FileId_40739'),
       ('chords','화음','query:Sounds#Piano%20&%20Keys:FileId_40410'),('lead','리드','query:Sounds#Synth%20Keys:FileId_40232')]
class Stop(Exception): pass

async def guard(call):
    info=await call('get_session_info',{})
    name=(info.get('name') or '').strip()
    if name and not name.lower().startswith('untitled'): raise Stop(f'저장된 세트가 열려 있어 중단: {name}')
    if info['is_playing']: raise Stop('재생 중이라 중단')
    ov=await call('get_tracks_overview',{'params':{'limit':128}})
    if ov['truncated'] or any(t['clips'] or t['devices'] for t in ov['tracks']): raise Stop('빈 세트가 아니라 중단')
    for t in ov['tracks']:
        if (await call('get_arrangement_clips',{'track_index':t['track_index']}))['clip_count']: raise Stop('편곡 클립이 있어 중단')
    return ov['track_count']

async def load(call,songs):
    base=await guard(call); order=sorted(songs)
    await call('set_tempo',{'tempo':124})
    st=await call('get_structure',{'params':{'limit':128}})
    for _ in range(max(0,len(order)-len(st['scenes']))): await call('edit_structure',{'params':{'action':'create_scene'}})
    scenes=(await call('get_structure',{'params':{'limit':128}}))['scenes']
    for i,n in enumerate(order):
        await call('edit_structure',{'params':{'action':'rename_scene','scene_index':i,'scene_id':scenes[i]['target_id'],'name':n}})
    for k,(part,label,uri) in enumerate(PARTS):
        t=base+k
        await call('create_midi_track',{'index':-1}); await call('set_track_name',{'track_index':t,'name':label})
        await call('load_instrument_or_effect',{'track_index':t,'uri':uri})
        for i,n in enumerate(order):
            notes=[dict(pitch=p,start_time=s,duration=l,velocity=v) for p,s,l,v in songs[n][part]]
            await call('create_clip',{'track_index':t,'clip_index':i,'length':32.0})   # 빈 리드도 넣어 앞 장면의 소리를 끊는다
            if notes: await call('add_notes_to_clip',{'track_index':t,'clip_index':i,'notes':notes})
            await call('set_clip_name',{'track_index':t,'clip_index':i,'name':n})
    ov=await call('get_tracks_overview',{'params':{'limit':128}}); mine=ov['tracks'][base:base+4]
    if [x['name'] for x in mine]!=[p[1] for p in PARTS] or any(x['devices']<1 or x['clips']!=len(order) for x in mine): raise Stop(f'적재 확인 실패 {mine}')
    for k,(part,_,_) in enumerate(PARTS):
        for i,n in enumerate(order):
            got=await call('get_clip_notes',{'track_index':base+k,'clip_index':i})
            c=got.get('note_count',len(got.get('notes',[])))
            if c!=len(songs[n][part]): raise Stop(f'노트 수 불일치 {n} {part} {c}')
    return f'적재 완료. 장면 {len(order)}개, 트랙 4개, 노트 수 일치'

async def main():
    from mcp import ClientSession,StdioServerParameters
    from mcp.client.stdio import stdio_client
    c=json.load(open('D:/Ableton/.mcp.json',encoding='utf-8'))['mcpServers']['ableton']
    async with stdio_client(StdioServerParameters(command=c['command'],args=c['args'],env=c['env'])) as (r,w), ClientSession(r,w) as s:
        await s.initialize()
        async def call(n,a):
            x=await s.call_tool(n,a); t=x.content[0].text
            if x.isError or t.lower().startswith('error'): raise Stop(f'{n} 실패: {t[:300]}')
            try: d=json.loads(t)
            except ValueError: return {'text':t}
            if isinstance(d,dict) and d.get('error'): raise Stop(f'{n} 실패: {t[:300]}')
            return d
        try:
            if '--check' in sys.argv: print('빈 세트 확인. 기존 트랙',await guard(call))
            else: print(await load(call,json.loads((here/'비교곡.json').read_text(encoding='utf-8'))))
        except Stop as e: print(e); return 1
    return 0
if __name__=='__main__': sys.exit(asyncio.run(asyncio.wait_for(main(),280)))
