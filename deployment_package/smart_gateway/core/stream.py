import subprocess
import logging
import shlex
import json
import os
import time
import threading

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("StreamManager")

CONFIG_FILE = "streams.json"

class StreamManager:
    def __init__(self):
        self.processes = {} # {stream_id: subprocess.Popen}
        self.stream_info = {} # {stream_id: {"rtsp": str, "rtmp": str, "enabled": bool}}
        self.lock = threading.Lock()
        
        # 加载配置
        self.load_config()
        
        # 启动守护线程
        self.running = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()

    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r') as f:
                    self.stream_info = json.load(f)
                logger.info(f"Loaded {len(self.stream_info)} streams from config")
            except Exception as e:
                logger.error(f"Failed to load config: {e}")

    def save_config(self):
        try:
            with open(CONFIG_FILE, 'w') as f:
                json.dump(self.stream_info, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save config: {e}")

    def get_ffmpeg_cmd(self, rtsp_url, rtmp_url):
        """
        生成 H.264 极速透传命令
        """
        return [
            "ffmpeg",
            "-hide_banner", "-loglevel", "error",
            "-fflags", "nobuffer",        # 禁用输入缓存，降低延迟
            "-rtsp_transport", "tcp",     # 强制 TCP 防止丢包花屏
            "-i", rtsp_url,
            "-c", "copy",                 # 核心：音视频直接复制 (Copy模式)
            "-f", "flv",                  # 输出为 FLV/RTMP 格式
            rtmp_url
        ]

    def start_stream(self, stream_id: str, rtsp_url: str, rtmp_url: str):
        """启动推流进程"""
        with self.lock:
            # 更新配置
            self.stream_info[stream_id] = {
                "rtsp": rtsp_url, 
                "rtmp": rtmp_url,
                "enabled": True
            }
            self.save_config()
            
            return self._start_process(stream_id)

    def _start_process(self, stream_id):
        """内部启动进程方法 (不涉及配置保存)"""
        info = self.stream_info.get(stream_id)
        if not info or not info.get("enabled"):
            return False, "Stream disabled or not found"

        # 检查是否已存在且运行中
        if stream_id in self.processes:
            proc = self.processes[stream_id]
            if proc.poll() is None:
                return True, f"Stream {stream_id} is already running"
            else:
                # 清理僵尸
                del self.processes[stream_id]

        cmd = self.get_ffmpeg_cmd(info['rtsp'], info['rtmp'])
        logger.info(f"Starting stream {stream_id}: {' '.join(cmd)}")
        
        try:
            # 启动子进程
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            self.processes[stream_id] = process
            return True, f"Started PID {process.pid}"
        except Exception as e:
            logger.error(f"Failed to start stream {stream_id}: {e}")
            return False, str(e)

    def stop_stream(self, stream_id: str):
        """停止指定推流"""
        with self.lock:
            if stream_id in self.stream_info:
                # 标记为禁用，防止守护线程重启
                self.stream_info[stream_id]['enabled'] = False
                self.save_config()
            
            return self._stop_process(stream_id)

    def _stop_process(self, stream_id):
        if stream_id in self.processes:
            proc = self.processes[stream_id]
            if proc.poll() is None:
                logger.info(f"Stopping stream {stream_id} (PID {proc.pid})")
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
            del self.processes[stream_id]
            return True
        return False

    def stop_all(self):
        """停止所有推流 (用于程序退出时)"""
        self.running = False
        ids = list(self.processes.keys())
        for stream_id in ids:
            self._stop_process(stream_id)

    def _monitor_loop(self):
        """守护线程：自动重启意外退出的流"""
        while self.running:
            time.sleep(5)
            with self.lock:
                for stream_id, info in self.stream_info.items():
                    if info.get("enabled"):
                        # 如果应该运行但没有运行 (或已退出)
                        if stream_id not in self.processes or self.processes[stream_id].poll() is not None:
                            logger.warning(f"Stream {stream_id} died or not running, restarting...")
                            self._start_process(stream_id)

# 单例模式
stream_manager = StreamManager()

