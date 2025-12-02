cd /home/orangepi
sudo apt update 
sudo apt list --upgradable
sudo apt upgrade -y
sudo apt install curl
sudo apt-get install -y nodejs
sudo apt-get install gcc g++ make
sudo apt-get update && sudo apt-get install yarn
sudo npm install -g --unsafe-perm node-red
sudo apt-get update && sudo apt-get install yarn
sudo npm install -g --unsafe-perm node-red
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash 
sudo apt-get install -y nodejs
sudo npm install -g --unsafe-perm node-red
sudo npm install pm2 -gd
sudo pm2 start node-red
sudo pm2 startup
sudo pm2 save
sudo apt install wget
sudo apt install nano
sudo apt install make
sudo orangepi-config
cd /home/orangepi
lscpu && free -h && df -h && cat /etc/os-release && uname -a && cat /proc/device-tree/model
ip addr && cat /sys/class/thermal/thermal_zone0/temp && lsmod | grep -E 'mali|vpu|cedar'
ls -l /dev/video* /dev/mali* /dev/cedar* ; ffmpeg -version ; ffmpeg -encoders | grep -E '264|265|h264|hevc'
v4l2-ctl --list-formats-ext -d /dev/video0 ; ls -l /dev/dri/
ls -l /dev/dri/ && lsmod | grep -iE 'sunxi|cedrus|vpu|mali|gpu|drm' && dmesg | grep -iE 'vpu|gpu|cedrus|mali|drm' | head -n 20
sudo apt-get update && sudo apt-get install -y ffmpeg v4l-utils
cat > "/home/orangepi/# H618 智能网络摄像头推流网关开发方案.md" <<'EOF_MARKER'
# H618 智能网络摄像头推流网关开发方案 (v3.0 H.264 极速版)

## 1. 项目概述
本方案针对 **H.264 编码摄像头** 进行深度优化。鉴于输入源已是 Web 友好的 H.264 格式，网关将彻底摒弃高耗能的转码逻辑，采用 **“全链路透传 (Pass-through)”** 策略。
在此模式下，Orange Pi Zero 3 (H618) 将变身为高性能流媒体转发服务器，预计可支持 **15+ 路** 1080p 推流，且保持低温运行。

## 2. 系统架构

*   **硬件**: Orange Pi Zero 3 (H618, 1.5GB RAM)
*   **OS**: Armbian/Ubuntu (Server版)
*   **核心**: Python 3.10 + FastAPI (异步高性能)
*   **引擎**: FFmpeg (纯 Copy 模式)

## 3. 核心策略 (H.264 专属)

### 3.1 双流透传策略
利用摄像头原本的双码流特性，网关只做“搬运工”，不做“加工厂”。

| 场景 | 输入源 (H.264) | 处理模式 | 输出 (RTMP/FLV) | CPU 负载 | 用途 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **主码流** | 1080p @ 1.2Mbps | **Copy** | 原画质 | < 1% | 录像、大屏监控 |
| **子码流** | 640x352 @ 0.5Mbps | **Copy** | 原画质 | < 0.5% | **Web 预览**、手机查看 |

### 3.2 预览方案优化
由于子码流已经是 H.264，前端可直接播放，无需后端截图或转码。
*   **方案**: FFmpeg 将 RTSP 子码流封装为 HTTP-FLV 或 RTMP。
*   **前端**: 使用 `flv.js` 或 `mpegts.js` 直接在 `<video>` 标签中播放子码流，延迟低至 1-2秒。

### 3.3 容量评估 ($N_{max}$)
瓶颈从 CPU 转移到了 **网络带宽** 和 **内存**。
*   **单路带宽**: 主(1.3M) + 子(0.5M) ≈ 1.8 Mbps。
*   **百兆网口上限**: 理论 100Mbps / 1.8Mbps ≈ 50 路 (实际受限于中断处理，保守估计 **20 路**)。
*   **内存占用**: 每个 FFmpeg 进程约占 20MB。1.5GB 内存足够支撑 30+ 个进程。

## 4. 开发实施指南

### 4.1 目录结构
```text
/opt/smart_gateway/
├── main.py             # FastAPI 入口
├── core/
│   ├── stream.py       # 推流控制
│   └── monitor.py      # 系统监控
├── static/             # 前端资源
└── config.json         # 配置
```

### 4.2 核心代码逻辑 (Python FastAPI)

#### (1) 极速推流命令 (`core/stream.py`)
```python
import subprocess

def get_ffmpeg_cmd(rtsp_url, rtmp_url):
    """
    H.264 专用极速命令
    无需 -vcodec libx264，直接 -c copy
    """
    return [
        "ffmpeg",
        "-hide_banner", "-loglevel", "error",
        "-re",                        # 按时间戳读取(模拟实时)
        "-rtsp_transport", "tcp",     # 强制 TCP 防止丢包花屏
        "-i", rtsp_url,
        "-c", "copy",                 # 核心：音视频直接复制
        "-f", "flv",                  # 输出为 FLV/RTMP 格式
        rtmp_url
    ]

def start_stream(rtsp, rtmp):
    cmd = get_ffmpeg_cmd(rtsp, rtmp)
    # 使用 Popen 启动，不阻塞主线程
    return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
```

#### (2) 资源监控 (`core/monitor.py`)
```python
import psutil

def get_status():
    net = psutil.net_io_counters()
    # 重点监控网络带宽
    return {
        "cpu": psutil.cpu_percent(),
        "memory": psutil.virtual_memory().percent,
        "bytes_sent": net.bytes_sent,
        "bytes_recv": net.bytes_recv
    }
```

## 5. 阶段开发计划

### Phase 1: 基础框架 (1天)
1.  安装 `python3-pip`, `ffmpeg`。
2.  安装 `fastapi`, `uvicorn`, `psutil`。
3.  创建项目目录结构。

### Phase 2: 核心功能 (2天)
1.  编写 `main.py` 实现 `/api/stream/start` 和 `/api/stream/stop`。
2.  实现 FFmpeg 进程的生命周期管理 (用字典 `streams = {id: Popen_obj}` 管理)。
3.  **关键点**: 确保 Python 退出时自动 kill 所有 FFmpeg 子进程。

### Phase 3: 前端与预览 (2天)
1.  编写 `index.html`。
2.  集成 `flv.js` 播放器。
3.  前端逻辑：点击“预览” -> 请求后端启动子码流推流 -> 播放器连接 RTMP/FLV 地址。

### Phase 4: 压测与部署 (1天)
1.  同时开启 10 路推流，观察 `htop` 中的 CPU 和 内存变化。
2.  配置 `systemd` 服务实现开机自启。

## 6. 部署命令备忘
```bash
# 1. 安装依赖
sudo apt update
sudo apt install ffmpeg python3-pip
pip3 install fastapi uvicorn psutil

# 2. 运行服务
cd /opt/smart_gateway
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```
EOF_MARKER

pip3 install fastapi uvicorn psutil
sudo apt-get update && sudo apt-get install -y python3-pip ffmpeg
sudo apt-get update && sudo apt-get install -y ffmpeg sysbench
sysbench cpu --cpu-max-prime=20000 run && sysbench memory run && dd if=/dev/zero of=testfile bs=1M count=100 conv=fdatasync && rm testfile
ffmpeg -encoders | grep -iE 'v4l2|mpp|cedar' && ffmpeg -f lavfi -i testsrc=duration=10:size=1280x720:rate=30 -c:v libx264 -preset fast -f null -
ffmpeg -f lavfi -i testsrc=duration=10:size=1280x720:rate=30 -c:v h264_v4l2m2m -b:v 2M -f null -
ffmpeg -f lavfi -i testsrc=duration=10:size=1280x720:rate=15 -c:v libx264 -preset ultrafast -b:v 1M -f null - && ffmpeg -f lavfi -i testsrc=duration=10:size=854x480:rate=25 -c:v libx264 -preset ultrafast -b:v 800k -f null -
kill -9 12733 && sleep 2 && nohup python3 main.py > startup.log 2>&1 &
for ip in 192.168.0.162 192.168.0.167 192.168.0.178; do echo "Checking $ip..."; ping -c 1 -W 1 $ip > /dev/null && echo "$ip is ONLINE" || echo "$ip is OFFLINE"; done
for ip in 192.168.0.162 192.168.0.167 192.168.0.178; do echo "Scanning $ip..."; for port in 554 80 8000 8080; do nc -z -w 1 $ip $port && echo "  Port $port is OPEN" || echo "  Port $port is CLOSED"; done; done
which nmap
sudo apt-get update && sudo apt-get install -y nmap
nmap -p 80,554,8000,8080,1935 192.168.0.162 192.168.0.167 192.168.0.178
nmap -F 192.168.0.162
sudo nmap -sU -p 3702 192.168.0.162 192.168.0.167 192.168.0.178
ip addr show
sudo nmap -p 554,8000,3702 --open 192.168.0.0/24
python3 /home/orangepi/smart_gateway/tools/check_cameras.py
python3 /home/orangepi/smart_gateway/tools/verify_password.py
python3 /home/orangepi/smart_gateway/tools/find_rtsp_path.py
python3 /home/orangepi/smart_gateway/tools/find_rtsp_path_with_auth.py
python3 /home/orangepi/smart_gateway/tools/verify_specific_path.py
sudo su
cd /home/orangepi/smart_gateway && python3 main.py
pkill -f "python3 main.py" && cd /home/orangepi/smart_gateway && python3 main.py
ls -lR /home/orangepi/smart_gateway
sudo chown -R orangepi:orangepi /home/orangepi/smart_gateway
# 复制服务文件到系统目录
sudo cp /home/orangepi/smart_gateway/smart_gateway.service /etc/systemd/system/
# 重载配置并启用服务
sudo systemctl daemon-reload
sudo systemctl enable smart_gateway
sudo systemctl start smart_gateway
# 查看状态
sudo systemctl status smart_gateway
sudo cp /home/orangepi/smart_gateway/smart_gateway.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable smart_gateway
sudo systemctl start smart_gateway
sudo systemctl status smart_gateway
# 安装 requests 库
pip3 install requests
# 编辑脚本配置真实地址
nano /home/orangepi/smart_gateway/tools/stress_test.py
# 运行压测 (例如添加 5 路)
python3 /home/orangepi/smart_gateway/tools/stress_test.py 5
pip3 install requests
nano /home/orangepi/smart_gateway/tools/stress_test.py
ps aux | grep python3
netstat -tuln | grep 8000
cd /home/orangepi/smart_gateway && python3 main.py > startup.log 2>&1 &
ps aux | grep python3
pip3 install --user fastapi uvicorn psutil requests
cd /home/orangepi/smart_gateway && python3 -m venv venv && ./venv/bin/pip install fastapi uvicorn psutil requests
pip3 install --user --break-system-packages fastapi uvicorn psutil requests
cd /home/orangepi/smart_gateway && python3 main.py > startup.log 2>&1 &
ps aux | grep python3
netstat -tuln | grep 8000
sudo ufw status
ip addr
ls -l /home/orangepi/smart_gateway/static/index.html
pkill -f "python3 main.py" && cd /home/orangepi/smart_gateway && python3 main.py > startup.log 2>&1 &
mkdir -p /home/orangepi/smart_gateway/static/js && cd /home/orangepi/smart_gateway/static/js && wget https://cdn.bootcdn.net/ajax/libs/vue/3.2.47/vue.global.min.js && wget https://cdn.bootcdn.net/ajax/libs/axios/1.3.4/axios.min.js && wget https://cdn.bootcdn.net/ajax/libs/flv.js/1.6.2/flv.min.js
ps aux | grep python3
kill -9 11596
touch /home/orangepi/smart_gateway/static/favicon.ico
cd /home/orangepi/smart_gateway && python3 main.py > startup.log 2>&1 &
sleep 2 && cat /home/orangepi/smart_gateway/startup.log
netstat -tulnp | grep 8000
kill -9 12533
cd /home/orangepi/smart_gateway && python3 main.py > startup.log 2>&1 &
sleep 2 && cat /home/orangepi/smart_gateway/startup.log
ps aux | grep main.py | grep -v grep
ps aux | grep main.py | grep -v grep
kill -9 19286 && nohup python3 /home/orangepi/smart_gateway/main.py > /home/orangepi/smart_gateway/startup.log 2>&1 &
tail -n 20 /home/orangepi/smart_gateway/startup.log
ls -F /home/orangepi/static/logo.png
cp /home/orangepi/static/logo.png /home/orangepi/smart_gateway/static/logo.png
sudo systemctl restart smart_gateway
orangepi
echo orangepi | sudo -S systemctl restart smart_gateway
systemctl status smart_gateway
journalctl -u smart_gateway -n 50
sudo lsof -i :8000
sudo kill -9 19548
echo orangepi | sudo -S systemctl restart smart_gateway
systemctl status smart_gateway
ls -l /home/orangepi/smart_gateway/static/logo.png
grep "<title>" /home/orangepi/smart_gateway/static/index.html
echo orangepi | sudo -S systemctl restart smart_gateway
systemctl status smart_gateway
mv /home/orangepi/product_intro.html /home/orangepi/smart_gateway/static/intro.html
echo orangepi | sudo -S systemctl restart smart_gateway
mv /home/orangepi/marketing_article.html /home/orangepi/smart_gateway/static/marketing.html
systemctl status avahi-daemon
sudo apt-get update && sudo apt-get install -y avahi-daemon
cat /etc/avahi/avahi-daemon.conf
sudo sed -i 's/#host-name=foo/host-name=smartgateway/' /etc/avahi/avahi-daemon.conf
echo '<?xml version="1.0" standalone="no"?><!--*-nxml-*-->
<!DOCTYPE service-group SYSTEM "avahi-service.dtd">
<service-group>
  <name replace-wildcards="yes">%h</name>
  <service>
    <type>_http._tcp</type>
    <port>8000</port>
  </service>
</service-group>' | sudo tee /etc/avahi/services/smartgateway.service
sudo systemctl restart avahi-daemon
systemctl status avahi-daemon
rm /home/orangepi/smart_gateway/static/marketing.html
nmcli --version
iwconfig
sudo nmcli -t -f SSID,SIGNAL,SECURITY,BARS dev wifi list
nmcli -t -f GENERAL.STATE,IP4.ADDRESS dev show wlan0
sudo systemctl restart smart_gateway
sudo systemctl status smart_gateway
nmcli dev wifi connect "test_ssid_impossible" password "12345678"
sudo cp /home/orangepi/smart_gateway/smart_gateway.service /etc/systemd/system/ && sudo systemctl daemon-reload && sudo systemctl restart smart_gateway
systemctl status smart_gateway
ps aux | grep main.py
journalctl -u smart_gateway -n 50 --no-pager
sudo pip3 install fastapi uvicorn python-multipart requests psutil --break-system-packages
sudo systemctl restart smart_gateway
systemctl status smart_gateway
sudo systemctl restart smart_gateway
nmcli -t -f GENERAL.STATE,IP4.ADDRESS,GENERAL.CONNECTION dev show wlan0
sudo systemctl restart smart_gateway
mkdir -p /home/orangepi/deployment_package
cp -r /home/orangepi/smart_gateway /home/orangepi/deployment_package/
rm -rf /home/orangepi/deployment_package/smart_gateway/__pycache__
rm -rf /home/orangepi/deployment_package/smart_gateway/core/__pycache__
chmod +x /home/orangepi/deployment_package/install.sh
cd /home/orangepi/deployment_package && sudo ./install.sh
ls -F /home/orangepi/deployment_package/
cd /home/orangepi/deployment_package && sudo ./install.sh
kill -9 13530 && nohup python3 /home/orangepi/smart_gateway/main.py > /home/orangepi/smart_gateway/startup.log 2>&1 &
tail -n 20 /home/orangepi/smart_gateway/startup.log
ps aux | grep main.py | grep -v grep
kill -9 16575
sudo cp /home/orangepi/smart_gateway/smart_gateway.service /etc/systemd/system/ && sudo systemctl daemon-reload && sudo systemctl enable smart_gateway && sudo systemctl start smart_gateway
sudo systemctl status smart_gateway
nohup python3 /home/orangepi/smart_gateway/main.py > /home/orangepi/smart_gateway/startup.log 2>&1 &
tail -n 10 /home/orangepi/smart_gateway/startup.log
ps aux | grep main.py | grep -v grep
kill -9 16874 && nohup python3 /home/orangepi/smart_gateway/main.py > /home/orangepi/smart_gateway/startup.log 2>&1 &
ps aux | grep main.py | grep -v grep
kill -9 17212 && nohup python3 /home/orangepi/smart_gateway/main.py > /home/orangepi/smart_gateway/startup.log 2>&1 &
tail -n 20 /home/orangepi/smart_gateway/startup.log
hostname -I
ps aux | grep main.py | grep -v grep
kill -9 18413 18653 && nohup python3 /home/orangepi/smart_gateway/main.py > /home/orangepi/smart_gateway/startup.log 2>&1 &
tail -n 20 /home/orangepi/smart_gateway/startup.log
ps aux | grep main.py | grep -v grep
kill -9 17729 && nohup python3 /home/orangepi/smart_gateway/main.py > /home/orangepi/smart_gateway/startup.log 2>&1 &
tail -n 20 /home/orangepi/smart_gateway/startup.log
ps aux | grep main.py | grep -v grep
kill -9 17392 17602 && nohup python3 /home/orangepi/smart_gateway/main.py > /home/orangepi/smart_gateway/startup.log 2>&1 &
ps aux | grep main.py | grep -v grep
tail -n 20 /home/orangepi/smart_gateway/startup.log
python3 /home/orangepi/smart_gateway/tools/debug_discovery.py
ping -c 3 192.168.0.180
nc -zv 192.168.0.180 80 8080 8000 554
python3 /home/orangepi/smart_gateway/tools/debug_discovery.py
ps aux | grep main.py | grep -v grep
nohup python3 /home/orangepi/smart_gateway/main.py > /home/orangepi/smart_gateway/startup.log 2>&1 &
tail -n 20 /home/orangepi/smart_gateway/startup.log
ps aux | grep main.py | grep -v grep
ls -R /home/orangepi/deployment_package/
tar -czvf /home/orangepi/smart_gateway_deploy.tar.gz -C /home/orangepi deployment_package
kill -9 18757 19013 && nohup python3 /home/orangepi/smart_gateway/main.py > /home/orangepi/smart_gateway/startup.log 2>&1 &
tail -n 20 /home/orangepi/smart_gateway/startup.log
pip3 install --user --break-system-packages python-multipart
