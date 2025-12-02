import subprocess

ips = ["192.168.0.180", "192.168.0.185"]
password = "Danny486020"
username = "admin"

# 根据文档提到的路径
paths = [
    "/11",  # 主码流
    "/12",  # 子码流
    "/live/ch0",
    "/live/ch1",
    "/stream1",
    "/stream2",
    "/media/video1",
    "/profile1",
    "/av0_0",
    "/mpeg4",
    "/mpeg4cif",
    "/h264/ch1/main/av_stream",
    "/cam/realmonitor?channel=1&subtype=0",
    "/Streaming/Channels/101",
    "/live/main",
    "/live/sub",
    "/video1",
    "/ch0_0.h264",
    "/snl/live/1/1"
]

print(f"Scanning RTSP paths for {ips} with password '{password}'...")
print("-" * 60)

for ip in ips:
    print(f"Checking IP: {ip}")
    for path in paths:
        url = f"rtsp://{username}:{password}@{ip}:554{path}"
        
        # 使用 timeout 防止卡死
        cmd = [
            "timeout", "2",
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
                print(f"  [FOUND] {path:<35} | SUCCESS! (Password Correct)")
                # 找到一个就够了，但为了保险起见，可以继续找子码流
            elif "401 Unauthorized" in err_output:
                print(f"  [FOUND] {path:<35} | Failed (Wrong Password)")
            elif "404 Not Found" in err_output:
                pass # 路径不对，忽略
            elif "400 Bad Request" in err_output:
                pass # 路径不对，忽略
            elif "Connection refused" in err_output:
                print(f"  [ERROR] Connection Refused")
                break
            else:
                # 其他错误可能是路径不对，也可能是其他问题
                pass
                
        except Exception as e:
            print(f"  [ERROR] {e}")
