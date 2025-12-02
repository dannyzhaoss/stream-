import requests
import time
import sys

# 配置
API_URL = "http://localhost:8000"
RTSP_TEMPLATE = "rtsp://admin:123456@192.168.1.10{}/stream1" # 请修改为实际的 RTSP 地址模板
RTMP_TEMPLATE = "rtmp://192.168.1.200/live/cam{}"           # 请修改为实际的 RTMP 服务器地址

def add_streams(count):
    print(f"准备添加 {count} 路推流任务...")
    for i in range(1, count + 1):
        stream_id = f"cam{i}"
        # 模拟不同的 RTSP 源 (这里假设您的摄像头支持通过 IP 后缀区分，或者您手动修改)
        # 实际测试时，如果只有一个摄像头，可以用同一个 RTSP 源推送到不同的 RTMP 地址
        rtsp_url = RTSP_TEMPLATE.format(i) 
        rtmp_url = RTMP_TEMPLATE.format(i)
        
        payload = {
            "stream_id": stream_id,
            "rtsp_url": rtsp_url,
            "rtmp_url": rtmp_url
        }
        
        try:
            res = requests.post(f"{API_URL}/api/stream/start", json=payload)
            if res.status_code == 200:
                print(f"[成功] {stream_id} 已启动")
            else:
                print(f"[失败] {stream_id}: {res.text}")
        except Exception as e:
            print(f"[错误] 连接服务器失败: {e}")
        
        time.sleep(0.5) # 间隔 0.5秒，避免瞬间冲击

if __name__ == "__main__":
    if len(sys.argv) > 1:
        count = int(sys.argv[1])
    else:
        count = 5 # 默认添加 5 路
    
    print("注意：请先修改脚本中的 RTSP_TEMPLATE 和 RTMP_TEMPLATE 为真实地址！")
    add_streams(count)
