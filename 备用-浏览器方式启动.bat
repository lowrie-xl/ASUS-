@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Aura Studio
py serve.py 2>nul || python serve.py 2>nul || (
  echo.
  echo 没找到 Python，请先安装 Python 3.8+ 后重试。
  echo 或者直接双击 aura-studio.html 使用预览模式（不接管硬件）。
  pause
)
