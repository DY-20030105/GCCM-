"""
公网部署工具 — 让水泥毯数据库系统被团队其他人访问
支持三种模式:
  1. 局域网共享 (默认) — 同WiFi/网络下其他人直接访问
  2. ngrok 公网隧道 — 生成临时公网URL，任何人可访问
  3. Cloudflare Tunnel — 更稳定的公网方案

用法:
  python deploy.py              # 局域网模式 + 显示URL
  python deploy.py --ngrok      # ngrok 公网隧道模式
  python deploy.py --port 8502  # 指定端口
"""

import subprocess
import sys
import os
import socket
import platform
import argparse

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PORT = 8501


# ============================================================
# 网络工具函数
# ============================================================

def get_local_ip():
    """获取本机局域网IP"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def get_public_ip():
    """获取公网IP（如果存在）"""
    try:
        resp = __import__('requests').get("https://api.ipify.org?format=json", timeout=5)
        return resp.json().get("ip", "未知")
    except Exception:
        return "未知（可能在内网环境）"


def check_port_open(port):
    """检查端口是否可用"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("0.0.0.0", port))
        sock.close()
        return True
    except OSError:
        return False


# ============================================================
# 启动模式
# ============================================================

def launch_lan_mode(port=DEFAULT_PORT):
    """局域网共享模式"""
    local_ip = get_local_ip()

    print("\n" + "=" * 60)
    print("  🌐 水泥毯数据库系统 — 局域网共享模式")
    print("=" * 60)
    print(f"\n  📍 本机访问:   http://localhost:{port}")
    print(f"  📡 局域网访问: http://{local_ip}:{port}")
    print(f"\n  💡 同一WiFi/局域网下的其他设备可直接访问局域网地址")
    print(f"  ⚠️  如果其他人无法访问，请检查防火墙设置")
    print(f"\n  启动中...\n")

    # 使用当前 Python 启动 Streamlit
    python_exe = sys.executable
    cmd = [
        python_exe, "-m", "streamlit", "run",
        os.path.join(PROJECT_DIR, "app.py"),
        "--server.port", str(port),
        "--server.address", "0.0.0.0",       # 监听所有接口
        "--server.headless", "true",
        "--server.enableCORS", "false",
        "--server.enableXsrfProtection", "false",
        "--browser.serverAddress", local_ip,
    ]
    subprocess.run(cmd)


def launch_ngrok_mode(port=DEFAULT_PORT, ngrok_auth=""):
    """ngrok 公网隧道模式"""
    print("\n" + "=" * 60)
    print("  🌍 水泥毯数据库系统 — ngrok 公网隧道模式")
    print("=" * 60)

    # 检查 ngrok 是否安装
    ngrok_installed = False
    for path in ["ngrok", "./ngrok", "ngrok.exe"]:
        try:
            result = subprocess.run([path, "version"], capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                ngrok_path = path
                ngrok_installed = True
                print(f"  ✅ 找到 ngrok: {path}")
                break
        except Exception:
            continue

    if not ngrok_installed:
        print("\n  ❌ 未找到 ngrok，请先安装:")
        print("     1. 下载 ngrok: https://ngrok.com/download")
        print("     2. 注册账号: https://dashboard.ngrok.com/signup")
        print("     3. 获取 authtoken: https://dashboard.ngrok.com/get-started/your-authtoken")
        print("     4. 配置: ngrok config add-authtoken <your_token>")
        print("\n  💡 或使用局域网模式: python deploy.py")
        return

    # 先启动 Streamlit
    local_ip = get_local_ip()
    python_exe = sys.executable
    streamlit_cmd = [
        python_exe, "-m", "streamlit", "run",
        os.path.join(PROJECT_DIR, "app.py"),
        "--server.port", str(port),
        "--server.address", "0.0.0.0",
        "--server.headless", "true",
        "--server.enableCORS", "false",
        "--server.enableXsrfProtection", "false",
    ]

    print(f"\n  📍 本地: http://localhost:{port}")
    print(f"  📡 局域网: http://{local_ip}:{port}")
    print(f"\n  ⏳ 正在启动 Streamlit + ngrok 隧道...\n")

    # 启动 Streamlit
    streamlit_proc = subprocess.Popen(streamlit_cmd)

    # 等待 Streamlit 就绪
    import time
    time.sleep(3)

    # 启动 ngrok
    ngrok_cmd = [ngrok_path, "http", str(port), "--log=stdout"]
    if ngrok_auth:
        ngrok_cmd.extend(["--authtoken", ngrok_auth])

    print("  🚀 ngrok 隧道启动中...")
    print("  📋 等待 ngrok 输出公网 URL...\n")
    subprocess.run(ngrok_cmd)


def launch_quick_share(port=DEFAULT_PORT):
    """快速分享 — 自动检测最佳模式"""
    public_ip = get_public_ip()
    local_ip = get_local_ip()

    print("\n" + "=" * 60)
    print("  🌐 水泥毯综合数据库 — 分享访问")
    print("=" * 60)
    print(f"\n  📍 本机: http://localhost:{port}")
    print(f"  📡 局域网: http://{local_ip}:{port}")

    if public_ip and public_ip != "未知（可能在内网环境）":
        print(f"  🌍 公网IP: http://{public_ip}:{port}")
        print(f"  ⚠️  公网访问需在路由器配置端口转发 {port} → {local_ip}:{port}")

    print(f"\n  💡 快速分享给团队:")
    print(f"     - 同WiFi: 直接访问局域网地址")
    print(f"     - 远程访问: python deploy.py --ngrok")
    print(f"     - 企业部署: 联系IT配置反向代理\n")

    # 启动
    python_exe = sys.executable
    cmd = [
        python_exe, "-m", "streamlit", "run",
        os.path.join(PROJECT_DIR, "app.py"),
        "--server.port", str(port),
        "--server.address", "0.0.0.0",
        "--server.headless", "true",
        "--server.enableCORS", "false",
        "--server.enableXsrfProtection", "false",
    ]
    subprocess.run(cmd)


# ============================================================
# 主入口
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description="水泥毯数据库系统 — 公网部署工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python deploy.py                    # 局域网共享
  python deploy.py --ngrok            # 生成公网URL
  python deploy.py --share            # 快速分享（自动检测）
  python deploy.py --port 8502        # 指定端口
  python deploy.py --ngrok --port 80  # ngrok + 80端口
        """
    )
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"端口号 (默认: {DEFAULT_PORT})")
    parser.add_argument("--ngrok", action="store_true", help="使用 ngrok 创建公网隧道")
    parser.add_argument("--share", action="store_true", help="快速分享模式")
    parser.add_argument("--ngrok-token", type=str, default="", help="ngrok authtoken（可选）")

    args = parser.parse_args()

    if not check_port_open(args.port):
        print(f"❌ 端口 {args.port} 已被占用，请使用 --port 指定其他端口")
        sys.exit(1)

    if args.ngrok:
        launch_ngrok_mode(args.port, args.ngrok_token)
    elif args.share:
        launch_quick_share(args.port)
    else:
        launch_lan_mode(args.port)


if __name__ == "__main__":
    main()
