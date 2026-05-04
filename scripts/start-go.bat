@echo off
chcp 65001 >nul
echo 正在启动 NetworkOps Go后端服务...
cd %~dp0\..\backend\go
go run cmd/server/main.go
pause
