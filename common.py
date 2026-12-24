"""Cấu hình và hàm dùng chung. Giao thức TCP: mỗi thông điệp là 1 dòng JSON."""
import json, os, socket

HOST = os.getenv("VM_HOST", "127.0.0.1")
TCP_PORT, UDP_PORT, RPC_PORT = 5000, 5001, 5002

class Conn:
    def __init__(self, name=None, topics=(), durable=False):
        self.sock = socket.create_connection((HOST, TCP_PORT), timeout=5)
        self.sock.settimeout(None)
        self.file = self.sock.makefile("r", encoding="utf-8")
        if name:
            self.send(type="hello", name=name, topics=list(topics), durable=durable)

    def send(self, **msg):
        self.sock.sendall((json.dumps(msg, ensure_ascii=False) + "\n").encode())

    def recv(self, timeout=None):
        self.sock.settimeout(timeout)
        line = self.file.readline()
        if not line:
            raise ConnectionError("mất kết nối")
        msg = json.loads(line)
        if "qid" in msg:                 # xác nhận đã nhận thông điệp bền vững
            self.send(type="msg_ack", qid=msg["qid"])
        return msg

    def close(self):
        self.file.close()
        self.sock.close()
