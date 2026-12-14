@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist "config\deepseek_config.json" (
  if not exist "config\deepseek_config.example.json" (
    echo [ERROR] config\deepseek_config.example.json not found.
    pause
    exit /b 1
  )
  copy /Y "config\deepseek_config.example.json" "config\deepseek_config.json" >nul
  echo 已生成 config\deepseek_config.json，即将打开记事本。
  echo 请把 api_key 改成自己的 DeepSeek API Key，保存并关闭记事本后再继续。
  notepad "config\deepseek_config.json"
)
echo 正在启动本机 AI 桥：请保持此窗口打开，不要关闭。
bridge_classic.exe
echo.
echo 桥已退出。按任意键关闭窗口。
pause >nul
