# 設定每天早上 07:30 自動抓取新聞＋Edge-TTS 合成 MP3＋產出早報摘要
$TaskName = "AI-TW-News-Radio-Daily"
$ScriptPath = "C:\Users\User\.gemini\antigravity\scratch\ai-tw-news-radio\daily_update.py"
$WorkDir = "C:\Users\User\.gemini\antigravity\scratch\ai-tw-news-radio"
$PythonW = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
if (-not $PythonW) {
    $PythonW = (Get-Command python.exe).Source
}

$Action = New-ScheduledTaskAction -Execute $PythonW -Argument "`"$ScriptPath`"" -WorkingDirectory $WorkDir
$Trigger = New-ScheduledTaskTrigger -Daily -At "07:30"
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Description "每天早上 07:30 自動更新 AI 與台灣重點新聞、產生早報摘要與 Edge-TTS 主播 MP3" -Force | Out-Null
Get-ScheduledTask -TaskName $TaskName | Select-Object TaskName, State
