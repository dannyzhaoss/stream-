import subprocess
import logging
import shlex
import json
import os
import time
import threading
import psutil

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("StreamManager")

CONFIG_FILE = "streams.json"

class StreamManager:
    def __init__(self):
        self.processes = {} # {stream_id: subprocess.Popen}
        self.stream_info = {} # {stream_id: {"rtsp": str, "rtmp": str, "enabled": bool}}
        # Meta info per stream for health checks
        # {stream_id: {"psutil_proc": psutil.Process, "idle_start": float, "log_path": str}}
        self.process_meta = {}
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

        # Ensure log directory exists
        logs_dir = os.path.join(os.path.dirname(__file__), '..', 'logs')
        logs_dir = os.path.abspath(logs_dir)
        try:
            os.makedirs(logs_dir, exist_ok=True)
        except Exception:
            pass

        log_path = os.path.join(logs_dir, f"{stream_id}.log")

        try:
            # 启动子进程，并将 stderr 写入到单独日志，便于健康检查
            logfile = open(log_path, 'a+', buffering=1)
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=logfile,
                bufsize=1
            )

            # store process and meta
            self.processes[stream_id] = process
            try:
                pproc = psutil.Process(process.pid)
            except Exception:
                pproc = None
            self.process_meta[stream_id] = {
                'psutil_proc': pproc,
                'idle_start': None,
                'log_path': log_path
            }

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
            now = time.time()
            with self.lock:
                for stream_id, info in list(self.stream_info.items()):
                    if not info.get("enabled"):
                        continue

                    proc = self.processes.get(stream_id)

                    # If process is missing or exited, restart immediately
                    if not proc or proc.poll() is not None:
                        logger.warning(f"Stream {stream_id} died or not running, restarting...")
                        self._start_process(stream_id)
                        continue

                    # Process appears running; perform liveness checks
                    meta = self.process_meta.get(stream_id, {})
                    pproc = meta.get('psutil_proc')
                    log_path = meta.get('log_path')

                    # 1) Check recent stderr log update
                    log_active = False
                    try:
                        if log_path and os.path.exists(log_path):
                            mtime = os.path.getmtime(log_path)
                            if now - mtime < 20:  # log written within 20s
                                log_active = True
                    except Exception:
                        log_active = False

                    # 2) Check CPU activity
                    cpu_active = False
                    try:
                        if pproc and pproc.is_running():
                            # cpu_percent with interval=None returns a value since last call
                            cpu = pproc.cpu_percent(interval=None)
                            # treat >0.5% as active
                            if cpu and cpu > 0.5:
                                cpu_active = True
                    except Exception:
                        cpu_active = True

                    # Determine idle state
                    active = log_active or cpu_active
                    if active:
                        # reset idle timer
                        meta['idle_start'] = None
                    else:
                        # start idle timer if not set
                        if not meta.get('idle_start'):
                            meta['idle_start'] = now
                        else:
                            idle_for = now - meta['idle_start']
                            # If idle for too long, restart process
                            if idle_for > 25:  # seconds
                                logger.warning(f"Stream {stream_id} appears stalled (idle {int(idle_for)}s), restarting...")
                                # Clean up existing process
                                try:
                                    proc.terminate()
                                except Exception:
                                    pass
                                try:
                                    proc.kill()
                                except Exception:
                                    pass
                                # Remove from dicts
                                try:
                                    del self.processes[stream_id]
                                except KeyError:
                                    pass
                                try:
                                    del self.process_meta[stream_id]
                                except KeyError:
                                    pass
                                # Restart
                                self._start_process(stream_id)
                                continue

# 单例模式
stream_manager = StreamManager()

