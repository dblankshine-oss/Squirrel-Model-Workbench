@echo off
setlocal
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$port = 8795; if (Test-Path 'config.json') { try { $c = Get-Content 'config.json' -Raw | ConvertFrom-Json; if ($c.ui_port) { $port = [int]$c.ui_port } } catch {} };" ^
  "try { Invoke-RestMethod -Method Post -Uri ('http://127.0.0.1:' + $port + '/shutdown') -ContentType 'application/json' -Body '{}' | Out-Null; Write-Host ('Squirrel Model Workbench on port ' + $port + ' shut down cleanly.') } catch { Write-Host ('Workbench is not running on 127.0.0.1:' + $port + '.') }"
