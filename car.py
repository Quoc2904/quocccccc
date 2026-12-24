"""Ô tô (Client): python car.py XE01"""
import json, random, socket, sys, threading, time, xmlrpc.client
from common import Conn, HOST, UDP_PORT, RPC_PORT

car = sys.argv[1] if len(sys.argv) > 1 else "XE01"
conn = None

def network():
    """Giữ kết nối TCP, tự kết nối lại khi Server khởi động lại."""
    global conn
    while True:
        try:
            conn = Conn(car)
            print("Đã kết nối trung tâm")
            while True:
                m = conn.recv()
                print(f"\n>> {m.get('from', 'Trung tâm')}: {m.get('text')}")
        except (OSError, ValueError):
            conn = None
            time.sleep(2)

def send(**msg):
    try:
        conn.send(**msg)
    except (AttributeError, OSError):
        print("Chưa kết nối được Server, hãy thử lại")

def sensors():
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    speed, temp, fuel, tyre, odo, warned = 60.0, 85.0, 80.0, 32.0, 0.0, set()
    while True:
        speed = min(120, max(20, speed + random.uniform(-5, 5)))
        temp = min(110, max(70, temp + random.uniform(-2, 2.3)))
        km = speed / 60              # 1 giây thực = 1 phút mô phỏng
        odo += km
        fuel = max(0, fuel - km * 8 / 100 / 50 * 100)
        tyre = max(25, tyre - random.uniform(0, 0.03))
        data = dict(car=car, speed=round(speed, 1), temp=round(temp, 1),
                    fuel=round(fuel, 3), tyre=round(tyre, 2), odo=round(odo, 3))
        try:
            udp.sendto(json.dumps(data).encode(), (HOST, UDP_PORT))
        except OSError:
            pass
        for key, bad, text in (("temp", temp > 100, "Động cơ quá nhiệt"),
                               ("fuel", fuel < 15, "Sắp hết nhiên liệu"),
                               ("tyre", tyre < 28, "Áp suất lốp thấp")):
            if bad and key not in warned and conn:
                send(type="publish", topic="alert", data={"car": car, "text": text})
                warned.add(key)
            elif not bad:
                warned.discard(key)
        time.sleep(1)

threading.Thread(target=network, daemon=True).start()
threading.Thread(target=sensors, daemon=True).start()
rpc = xmlrpc.client.ServerProxy(f"http://{HOST}:{RPC_PORT}")
print("Lệnh: bd <nội dung> | rpc <số km> | cb <cảnh báo> | q")
while True:
    cmd, _, arg = input().strip().partition(" ")
    if cmd == "q":
        break
    elif cmd == "bd" and arg:
        send(type="maintenance", car=car, issue=arg)
    elif cmd == "cb" and arg:
        send(type="publish", topic="alert", data={"car": car, "text": arg})
    elif cmd == "rpc":
        try:
            print("Tốc độ TB:", rpc.average_speed(car), "km/h")
            print("Tiêu thụ:", rpc.fuel_consumption(car), "L/100km")
            print("Thời gian dự kiến:", rpc.eta_minutes(car, float(arg or 100)), "phút")
        except (OSError, ValueError, xmlrpc.client.Fault) as e:
            print("Lỗi RPC:", e)
