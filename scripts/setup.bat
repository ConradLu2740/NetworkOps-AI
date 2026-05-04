@echo off
chcp 65001 >nul
echo ==========================================
echo   NetworkOps AI - 项目初始化脚本
echo ==========================================
echo.

REM 创建必要的目录
echo [1/4] 创建数据目录...
mkdir %~dp0\..\data\logs 2>nul
mkdir %~dp0\..\data\models 2>nul
mkdir %~dp0\..\data\vector_db 2>nul
mkdir %~dp0\..\data\uploads 2>nul

REM 初始化Python虚拟环境
echo [2/4] 初始化Python环境...
cd %~dp0\..\backend\python
if not exist venv (
    python -m venv venv
    echo Python虚拟环境已创建
) else (
    echo Python虚拟环境已存在
)

call venv\Scripts\activate
echo 安装Python依赖...
pip install -r requirements.txt

REM 初始化Go模块
echo [3/4] 初始化Go模块...
cd %~dp0\..\backend\go
echo 下载Go依赖...
go mod tidy

REM 复制环境变量文件
echo [4/4] 配置环境变量...
cd %~dp0\..\backend\python
if not exist .env (
    copy .env.example .env
    echo 已创建 .env 文件，请编辑并填写API密钥
) else (
    echo .env 文件已存在
)

echo.
echo ==========================================
echo   初始化完成！
echo ==========================================
echo.
echo 使用说明：
echo 1. 编辑 backend/python/.env 文件，配置API密钥
echo 2. 运行 scripts/start-python.bat 启动AI服务
echo 3. 运行 scripts/start-go.bat 启动Go后端服务
echo.
pause
