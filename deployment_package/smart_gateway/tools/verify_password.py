import subprocess

ips = [
    "192.168.0.155",
    "192.168.0.157",
    "192.168.0.176",
    "192.168.0.188"
]

passwords = ["VKQKAU", "Danny486020!!&&", "Danny486020"]
username = "admin"

# 萤石云标准路径
paths = [
    "/h264/ch1/main/av_stream", # 萤石云
    "/Streaming/Channels/101",  # 海康威视标准
]

print(f"Testing passwords against discovered devices...")
print("-" * 60)

for ip in ips:
    for password in passwords:
        for path in paths:
            url = f"rtsp://{username}:{password}@{ip}:554{path}"
            
            # 使用 timeout 防止卡死
            cmd = [
                "timeout", "5",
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
                    status = f"SUCCESS! (Password: {password})"
                    print(f"{ip:<15} | {path:<30} | {status}")
                    # 如果成功了，就不试其他密码和路径了，直接跳到下一个 IP
                    break 
                elif "401 Unauthorized" in err_output:
                    status = "Failed (Wrong Password)"
                elif "Connection refused" in err_output:
                    status = "Connection Refused"
                elif result.returncode == 124:
                    status = "Timeout"
                else:
                    status = f"Error: {err_output.splitlines()[0] if err_output else 'Unknown'}"
                    
                # 失败的不打印太多，以免刷屏，只打印成功的或者最后的总结
                # print(f"{ip:<15} | {path:<30} | {password:<15} | {status}")
                
            except Exception as e:
                print(f"{ip:<15} | {path:<30} | Error: {e}")
        else:
            continue
        break
