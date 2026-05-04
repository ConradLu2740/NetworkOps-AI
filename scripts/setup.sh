#!/bin/bash
# NetworkOps AI - 项目初始化脚本（Linux/macOS）

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

echo "=========================================="
echo "  NetworkOps AI - 项目初始化脚本"
echo "=========================================="
echo ""

echo "[1/4] 创建数据目录..."
mkdir -p "$PROJECT_ROOT/data/logs"
mkdir -p "$PROJECT_ROOT/data/models"
mkdir -p "$PROJECT_ROOT/data/vector_db"
mkdir -p "$PROJECT_ROOT/data/uploads"

echo "[2/4] 初始化Python环境..."
cd "$PROJECT_ROOT/backend/python"
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "Python虚拟环境已创建"
else
    echo "Python虚拟环境已存在"
fi

source venv/bin/activate
echo "安装Python依赖..."
pip install -r requirements.txt -q

echo "[3/4] 初始化Go模块..."
cd "$PROJECT_ROOT/backend/go"
if [ -f "go.mod" ]; then
    echo "下载Go依赖..."
    go mod tidy
else
    echo "go.mod 不存在，跳过"
fi

echo "[4/4] 配置环境变量..."
cd "$PROJECT_ROOT/backend/python"
if [ ! -f ".env" ] && [ -f ".env.example" ]; then
    cp .env.example .env
    echo "已创建 .env 文件，请编辑并填写API密钥"
else
    echo ".env 文件已存在或无模板"
fi

echo ""
echo "=========================================="
echo "  初始化完成！"
echo "=========================================="
echo ""
echo "使用说明："
echo "1. 编辑 backend/python/.env 文件，配置API密钥"
echo "2. 运行 scripts/start-python.sh 启动AI服务"
echo "3. 运行 scripts/start-go.sh 启动Go后端服务"
echo ""
