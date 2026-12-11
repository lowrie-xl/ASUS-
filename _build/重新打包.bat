@echo off
chcp 65001 >nul
cd /d "%~dp0.."
echo 重新打包 Aura Studio.exe ...
py -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name "Aura Studio" ^
  --icon "%~dp0icon.ico" ^
  --add-data "%CD%\aura-studio.html;." ^
  --add-data "%CD%\_build\favicon.png;_build" ^
  --distpath "%CD%" ^
  --workpath "%CD%\_build\work" ^
  --specpath "%CD%\_build" ^
  "%CD%\app.py"
if errorlevel 1 (
  echo.
  echo 打包失败，请检查上面的报错。
) else (
  echo.
  echo 完成：%CD%\Aura Studio.exe
)
pause
