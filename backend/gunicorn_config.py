import os
import multiprocessing

# 基础配置
port = int(os.environ.get('PORT', 5000))
bind = f"0.0.0.0:{port}"
workers = max(1, multiprocessing.cpu_count() * 2 + 1)
worker_class = "gevent"
worker_connections = 1000
timeout = 120
keepalive = 5

# 进程名称
proc_name = "family-education-app"

# 日志配置
accesslog = "-"  # 输出到标准输出
errorlog = "-"   # 输出到标准错误
loglevel = "info"

# 调试设置（生产环境设为False）
debug = False
reload = False

# 预加载应用（提高性能）
preload_app = True

# 最大请求数（防止内存泄漏）
max_requests = 1000
max_requests_jitter = 50

def on_starting(server):
    """服务器启动时的钩子函数"""
    print("[Gunicorn] 服务器正在启动...")

def on_exit(server):
    """服务器退出时的钩子函数"""
    print("[Gunicorn] 服务器正在退出...")
