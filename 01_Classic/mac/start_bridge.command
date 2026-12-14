#!/bin/bash
cd "$(dirname "$0")" || exit 1
if [ ! -f "config/deepseek_config.json" ]; then
  cp "config/deepseek_config.example.json" "config/deepseek_config.json" || exit 1
  echo "已生成 config/deepseek_config.json，即将用文本编辑打开。"
  echo "请把 api_key 改成自己的 DeepSeek API Key，保存后重新双击 start_bridge.command。"
  open -e "config/deepseek_config.json"
  read -n 1 -s -r -p "填好并保存后按任意键关闭本窗口..."
  echo
  exit 0
fi
chmod +x "./bridge_classic" 2>/dev/null
echo "正在启动本机 AI 桥：请保持此窗口打开，不要关闭。"
./bridge_classic
echo
echo "桥已退出。按回车键关闭窗口。"
read -r _
