@echo off
REM ============================================
REM  Daily Tasks - Instalador de Inicializacao
REM ============================================
REM Este script cria um atalho na pasta de
REM Inicializacao do Windows para que o app
REM "Daily Tasks" abra automaticamente junto
REM com o computador.
REM ============================================

set SCRIPT_DIR=%~dp0
set STARTUP_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup
set TARGET=%SCRIPT_DIR%run_silent.vbs
set SHORTCUT=%STARTUP_DIR%\DailyTasks.lnk

powershell -NoProfile -Command ^
  "$ws = New-Object -ComObject WScript.Shell;" ^
  "$s = $ws.CreateShortcut('%SHORTCUT%');" ^
  "$s.TargetPath = '%TARGET%';" ^
  "$s.WorkingDirectory = '%SCRIPT_DIR%';" ^
  "$s.Description = 'Daily Tasks';" ^
  "$s.Save()"

echo.
echo Pronto! O Daily Tasks vai abrir automaticamente quando o Windows iniciar.
echo Atalho criado em: %SHORTCUT%
echo.
pause
