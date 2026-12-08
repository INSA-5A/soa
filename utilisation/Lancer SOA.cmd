@echo off
where pyw >nul 2>&1
if not errorlevel 1 (
    start "" pyw -3 "%~dp0interface_soa.py"
    exit /b
)

where pythonw >nul 2>&1
if not errorlevel 1 (
    start "" pythonw "%~dp0interface_soa.py"
    exit /b
)

echo Python 3 avec Tkinter est necessaire pour lancer cette interface.
pause
