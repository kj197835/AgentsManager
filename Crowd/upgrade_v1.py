import zipfile,os
from crowd import *
archive=root/'reviews'/'v1-20261226.zip'
if archive.exists():raise SystemExit('기존 전환 백업이 있어 재실행을 중단합니다.')
rows=read()
assert len(rows)==4000
files=[datafile(x) for x in rows]+[root/'crowd.py',root/'build.mjs',root/'AGENTS.md',*base.glob('*.csv'),*base.glob('*.xlsx'),base/'전체명단.md']
with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
 for f in files:z.write(f,f.relative_to(root))
with zipfile.ZipFile(archive) as z:assert z.testzip() is None
for x in rows:
 p=datafile(x);t=p.with_suffix('.new');t.write_text(model.doc(x,keys),encoding='utf8');t.replace(p)
assert rows==read()
export(rows);index(rows)

size()
