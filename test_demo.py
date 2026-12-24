"""Thử nghiệm tự động (tắt server đang chạy trước): python test_demo.py"""
import json, os, socket, subprocess, sys, time, xmlrpc.client
from common import Conn, HOST, UDP_PORT, RPC_PORT

def start():
    p = subprocess.Popen([sys.executable, "server.py"], stdout=subprocess.DEVNULL)
    time.sleep(1)
    return p

def udp(i):
    s = dict(car="XE01", speed=60 + i, temp=90, fuel=80 - i * 0.16, tyre=32, odo=i)
    socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(json.dumps(s).encode(), (HOST, UDP_PORT))
    time.sleep(0.05)

def nothing(c):
    try:
        c.recv(1)
        return False
    except OSError:
        return True

def check(label, ok):
    print("ĐẠT " if ok else "LỖI ", label)
    assert ok

if os.path.exists("center.db"):
    os.remove("center.db")
server = start()
try:
    a = Conn("A", ["alert"], durable=True)
    b = Conn("B", ["alert"], durable=True)
    car = Conn("XE01")
    time.sleep(0.3)
    car.send(type="maintenance", car="XE01", issue="thay dầu")
    check("TCP: nhận xác nhận bảo dưỡng", car.recv(3)["type"] == "ack")
    for i in range(11):
        udp(i)
    r = xmlrpc.client.ServerProxy(f"http://{HOST}:{RPC_PORT}")
    res = (r.average_speed("XE01"), r.fuel_consumption("XE01"), r.eta_minutes("XE01", 130))
    print("     RPC:", res)
    check("UDP + RPC: kết quả đúng", res == (65.0, 8.0, 120.0))
    car.send(type="publish", topic="alert", data={"car": "XE01", "text": "quá nhiệt"})
    check("Pub/Sub: cả A và B nhận cảnh báo", all(x.recv(3)["data"]["text"] == "quá nhiệt" for x in (a, b)))
    b.close()
    time.sleep(0.3)
    car.send(type="publish", topic="alert", data={"car": "XE01", "text": "lốp non"})
    a.recv(3)
    b = Conn("B", ["alert"], durable=True)
    check("Pub/Sub: B kết nối lại nhận cảnh báo đã lỡ", b.recv(3)["data"]["text"] == "lốp non")
    car.close()
    time.sleep(0.3)
    a.send(type="direct", to="XE01", text="tạm thời", persistent=False)
    check("Tạm thời: bên nhận offline thì huỷ", "huỷ" in a.recv(3)["text"])
    a.send(type="direct", to="XE01", text="bền vững", persistent=True)
    check("Bền vững: lưu vào hàng đợi", "hàng đợi" in a.recv(3)["text"])
    server.terminate(); server.wait()
    udp(99)   # gửi khi server tắt
    server = start()
    car = Conn("XE01")
    check("Bền vững: còn sau khi server khởi động lại", car.recv(3)["text"] == "bền vững")
    check("Tạm thời: không được gửi lại", nothing(car))
    try:
        xmlrpc.client.ServerProxy(f"http://{HOST}:{RPC_PORT}").average_speed("XE01")
        lost = False
    except xmlrpc.client.Fault:
        lost = True
    check("UDP: gói gửi lúc server tắt bị mất", lost)
finally:
    server.terminate()
