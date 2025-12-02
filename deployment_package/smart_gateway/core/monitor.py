import psutil
import time
from collections import deque
from core.stream import stream_manager

# Global state for network speed calculation
_last_net_io = None
_last_time = 0
_cached_speed_sent = 0.0
_cached_speed_recv = 0.0

# CPU Moving Average (Store last 60 samples)
# If polled every 5s, this represents a 5-minute window
_cpu_history = deque(maxlen=60)

def get_system_status():
    """
    获取系统资源使用情况及推流容量估算
    """
    global _last_net_io, _last_time, _cached_speed_sent, _cached_speed_recv, _cpu_history

    # 获取网络 IO (自开机以来的累计值)
    net = psutil.net_io_counters()
    now = time.time()

    # Calculate Network Speed
    if _last_net_io is None:
        _last_net_io = net
        _last_time = now
    else:
        dt = now - _last_time
        # Update speed if more than 0.5s has passed to ensure accuracy
        if dt >= 0.5:
            sent_delta = net.bytes_sent - _last_net_io.bytes_sent
            recv_delta = net.bytes_recv - _last_net_io.bytes_recv
            
            _cached_speed_sent = sent_delta / dt
            _cached_speed_recv = recv_delta / dt
            
            _last_net_io = net
            _last_time = now
    
    # 获取 CPU 和 内存
    raw_cpu_percent = psutil.cpu_percent(interval=None)
    mem_percent = psutil.virtual_memory().percent
    
    # Update CPU history and calculate average
    _cpu_history.append(raw_cpu_percent)
    if len(_cpu_history) > 0:
        avg_cpu_percent = sum(_cpu_history) / len(_cpu_history)
    else:
        avg_cpu_percent = raw_cpu_percent

    # 统计 FFmpeg 进程消耗
    ffmpeg_cpu_sum = 0.0
    ffmpeg_count = 0
    
    # 遍历所有进程查找 ffmpeg
    # 注意：这可能比较耗时，如果进程很多的话。但在嵌入式网关上通常还好。
    for proc in psutil.process_iter(['name', 'cpu_percent']):
        try:
            if proc.info['name'] and 'ffmpeg' in proc.info['name']:
                # cpu_percent(interval=None) 返回的是上次调用以来的平均值，
                # 对于 process_iter 第一次调用可能不准，但在持续运行的服务中通常可用
                p_cpu = proc.info['cpu_percent']
                if p_cpu:
                    ffmpeg_cpu_sum += p_cpu
                    ffmpeg_count += 1
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            pass

    # 计算平均单路消耗
    # 如果没有流在跑，使用默认估算值 (保守估计 5% CPU 一路)
    avg_stream_cpu = 5.0 
    if ffmpeg_count > 0 and ffmpeg_cpu_sum > 0:
        avg_stream_cpu = ffmpeg_cpu_sum / ffmpeg_count
        # 避免异常低的值 (比如刚启动)
        if avg_stream_cpu < 1.0: 
            avg_stream_cpu = 1.0

    # 估算剩余容量
    # 设定安全水位为 85%
    SAFE_LIMIT = 85.0
    # Use the averaged CPU load for capacity planning to avoid jitter
    current_load = avg_cpu_percent
    available_cpu = SAFE_LIMIT - current_load
    
    if available_cpu <= 0:
        est_extra_streams = 0
    else:
        est_extra_streams = int(available_cpu / avg_stream_cpu)

    return {
        "cpu_percent": round(avg_cpu_percent, 1), # Return average to UI
        "raw_cpu_percent": raw_cpu_percent,       # Optional: raw value if needed
        "memory_percent": mem_percent,
        "net_sent_bytes": net.bytes_sent,
        "net_recv_bytes": net.bytes_recv,
        "net_speed_sent": _cached_speed_sent,
        "net_speed_recv": _cached_speed_recv,
        "active_streams": len(stream_manager.processes),
        "ffmpeg_cpu_total": round(ffmpeg_cpu_sum, 1),
        "avg_stream_cpu": round(avg_stream_cpu, 1),
        "est_extra_streams": est_extra_streams
    }
