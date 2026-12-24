"""Bảng giám sát thời gian thực / bên đăng ký cảnh báo.
python monitor.py TRUNGTAM            (bảng dữ liệu + cảnh báo)
python monitor.py CUUHO --alerts      (chỉ nhận cảnh báo)"""
import os, sys, time
from common import Conn

name = sys.argv[1] if len(sys.argv) > 1 else "TRUNGTAM"
dashboard = "--alerts" not in sys.argv
topics = ["alert"] + (["telemetry"] if dashboard else [])
cars, logs = {}, []
os.system("")   # bật mã ANSI trên Windows
while True:
    try:
        c = Conn(name, topics, durable=True)
        print(name, "đã đăng ký:", topics)
        while True:
            m = c.recv()
            if m.get("topic") == "telemetry":
                cars[m["data"]["car"]] = m["data"]
            else:
                d = m.get("data", m)
                logs.append(f"{time.strftime('%H:%M:%S')} {d.get('car', d.get('from'))}: {d['text']}")
                if not dashboard:
                    print(logs[-1])
            if dashboard:
                print("\033[2J\033[H" + f"{'XE':8}{'km/h':>7}{'°C':>7}{'Xăng%':>8}{'Lốp psi':>9}")
                for k, s in cars.items():
                    print(f"{k:8}{s['speed']:7}{s['temp']:7}{s['fuel']:8.1f}{s['tyre']:9}")
                print("\nCẢNH BÁO:", *logs[-5:], sep="\n")
    except KeyboardInterrupt:
        break
    except (OSError, ValueError):
        print("Mất kết nối, thử lại sau 2 giây...")
        time.sleep(2)
