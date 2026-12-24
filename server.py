"""Trung tâm: TCP (bảo dưỡng, thông điệp, pub/sub), UDP (cảm biến), XML-RPC."""
import asyncio, json, sqlite3, threading, time
from xmlrpc.server import SimpleXMLRPCServer
from common import TCP_PORT, UDP_PORT, RPC_PORT

BIND, TANK_LITERS = "0.0.0.0", 50
db = sqlite3.connect("center.db")
db.executescript("""
CREATE TABLE IF NOT EXISTS queue(id INTEGER PRIMARY KEY AUTOINCREMENT, target TEXT, body TEXT);
CREATE TABLE IF NOT EXISTS subs(name TEXT, topic TEXT, UNIQUE(name, topic));
CREATE TABLE IF NOT EXISTS maintenance(id INTEGER PRIMARY KEY AUTOINCREMENT, car TEXT, issue TEXT, time REAL);
""")
clients = {}   # tên -> (writer, tập topic đang đăng ký)
history = {}   # mã xe -> danh sách mẫu cảm biến

def write(writer, msg):
    writer.write((json.dumps(msg, ensure_ascii=False) + "\n").encode())

def deliver(name, msg, persistent):
    if persistent:   # lưu trước, chỉ xoá khi bên nhận xác nhận
        cur = db.execute("INSERT INTO queue(target, body) VALUES(?,?)", (name, json.dumps(msg)))
        db.commit()
        msg = {**msg, "qid": cur.lastrowid}
    if name in clients:
        write(clients[name][0], msg)
        return "đã gửi"
    return "đã lưu vào hàng đợi" if persistent else "bị huỷ (bên nhận offline)"

def publish(topic, data):
    msg = {"type": "event", "topic": topic, "data": data}
    durable = set()
    if topic == "alert":   # cảnh báo: bền vững với bên đăng ký durable
        durable = {r[0] for r in db.execute("SELECT name FROM subs WHERE topic=?", (topic,))}
    for name in durable:
        deliver(name, msg, True)
    for name, (writer, topics) in clients.items():
        if topic in topics and name not in durable:
            write(writer, msg)

async def handle_tcp(reader, writer):
    name = None
    try:
        while line := await reader.readline():
            m = json.loads(line)
            kind = m["type"]
            if kind == "hello":
                name = m["name"]
                clients[name] = (writer, set(m["topics"]))
                if m["durable"]:
                    for t in m["topics"]:
                        db.execute("INSERT OR IGNORE INTO subs VALUES(?,?)", (name, t))
                    db.commit()
                print(f"[+] {name} trực tuyến")
                for qid, body in db.execute("SELECT id, body FROM queue WHERE target=? ORDER BY id", (name,)).fetchall():
                    write(writer, {**json.loads(body), "qid": qid})
            elif kind == "msg_ack":
                db.execute("DELETE FROM queue WHERE id=? AND target=?", (m["qid"], name))
                db.commit()
            elif kind == "maintenance":
                cur = db.execute("INSERT INTO maintenance(car, issue, time) VALUES(?,?,?)",
                                 (m["car"], m["issue"], time.time()))
                db.commit()
                print(f"[BẢO DƯỠNG] {m['car']}: {m['issue']}")
                write(writer, {"type": "ack", "text": f"Đã tiếp nhận phiếu #{cur.lastrowid} của {m['car']}"})
            elif kind == "direct":
                status = deliver(m["to"], {"type": "direct", "from": name, "text": m["text"]}, m["persistent"])
                write(writer, {"type": "status", "text": status})
            elif kind == "publish":
                publish(m["topic"], m["data"])
            await writer.drain()
    except (ConnectionError, json.JSONDecodeError, KeyError) as e:
        print("Lỗi kết nối:", e)
    finally:
        if name in clients and clients[name][0] is writer:
            del clients[name]
            print(f"[-] {name} ngoại tuyến")
        writer.close()

class Sensor(asyncio.DatagramProtocol):
    def datagram_received(self, data, addr):
        try:
            s = json.loads(data)
            history.setdefault(s["car"], []).append(s)
            del history[s["car"]][:-600]
            publish("telemetry", s)
        except (ValueError, KeyError):
            print("Bỏ qua gói UDP lỗi từ", addr)

def samples(car):
    if not history.get(car):
        raise ValueError(f"Chưa có dữ liệu của xe {car}")
    return list(history[car])

def average_speed(car):
    h = samples(car)
    return round(sum(s["speed"] for s in h) / len(h), 2)

def fuel_consumption(car):
    """Lít/100 km, tính theo quãng đường (odo) và lượng nhiên liệu đã giảm."""
    h = samples(car)
    km = h[-1]["odo"] - h[0]["odo"]
    liters = (h[0]["fuel"] - h[-1]["fuel"]) * TANK_LITERS / 100
    return round(liters / km * 100, 2) if km > 0 and liters >= 0 else 0.0

def eta_minutes(car, distance_km):
    v = average_speed(car)
    if v <= 0 or distance_km < 0:
        raise ValueError("Không tính được thời gian dự kiến")
    return round(distance_km / v * 60, 1)

def start_rpc():
    rpc = SimpleXMLRPCServer((BIND, RPC_PORT), logRequests=False)
    for f in (average_speed, fuel_consumption, eta_minutes):
        rpc.register_function(f)
    threading.Thread(target=rpc.serve_forever, daemon=True).start()

async def main():
    start_rpc()
    await asyncio.get_running_loop().create_datagram_endpoint(Sensor, local_addr=(BIND, UDP_PORT))
    server = await asyncio.start_server(handle_tcp, BIND, TCP_PORT)
    print(f"Server: TCP {TCP_PORT}, UDP {UDP_PORT}, RPC {RPC_PORT}")
    async with server:
        await server.serve_forever()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
