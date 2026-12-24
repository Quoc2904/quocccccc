"""Gửi thông báo: python send.py XE01 "nội dung" [--persist]"""
import sys
from common import Conn

if len(sys.argv) < 3:
    sys.exit(__doc__)
c = Conn()
c.send(type="direct", to=sys.argv[1], text=sys.argv[2], persistent="--persist" in sys.argv)
print(c.recv(5)["text"])
c.close()
