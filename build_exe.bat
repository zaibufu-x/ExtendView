@echo off
rem Build a standalone single-file ExtendView.exe (no Python needed on target PCs).
setlocal
cd /d "%~dp0"
python -m pip install pyinstaller
python -m PyInstaller --noconfirm --clean --onefile --windowed --name ExtendView ^
    --icon extendview\assets\extendview.ico ^
    --add-data "extendview\assets\extendview.ico;extendview\assets" ^
    --version-file extendview\version_info.txt ^
    --paths . run.pyw
if errorlevel 1 (
    echo Build failed.
    exit /b 1
)
echo Built: dist\ExtendView.exe
endlocal
