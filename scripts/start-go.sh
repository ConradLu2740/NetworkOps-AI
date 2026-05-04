#!/bin/bash
# NetworkOps AI - Go采集器启动脚本（Linux/macOS）

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
GO_DIR="$PROJECT_ROOT/backend/go"

echo "正在启动 NetworkOps Go后端服务..."
cd "$GO_DIR"

go run cmd/server/main.go
