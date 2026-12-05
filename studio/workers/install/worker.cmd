@echo off
rem Studio worker installer. Made by the controller for one join token (one PC, valid 24 hours).
rem Double-click it on the new PC. It installs the agent per user and starts it; see worker.ps1 for the steps.
title Studio worker installer
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor 3072; try { $s=(Invoke-WebRequest -UseBasicParsing '__SERVER__/install/worker.ps1').Content; & ([scriptblock]::Create($s)) -Server '__SERVER__' -Join '__JOIN__' -Name '__NAME__' } catch { Write-Host ('[studio] FAILED: ' + $_) -ForegroundColor Red; Write-Host '[studio] Controller tried: __SERVER__'; Write-Host '[studio] Check: 1) controller running (python -m studio serve)  2) open __SERVER__/api/health in a browser here  3) controller started with --tunnel when this PC is in another place'; exit 1 }"
echo.
pause
