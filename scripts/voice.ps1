param([ValidateSet('short','long','v51')][string]$Edition='long')
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
New-Item -ItemType Directory -Force "build/$Edition" | Out-Null
if (Get-ChildItem "build/$Edition" -Filter '*.wav' | Where-Object Name -Match '^\d+\.wav$') { throw 'Back up and move existing numbered WAV files first.' }
$v=New-Object -ComObject SAPI.SpVoice
$token=New-Object -ComObject SAPI.SpObjectToken; $token.SetId("HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices\Tokens\MSTTS_V110_jaJP_SayakaM"); $v.Voice=$token
$v.Voice.GetDescription()
$i=0
if($Edition -eq 'v51'){
$v.Rate=3
$lines=(Import-Csv assets/score.tsv -Delimiter "`t" -Encoding UTF8).reading
}else{$lines=Get-Content -Encoding UTF8 "assets/$Edition.txt"}
foreach($line in $lines){
$s=[Security.SecurityElement]::Escape($line)
$f=New-Object -ComObject SAPI.SpFileStream
$f.Open("$pwd\build\$Edition\$i.wav",3,$false)
try {
$v.AudioOutputStream=$f
$v.Speak("<pitch absmiddle='2'>$s</pitch>",8)
} finally { $f.Close() }
$i++
}
