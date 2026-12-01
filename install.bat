@echo off
cd /d "%~dp0"
where python >nul 2>nul || (echo Python not found. Install it from python.org first. & pause & exit /b 1)
echo [1/3] Creating environment...
if not exist .venv python -m venv .venv
echo [2/3] Installing packages (first time takes a few minutes)...
.venv\Scripts\python -m pip install -q --upgrade pip
.venv\Scripts\python -m pip install -q -r requirements.txt || (echo Install failed. & pause & exit /b 1)
echo [3/3] Downloading speech model (~3 GB, one time)...
.venv\Scripts\python dictate.py --download || (echo Model download failed. & pause & exit /b 1)
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\BaioByte Dictate.lnk'); $s.TargetPath='%~dp0start.bat'; $s.WorkingDirectory='%~dp0'; $s.Save()"
echo.
echo Done. Use the "BaioByte Dictate" shortcut on your Desktop.
pause
