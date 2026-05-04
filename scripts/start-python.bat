@echo off
chcp 65001 >nul
echo 正在启动 NetworkOps Python AI服务...
cd %~dp0\..\backend\python

REM 检查虚拟环境
if not exist venv (
    echo 创建Python虚拟环境...
    python -m venv venv
)

REM 激活虚拟环境
call venv\Scripts\activate

REM 安装依赖
echo 安装依赖...
pip install -r requirements.txt

REM 启动服务
echo 启动服务...
python main.py

pause
