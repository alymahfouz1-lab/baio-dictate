@echo off
cd /d "%~dp0"
echo BaioByte Dictate setup
echo.
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul || (
  echo Python 3.10 or newer is needed.
  echo Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH", then run this again.
  pause & exit /b 1
)
echo [1/4] Creating environment...
if not exist .venv python -m venv .venv || (echo Could not create the environment. & pause & exit /b 1)
echo [2/4] Installing packages (first time takes a few minutes)...
.venv\Scripts\python -m pip install -q --upgrade pip
.venv\Scripts\python -m pip install -q -r requirements.txt || (echo Install failed. Check your internet and run again. & pause & exit /b 1)
where nvidia-smi >nul 2>nul && (
  echo [3/4] NVIDIA card found, installing GPU support...
  .venv\Scripts\python -m pip install -q -r requirements-gpu.txt || (echo GPU support failed, it will run on the CPU.)
) || echo [3/4] No NVIDIA card found, it will run on the CPU (slower).
echo [4/4] Downloading the speech model (one time, 1.5 to 3 GB)...
.venv\Scripts\python dictate.py --download || (echo Model download failed. Check your internet and run again. & pause & exit /b 1)
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\BaioByte Dictate.lnk'); $s.TargetPath='%~dp0start.bat'; $s.WorkingDirectory='%~dp0'; $s.Save()"
echo.
echo Done. Open "BaioByte Dictate" from your Desktop.
pause
