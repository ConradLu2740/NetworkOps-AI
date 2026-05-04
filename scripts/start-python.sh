#!/bin/bash
# NetworkOps AI - Python后端启动脚本（Linux/macOS）

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
PYTHON_DIR="$PROJECT_ROOT/backend/python"

echo "正在启动 NetworkOps Python AI服务..."
cd "$PYTHON_DIR"

if [ ! -d "venv" ]; then
    echo "创建Python虚拟环境..."
    python3 -m venv venv
fi

source venv/bin/activate

echo "安装依赖..."
pip install -r requirements.txt -q

echo "启动服务..."
python main.py
