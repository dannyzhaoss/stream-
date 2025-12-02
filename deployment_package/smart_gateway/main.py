from fastapi import FastAPI, HTTPException, UploadFile, File, Depends, status, Response, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from core.stream import stream_manager
from core.monitor import get_system_status
from core.discovery import send_probe, guess_rtsp_url
from core.onvif_control import OnvifController
import atexit
import uvicorn
import os
import shutil
from urllib.parse import urlparse
from fastapi.responses import FileResponse, Response
import uuid
import subprocess
import re

app = FastAPI(title="H618 Smart Gateway")

# Simple Auth
ADMIN_PASSWORD = "admin"
SESSIONS = set()

class LoginRequest(BaseModel):
    password: str

async def verify_session(request: Request):
    # Allow static resources and login endpoint
    if request.url.path in ["/", "/api/login", "/favicon.ico"] or request.url.path.startswith("/static"):
        return True
        
    token = request.cookies.get("session_token")
    if not token or token not in SESSIONS:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    return True

@app.post("/api/login")
def login(req: LoginRequest, response: Response):
    if req.password == ADMIN_PASSWORD:
        token = str(uuid.uuid4())
        SESSIONS.add(token)
        response.set_cookie(key="session_token", value=token, httponly=True, max_age=86400)
        return {"status": "success"}
    else:
        raise HTTPException(status_code=400, detail="Incorrect password")

@app.post("/api/logout")
def logout(response: Response):
    response.delete_cookie("session_token")
    return {"status": "success"}

# 获取当前文件所在目录的绝对路径
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

# 挂载静态文件目录 (用于后续的前端页面)
if not os.path.exists(STATIC_DIR):
    os.makedirs(STATIC_DIR)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.get("/", include_in_schema=False)
async def index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))

@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    favicon_path = os.path.join(STATIC_DIR, "favicon.ico")
    if os.path.exists(favicon_path):
        return FileResponse(favicon_path)
    return FileResponse(os.path.join(STATIC_DIR, "index.html")) # Fallback or 404

# 请求体模型
class StreamRequest(BaseModel):
    stream_id: str
    rtsp_url: str
    rtmp_url: str

class DiscoveryRequest(BaseModel):
    username: str = "admin"
    password: str = "123456"
    rtmp_server: str

class WifiConnectRequest(BaseModel):
    ssid: str
    password: str

class OnvifBaseRequest(BaseModel):
    ip: str
    port: int = 80
    username: str = "admin"
    password: str = "admin"

class OnvifDetectRequest(OnvifBaseRequest):
    pass

class OnvifPtzRequest(OnvifBaseRequest):
    profileToken: str

class OnvifPtzMoveRequest(OnvifPtzRequest):
    pan: float = 0.0
    tilt: float = 0.0
    zoom: float = 0.0
    timeout: int = 10

class OnvifPtzPresetRequest(OnvifPtzRequest):
    presetToken: str

@app.post("/api/onvif/detect", dependencies=[Depends(verify_session)])
def onvif_detect(req: OnvifDetectRequest):
    try:
        controller = OnvifController(req.ip, req.port, req.username, req.password)
        controller.initialize()
        profiles = controller.profiles
        
        # Get Stream URI and Snapshot URI for the first profile
        main_stream_url = ""
        snapshot_url = ""
        if profiles:
            token = profiles[0]['token']
            try:
                main_stream_url = controller.get_stream_uri(token)
            except:
                pass
            try:
                snapshot_url = controller.get_snapshot_uri(token)
            except:
                pass
                
        return {
            "profiles": profiles,
            "mainStreamUrl": main_stream_url,
            "snapshotUrl": snapshot_url,
            "ptzEnabled": bool(controller.ptz_url)
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/onvif/ptz/continuous-move", dependencies=[Depends(verify_session)])
def onvif_ptz_continuous_move(req: OnvifPtzMoveRequest):
    try:
        controller = OnvifController(req.ip, req.port, req.username, req.password)
        controller.initialize() # Need to init to get PTZ URL
        controller.ptz_continuous_move(req.profileToken, req.pan, req.tilt, req.zoom, req.timeout)
        return {"status": "success"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/onvif/ptz/absolute-move", dependencies=[Depends(verify_session)])
def onvif_ptz_absolute_move(req: OnvifPtzMoveRequest):
    try:
        controller = OnvifController(req.ip, req.port, req.username, req.password)
        controller.initialize()
        controller.ptz_absolute_move(req.profileToken, req.pan, req.tilt, req.zoom)
        return {"status": "success"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/onvif/ptz/relative-move", dependencies=[Depends(verify_session)])
def onvif_ptz_relative_move(req: OnvifPtzMoveRequest):
    try:
        controller = OnvifController(req.ip, req.port, req.username, req.password)
        controller.initialize()
        controller.ptz_relative_move(req.profileToken, req.pan, req.tilt, req.zoom)
        return {"status": "success"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/onvif/ptz/stop", dependencies=[Depends(verify_session)])
def onvif_ptz_stop(req: OnvifPtzRequest):
    try:
        controller = OnvifController(req.ip, req.port, req.username, req.password)
        controller.initialize()
        controller.ptz_stop(req.profileToken)
        return {"status": "success"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/onvif/ptz/goto-preset", dependencies=[Depends(verify_session)])
def onvif_ptz_goto_preset(req: OnvifPtzPresetRequest):
    try:
        controller = OnvifController(req.ip, req.port, req.username, req.password)
        controller.initialize()
        controller.goto_preset(req.profileToken, req.presetToken)
        return {"status": "success"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/onvif/ptz/presets", dependencies=[Depends(verify_session)])
def onvif_get_presets(ip: str, port: int, username: str, password: str, profileToken: str):
    try:
        controller = OnvifController(ip, port, username, password)
        controller.initialize()
        presets = controller.get_presets(profileToken)
        return presets
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/onvif/snapshot", dependencies=[Depends(verify_session)])
def onvif_snapshot_proxy(url: str):
    """Proxy the snapshot image to avoid CORS and auth issues"""
    try:
        # Handle authentication if embedded in URL
        # requests handles http://user:pass@host/ automatically
        resp = requests.get(url, timeout=5)
        return Response(content=resp.content, media_type="image/jpeg")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/discover", dependencies=[Depends(verify_session)])
def discover_devices_api(req: DiscoveryRequest):
    """扫描局域网设备并生成配置"""
    devices = send_probe(timeout=2)
    results = []
    
    for dev in devices:
        ip = dev['ip']
        # 自动生成 ID: cam_192_168_1_100
        safe_ip = ip.replace('.', '_')
        stream_id = f"cam_{safe_ip}"
        
        real_name = dev['name']
        real_rtsp = None
        
        # 验证设备是否为有效的 ONVIF 设备
        is_valid_device = False
        
        # 尝试连接设备获取详细信息
        try:
            port = 80
            if dev.get('service_url'):
                parsed = urlparse(dev['service_url'])
                if parsed.port:
                    port = parsed.port
            
            # 尝试连接
            ctrl = OnvifController(ip, port, req.username, req.password)
            
            # 1. 尝试初始化 (GetCapabilities)
            # 如果连接失败(超时/拒绝)，说明不是 ONVIF 设备或端口不对
            # 如果是 401，说明是 ONVIF 设备但密码错误，也算有效设备
            try:
                ctrl.initialize()
                is_valid_device = True
            except Exception as e:
                err_msg = str(e)
                if "401" in err_msg or "Unauthorized" in err_msg:
                    is_valid_device = True # 认证失败也是设备
                    real_name = f"{real_name} (Auth Failed)"
                elif "404" in err_msg:
                    # 可能是 ONVIF 服务路径不对，但端口是通的
                    # 暂时认为是无效，除非我们能探测正确的路径
                    pass
                else:
                    print(f"Device {ip} check failed: {e}")
            
            if is_valid_device:
                # 获取设备信息 (如果已认证)
                try:
                    info = ctrl.get_device_info()
                    manu = info.get('manufacturer', '')
                    model = info.get('model', '')
                    if manu or model:
                        real_name = f"{manu} {model}".strip()
                except:
                    pass
                    
                # 获取流地址
                try:
                    if ctrl.profiles:
                        token = ctrl.profiles[0]['token']
                        real_rtsp = ctrl.get_stream_uri(token)
                except:
                    pass
                
        except Exception as e:
            print(f"Discovery enrichment failed for {ip}: {e}")

        # 如果无法验证为 ONVIF 设备，则跳过 (解决 192.168.0.132 问题)
        if not is_valid_device:
            continue

        # 猜测 RTSP 地址 (如果获取失败)
        rtsp_url = real_rtsp if real_rtsp else guess_rtsp_url(ip, req.username, req.password, real_name)
        
        # 生成 RTMP 地址
        # 确保 rtmp_server 结尾没有 /
        base_rtmp = req.rtmp_server.rstrip('/')
        rtmp_url = f"{base_rtmp}/{stream_id}"
        
        results.append({
            "ip": ip,
            "name": real_name,
            "stream_id": stream_id,
            "rtsp_url": rtsp_url,
            "rtmp_url": rtmp_url
        })
        
    return results

@app.post("/api/stream/start", dependencies=[Depends(verify_session)])
def start_stream_api(req: StreamRequest):
    """启动推流任务"""
    success, msg = stream_manager.start_stream(req.stream_id, req.rtsp_url, req.rtmp_url)
    if not success:
        raise HTTPException(status_code=400, detail=msg)
    return {"status": "success", "message": msg}

@app.post("/api/stream/stop/{stream_id}", dependencies=[Depends(verify_session)])
def stop_stream_api(stream_id: str):
    """停止推流任务"""
    if stream_manager.stop_stream(stream_id):
        return {"status": "success"}
    raise HTTPException(status_code=404, detail="Stream not found")

@app.get("/api/stats", dependencies=[Depends(verify_session)])
def stats_api():
    """获取系统状态"""
    return get_system_status()

@app.get("/api/streams", dependencies=[Depends(verify_session)])
def list_streams_api():
    """获取当前活跃流列表"""
    result = {}
    for sid, proc in stream_manager.processes.items():
        info = stream_manager.stream_info.get(sid, {})
        result[sid] = {
            "running": (proc.poll() is None),
            "rtsp": info.get("rtsp"),
            "rtmp": info.get("rtmp")
        }
    return result

@app.post("/api/upload/logo", dependencies=[Depends(verify_session)])
async def upload_logo(file: UploadFile = File(...)):
    try:
        file_location = os.path.join(STATIC_DIR, "logo.png")
        with open(file_location, "wb+") as file_object:
            shutil.copyfileobj(file.file, file_object)
        return {"info": f"file '{file.filename}' saved at '{file_location}'"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/wifi/scan", dependencies=[Depends(verify_session)])
def scan_wifi():
    try:
        # Run nmcli command
        cmd = ["nmcli", "-t", "-f", "SSID,SIGNAL,SECURITY,BARS,ACTIVE", "dev", "wifi", "list"]
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode != 0:
            raise Exception(result.stderr or "Scan failed")
            
        networks = []
        seen_ssids = set()
        for line in result.stdout.strip().split('\n'):
            if not line: continue
            # Split by : but respect escaped \:
            parts = re.split(r'(?<!\\):', line)
            # Unescape parts
            parts = [p.replace(r'\:', ':') for p in parts]
            
            if len(parts) >= 5:
                ssid = parts[0]
                if not ssid: continue # Skip hidden networks
                if ssid in seen_ssids: continue # Deduplicate
                seen_ssids.add(ssid)
                
                networks.append({
                    "ssid": ssid,
                    "signal": parts[1],
                    "security": parts[2],
                    "bars": parts[3],
                    "active": parts[4] == 'yes'
                })
        return networks
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/wifi/connect", dependencies=[Depends(verify_session)])
def connect_wifi(req: WifiConnectRequest):
    try:
        # nmcli dev wifi connect <ssid> password <password>
        cmd = ["nmcli", "dev", "wifi", "connect", req.ssid, "password", req.password]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode != 0:
            raise Exception(result.stderr or "Connection failed")
        return {"status": "success", "message": f"Connected to {req.ssid}"}
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=408, detail="Connection timed out")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/wifi/status", dependencies=[Depends(verify_session)])
def wifi_status():
    try:
        cmd = ["nmcli", "-t", "-f", "GENERAL.STATE,IP4.ADDRESS,GENERAL.CONNECTION", "dev", "show", "wlan0"]
        result = subprocess.run(cmd, capture_output=True, text=True)
        info = {}
        for line in result.stdout.strip().split('\n'):
            if ':' in line:
                # Split only on first colon
                parts = line.split(':', 1)
                if len(parts) == 2:
                    # Unescape value
                    val = parts[1].replace(r'\:', ':')
                    info[parts[0]] = val
        
        state = info.get("GENERAL.STATE", "")
        
        # Find IP address (handle IP4.ADDRESS or IP4.ADDRESS[1])
        ip = info.get("IP4.ADDRESS", "")
        if not ip:
            for k, v in info.items():
                if k.startswith("IP4.ADDRESS"):
                    ip = v
                    break
        
        # Remove CIDR prefix if present (e.g. 192.168.1.100/24 -> 192.168.1.100)
        if ip and '/' in ip:
            ip = ip.split('/')[0]

        return {
            "connected": "connected" in state and "disconnected" not in state,
            "ip": ip,
            "ssid": info.get("GENERAL.CONNECTION", ""),
            "state": state
        }
    except Exception as e:
        return {"connected": False, "error": str(e)}

# 注册退出清理函数：确保 Python 退出时杀掉所有 FFmpeg 进程
@atexit.register
def cleanup():
    print("Shutting down, stopping all streams...")
    stream_manager.stop_all()

if __name__ == "__main__":
    # 监听所有 IP，端口 8000
    uvicorn.run(app, host="0.0.0.0", port=8000)
