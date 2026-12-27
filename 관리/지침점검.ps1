param([switch]$Record)
$ErrorActionPreference='Stop'
$base=Join-Path $PSScriptRoot '지침기준.json'
$homeDir=Split-Path $PSScriptRoot -Parent
$items=@{}
foreach($root in @($homeDir,'D:\Ableton')){
    $rootDoc=Join-Path $root 'AGENTS.md'
    if(!(Test-Path -LiteralPath $rootDoc -PathType Leaf)){throw "Missing $rootDoc"}
    foreach($doc in Get-ChildItem -LiteralPath $root -Filter AGENTS.md -Recurse -Force -File){
        if($doc.Attributes -band [IO.FileAttributes]::ReparsePoint){throw "Check link $($doc.FullName)"}
        $items[$doc.FullName]=(Get-FileHash -LiteralPath $doc.FullName -Algorithm SHA256).Hash
    }
}
foreach($folder in Get-ChildItem -LiteralPath $homeDir -Directory){
    if($folder.Name -notin @('관리','NVIDIA Corporation')){$items[$folder.FullName]='folder'}
}
$prior=@{}
if(Test-Path -LiteralPath $base){
    $data=Get-Content -LiteralPath $base -Raw -Encoding UTF8|ConvertFrom-Json
    foreach($p in $data.PSObject.Properties){$prior[$p.Name]=$p.Value}
}
$delta=@(foreach($key in ($items.Keys+$prior.Keys|Sort-Object -Unique)){
    if(!$items.ContainsKey($key)){"삭제 또는 이동 | $key"}
    elseif(!$prior.ContainsKey($key)){"신규 | $key"}
    elseif($items[$key] -ne $prior[$key]){"내용 변경 | $key"}
})
if(!$delta.Count){'지침 변경 없음';return}
$delta
if(!$Record){'관리 지침에 따라 의미와 링크를 대조하세요. 기존 기준을 유지합니다.';return}
$tmp=Join-Path $PSScriptRoot ([guid]::NewGuid().ToString()+'.tmp')
[IO.File]::WriteAllText($tmp,($items|ConvertTo-Json),[Text.UTF8Encoding]::new($true))
if([IO.File]::Exists($base)){[IO.File]::Replace($tmp,$base,($base+'.previous'))}else{[IO.File]::Move($tmp,$base)}
'점검 기준 갱신 완료'