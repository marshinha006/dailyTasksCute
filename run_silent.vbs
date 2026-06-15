' Roda o Daily Tasks (widget) e o bot do Telegram sem mostrar janela de console
Set objShell = CreateObject("WScript.Shell")
strPath = Replace(WScript.ScriptFullName, "run_silent.vbs", "")
objShell.Run "pythonw.exe """ & strPath & "daily_tasks.py""", 0, False
objShell.Run "pythonw.exe """ & strPath & "telegram_bot.py""", 0, False