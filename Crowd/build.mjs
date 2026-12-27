import fs from 'node:fs/promises'
import {Workbook,SpreadsheetFile,FileBlob} from '@oai/artifact-tool'
const dir='D:/Agents/Crowd/Persona Categories/'
const [header,...rows]=(await fs.readFile(dir+'Roster.csv','utf8')).trim().split(/\r?\n/).map(l=>l.split(','))
for(const r of rows){if(r.length!==17)throw Error('CSV');r[3]=+r[3];r[14]=+r[14]}
header[14]='팬 경력(년)'
const w=Workbook.create()
const genres=[...new Set(rows.map(r=>r[1]))]
const summary=genres.map(n=>{let p=rows.filter(r=>r[1]===n);return [n,p[0][2],p.length,p[0][15],p.map(x=>x[16]).sort()[0],[...new Set(p.map(x=>x[8]))].join('  ·  ')]})
function make(name,data,widths,table){
 let s=w.worksheets.add(name)
 const a=s.getRangeByIndexes(0,0,data.length,widths.length)
 a.values=data
 const t=s.tables.add(a,true,table)
 t.style='TableStyleMedium2'
 a.format.rowHeight=20
 widths.forEach((v,i)=>s.getRangeByIndexes(0,i,data.length,1).format.columnWidth=v)
 s.getRangeByIndexes(0,0,1,widths.length).format={fill:'#123751',font:{bold:true,color:'#FFFFFF'},rowHeight:26}
 s.freezePanes.freezeRows(1)
}
make('장르별 안내',[['폴더명','장르','인원','최초 생성','다음 검토','주요 청취 관점'],...summary],[30,29,12,18,18,76],'Genres')
make('가상 청중',[header,...rows],[16,30,28,11,20,23,16,26,32,32,36,41,21,32,16,17,17],'Listeners')
const all=(await fs.readFile(dir+'Profiles.csv','utf8')).trim().split(/\r?\n/).map(l=>l.split(','))
const extra=[]
const groups=[["판단 기준",[0,2,6,56,57,53,66,75,79,80,81,82,83,84,73,74,71,72]],["생활과 성향",[0,2,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41]],["음악 경험",[0,2,42,43,44,45,46,47,48,49,50,51,52,53,54,55]],["청취 과정",[0,2,56,57,58,59,60,61,62,63,64,65,66,67,68,69,70,71,72,73,74,75,76,77,78]]]
for (const [i,[title,indices]] of groups.entries()){
 const matrix=all.map((r,k)=>{if(r.length!==85) throw Error('profile columns');return indices.map(j=>k&&/^\d+$/.test(r[j])?Number(r[j]):r[j])})
 const widths=indices.map((_,j)=>Math.max(16,...matrix.map(r=>String(r[j]).length*2+5)))
 make(title,matrix,widths,'Crowd'+i)
 extra.push([title,'A2:'+['R','AA','P','Y'][i]+matrix.length,matrix.slice(1)])
}
w.recalculate()
await fs.mkdir('outputs/01a2b188',{recursive:true})
const file='outputs/01a2b188/Crowd.xlsx'
await (await SpreadsheetFile.exportXlsx(w)).save(file)
const check=await SpreadsheetFile.importXlsx(await FileBlob.load(file))
for(const [name,range,expected] of [['장르별 안내','A2:F41',summary],['가상 청중','A2:Q4001',rows],...extra]){
let actual=check.worksheets.getItem(name).getRange(range).values
if(JSON.stringify(actual)!==JSON.stringify(expected))throw Error(name)
console.log(name,actual.length)
}
await fs.copyFile(file,dir+'Crowd.xlsx')
