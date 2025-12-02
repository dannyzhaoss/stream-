# 联鲸智能网关 - 离线部署包

本压缩包包含联鲸智能网关的所有程序文件及安装脚本，支持一键离线部署。

## 目录结构

- `install.sh`: 一键安装脚本
- `requirements.txt`: Python 依赖列表
- `smart_gateway/`: 程序源代码目录

## 安装步骤

1. 将本文件夹上传至 OrangePi 开发板 (建议路径 `/home/orangepi/`)。
2. 进入文件夹：
   ```bash
   cd deployment_package
   ```
3. 赋予脚本执行权限：
   ```bash
   chmod +x install.sh
   ```
4. 使用 sudo 运行安装脚本：
   ```bash
   sudo ./install.sh
   ```

## 安装内容

脚本将自动执行以下操作：
1. 安装系统级依赖：`ffmpeg`, `python3-pip`, `network-manager`, `avahi-daemon`。
2. 安装 Python 依赖库：`fastapi`, `uvicorn`, `requests`, `psutil` 等。
3. 将程序文件部署到 `/home/orangepi/smart_gateway`。
4. 注册并启动 `smart_gateway` 系统服务 (开机自启)。

## 验证安装

安装完成后，可以通过以下方式访问管理后台：

- **IP访问**: `http://<开发板IP>:8000`
- **mDNS访问**: `http://smartgateway.local:8000` (需设备支持 mDNS)

默认管理员密码：`admin` (登录后请及时修改)

## 常见问题

- **WIFI 连接失败**: 请确保服务以 root 权限运行 (安装脚本已自动配置)。
- **推流起播慢**: 系统已默认开启低延迟模式，如仍有延迟请检查网络状况。
