import subprocess
import sys

ips = [
    "192.168.0.155",
    "192.168.0.157",
    "192.168.0.176",
    "192.168.0.188",
    "192.168.0.138",
    "192.168.0.180",
    "192.168.0.185"
]

# 常见的 RTSP 路径
paths = [
    "/", # 根路径，通常用于检测
    "/h264/ch1/main/av_stream", # 萤石云/海康
    "/Streaming/Channels/101", # 海康
    "/live/ch0", # 通用
]

print(f"{'IP':<15} | {'Path':<30} | {'Result'}")
print("-" * 60)

for ip in ips:
    # 先只测试根路径或者一个通用路径来探测是否需要密码
    url = f"rtsp://{ip}:554/"
    
    # 使用 timeout 命令控制超时
    cmd = [
        "timeout", "3",
        "ffprobe",
        "-v", "error",
        "-rtsp_transport", "tcp",
        url
    ]
    
    try:
        # 捕获 stderr
        result = subprocess.run(cmd, stderr=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        err_output = result.stderr.strip()
        
        if result.returncode == 0:
            status = "OPEN (No Auth Required!)"
        elif result.returncode == 124: # timeout exit code
            status = "Timeout (Host Unreachable?)"
        elif "401 Unauthorized" in err_output:
            status = "Alive (Needs Password)"
        elif "Connection refused" in err_output:
            status = "Connection Refused"
        else:
            # 尝试提取错误信息
            if err_output:
                lines = err_output.split('\n')
                status = lines[0]
                if "404 Not Found" in status:
                    status = "Alive (Path Not Found)"
            else:
                status = "Unknown Error (Empty Output)"
            
        print(f"{ip:<15} | {'/':<30} | {status}")
        
    except Exception as e:
        print(f"{ip:<15} | Error: {e}")
