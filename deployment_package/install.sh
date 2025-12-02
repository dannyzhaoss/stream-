#!/bin/bash

# 检查是否以 root 运行
if [ "$EUID" -ne 0 ]; then 
  echo "请使用 sudo 运行此脚本"
  exit 1
fi

echo "=== 开始安装联鲸智能网关 ==="

# 1. 安装系统依赖
echo "[1/5] 安装系统依赖..."
apt-get update
apt-get install -y python3-pip ffmpeg network-manager avahi-daemon

# 2. 安装 Python 依赖
echo "[2/5] 安装 Python 依赖..."
# 使用 --break-system-packages 适配新版 Debian/Ubuntu
pip3 install -r requirements.txt --break-system-packages

# 3. 部署程序文件
echo "[3/5] 部署程序文件..."
TARGET_DIR="/home/orangepi/smart_gateway"

# 如果目标目录存在，先备份
if [ -d "$TARGET_DIR" ]; then
    echo "备份旧版本..."
    mv "$TARGET_DIR" "${TARGET_DIR}_backup_$(date +%Y%m%d%H%M%S)"
fi

# 复制文件
cp -r smart_gateway /home/orangepi/
# 确保权限正确 (假设使用 root 运行服务，但文件归属 orangepi 以便查看)
chown -R orangepi:orangepi "$TARGET_DIR"

# 4. 安装系统服务
echo "[4/5] 配置系统服务..."
SERVICE_FILE="$TARGET_DIR/smart_gateway.service"
SYSTEM_SERVICE_FILE="/etc/systemd/system/smart_gateway.service"

if [ -f "$SERVICE_FILE" ]; then
    cp "$SERVICE_FILE" "$SYSTEM_SERVICE_FILE"
    systemctl daemon-reload
    systemctl enable smart_gateway
else
    echo "错误: 未找到服务文件 $SERVICE_FILE"
    exit 1
fi

# 5. 启动服务
echo "[5/5] 启动服务..."
systemctl restart smart_gateway

echo "=== 安装完成 ==="
echo "服务状态:"
systemctl status smart_gateway --no-pager
echo ""
echo "访问地址: http://$(hostname -I | awk '{print $1}'):8000"
echo "或使用 mDNS: http://smartgateway.local:8000"
