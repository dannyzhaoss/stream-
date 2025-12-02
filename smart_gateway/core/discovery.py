import socket
import uuid
import time
import re
import threading
from urllib.parse import urlparse

# WS-Discovery 探测报文
WS_DISCOVERY_PROBE = """<?xml version="1.0" encoding="UTF-8"?>
<e:Envelope xmlns:e="http://www.w3.org/2003/05/soap-envelope"
            xmlns:w="http://schemas.xmlsoap.org/ws/2004/08/addressing"
            xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery"
            xmlns:dn="http://www.onvif.org/ver10/network/wsdl">
    <e:Header>
        <w:MessageID>uuid:{uuid}</w:MessageID>
        <w:To e:mustUnderstand="true">urn:schemas-xmlsoap-org:ws:2005:04:discovery</w:To>
        <w:Action a:mustUnderstand="true">http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</w:Action>
    </e:Header>
    <e:Body>
        <d:Probe>
            <d:Types>dn:NetworkVideoTransmitter</d:Types>
        </d:Probe>
    </e:Body>
</e:Envelope>"""

def send_probe(timeout=3):
    """发送 WS-Discovery 组播探测"""
    # 组播地址和端口
    MCAST_GRP = '239.255.255.250'
    MCAST_PORT = 3702
    
    # 创建 UDP socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1) # Enable Broadcast
    sock.settimeout(timeout)
    
    msg_id = uuid.uuid4()
    msg = WS_DISCOVERY_PROBE.format(uuid=msg_id)
    
    devices = []
    try:
        # 1. Send Multicast Probe
        sock.sendto(msg.encode('utf-8'), (MCAST_GRP, MCAST_PORT))
        
        # 2. Send Broadcast Probe (for devices that don't support multicast)
        # Try global broadcast and common subnet broadcasts
        try:
            sock.sendto(msg.encode('utf-8'), ('255.255.255.255', MCAST_PORT))
        except Exception as e:
            print(f"Broadcast send failed: {e}")

        # Try to guess subnet broadcast (e.g. 192.168.0.255)
        try:
            # Get local IP to guess subnet
            # This is a simple heuristic
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            local_ip = s.getsockname()[0]
            s.close()
            
            parts = local_ip.split('.')
            subnet_broadcast = f"{parts[0]}.{parts[1]}.{parts[2]}.255"
            sock.sendto(msg.encode('utf-8'), (subnet_broadcast, MCAST_PORT))
        except:
            pass
        
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                data, addr = sock.recvfrom(65535)
                ip = addr[0]
                # 简单的解析 XML 获取 XAddrs (服务地址)
                # 这里不使用 lxml 以减少依赖，使用正则简单匹配
                content = data.decode('utf-8', errors='ignore')
                
                # 必须是 ProbeMatch 响应
                if 'ProbeMatch' not in content and 'd:ProbeMatch' not in content:
                    continue

                # 提取 XAddrs
                xaddrs_match = re.search(r'XAddrs>([^<]+)<', content)
                scopes_match = re.search(r'Scopes>([^<]+)<', content)
                
                if xaddrs_match:
                    xaddrs = xaddrs_match.group(1).split()
                    service_url = xaddrs[0] if xaddrs else ""
                    
                    # 尝试提取设备名称 (从 Scopes 中)
                    name = "Unknown Camera"
                    if scopes_match:
                        scopes = scopes_match.group(1)
                        # 查找 name=... 或 hardware=...
                        for item in scopes.split():
                            if 'name=' in item:
                                name = item.split('name=')[1].replace('%20', ' ')
                            elif 'hardware=' in item and name == "Unknown Camera":
                                name = item.split('hardware=')[1]
                    
                    # 避免重复
                    if not any(d['ip'] == ip for d in devices):
                        devices.append({
                            "ip": ip,
                            "service_url": service_url,
                            "name": name
                        })
            except socket.timeout:
                break
            except Exception as e:
                print(f"Discovery error: {e}")
                continue
    finally:
        sock.close()
        
    return devices

def guess_rtsp_url(ip, username, password, device_name=""):
    """
    根据设备名称或常见厂商规则猜测 RTSP 地址
    """
    device_name_lower = device_name.lower()
    
    # 默认通用模板
    # 根据文档，尝试使用 /11 格式作为默认，或者作为备选
    url = f"rtsp://{username}:{password}@{ip}:554/11"
    
    if "hikvision" in device_name_lower:
        # 海康威视: 主码流
        url = f"rtsp://{username}:{password}@{ip}:554/Streaming/Channels/101"
    elif "dahua" in device_name_lower:
        # 大华: 主码流
        url = f"rtsp://{username}:{password}@{ip}:554/cam/realmonitor?channel=1&subtype=0"
    elif "ezviz" in device_name_lower or "萤石" in device_name_lower:
        # 萤石云: 密码通常是设备标签上的 6 位验证码
        url = f"rtsp://admin:{password}@{ip}:554/h264/ch1/main/av_stream"
    elif "tp-link" in device_name_lower:
        url = f"rtsp://{username}:{password}@{ip}:554/stream1"
    elif "uniview" in device_name_lower:
        url = f"rtsp://{username}:{password}@{ip}:554/media/video1"
        
    return url
