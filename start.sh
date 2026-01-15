#!/bin/bash

# ================= 配置区 =================
COMFY_DIR="/workspace/ComfyUI"
GLM_DIR="/workspace/GLM-Image"
# =========================================

echo "=================================================="
echo "   GLM-Image + ComfyUI 双服务一键启动脚本"
echo "=================================================="

# 1. 清理旧进程 (杀伐果断，防止端口冲突)
echo "[1/4] 正在清理旧进程..."
pkill -f "python server.py"
pkill -f "python main.py --listen"
sleep 2

# 2. 启动 GLM-Image 后端 (使用 glm 环境)
echo "[2/4] 正在启动 GLM-Image 后端..."
cd $GLM_DIR
source /usr/local/miniconda3/bin/activate glm
nohup python server.py > server.log 2>&1 &
GLM_PID=$!
echo ">>> GLM 后端已启动 (PID: $GLM_PID)"

# 3. 启动 ComfyUI 前端 (使用用户的 myenv 环境)
echo "[3/4] 正在启动 ComfyUI..."
cd $COMFY_DIR
# 使用 bash -c 确保虚拟环境激活只影响 ComfyUI 这一行命令
nohup bash -c "source myenv/bin/activate && python main.py --listen 0.0.0.0 --port 8188" > comfyui.log 2>&1 &
COMFY_PID=$!
echo ">>> ComfyUI 已启动 (PID: $COMFY_PID)"

# 4. 日志监控
echo "=================================================="
echo "服务状态："
echo "   GLM API: http://127.0.0.1:30000"
echo "   ComfyUI: http://0.0.0.0:8188"
echo "=================================================="
echo "正在监视 GLM 模型加载日志 (按 Ctrl+C 退出日志查看，服务【不会】停止)..."

cd $GLM_DIR
tail -f server.log
