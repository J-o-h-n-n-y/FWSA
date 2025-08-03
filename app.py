from flask import Flask, jsonify, send_from_directory, request
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from models import Base, Node, Network, Group, Link, Interface, Message
from pysnmp.hlapi.asyncio import *
import os
from ping3 import ping
import time
import asyncio
from flask_cors import CORS
from datetime import datetime


# Инициализация базы данных
engine = create_engine('sqlite:///database.db', echo=True)
SessionLocal = sessionmaker(bind=engine)
Base.metadata.create_all(bind=engine)
print("База данных и таблицы созданы")

# Flask-приложение
app = Flask(__name__, static_folder='frontend/build', static_url_path='')
CORS(app, origins="*", allow_headers="*", supports_credentials=False)

COMMUNITY = "public"
PORT = 161

# Загрузка устройств из базы данных
def get_devices_from_db():
    with SessionLocal() as session:
        switches = session.query(Switch).all()
        return [switch.ip_address for switch in switches]

# Сбор статистики с использованием asyncio и pysnmp

async def collect_device_stats_async(ip):
    result = {
        "ip": ip,
        "online": False,
        "latency": None,
        "packet_loss": 1.0,
        "load_percent": None
    }
    try:
        latency = ping(ip, timeout=1)
        if latency is not None:
            result["online"] = True
            result["latency"] = latency * 1000
            result["packet_loss"] = 0.0

            snmpEngine = SnmpEngine()
            transport = await UdpTransportTarget.create((ip, PORT))

            async for _, _, _, varBinds in walk_cmd(
                snmpEngine,
                CommunityData(COMMUNITY, mpModel=0),
                transport,
                ContextData(),
                ObjectType(ObjectIdentity("1.3.6.1.2.1.2.2.1.10")),  # ifInOctets
                lexicographicMode=False,
            ):
                total_octets = 0
                for varBind in varBinds:
                    value = int(varBind[1])
                    total_octets += value
                result["load_percent"] = min(100, total_octets // 1000000)

            snmpEngine.close_dispatcher()
            await transport.close()
    except Exception:
        pass

    return result

@app.route("/api/stats")
def get_stats():
    device_ips = get_devices_from_db()
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    tasks = [collect_device_stats_async(ip) for ip in device_ips]
    results = loop.run_until_complete(asyncio.gather(*tasks))

    total = len(results)
    online = sum(1 for r in results if r["online"])
    offline = total - online
    latencies = [r["latency"] for r in results if r["latency"] is not None]
    avg_latency = round(sum(latencies) / len(latencies), 2) if latencies else None
    packet_loss = round(
        sum(r["packet_loss"] for r in results) / len(results) * 100, 2
    )

    alerts = [
        {"device": r["ip"], "message": "offline"}
        for r in results if not r["online"]
    ]

    return jsonify({
        "devices_total": total,
        "devices_online": online,
        "devices_offline": offline,
        "avg_latency_ms": avg_latency,
        "packet_loss_pct": packet_loss,
        "alerts": alerts
    })

@app.route("/api/devices", methods=["GET"])
def api_get_devices():
    with SessionLocal() as session:
        switches = session.query(Switch).all()
        return jsonify([{"id": s.id, "ip_address": s.ip_address, "location": s.location} for s in switches])

@app.route("/api/devices", methods=["POST"])
def api_add_device():
    data = request.json
    new_switch = Switch(ip_address=data["ip_address"], location=data.get("location", ""))
    with SessionLocal() as session:
        session.add(new_switch)
        session.commit()
        return jsonify({"message": "Device added", "id": new_switch.id})

@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve_react_app(path):
    file_path = os.path.join(app.static_folder, path)
    if path != "" and os.path.exists(file_path):
        return send_from_directory(app.static_folder, path)
    else:
        return send_from_directory(app.static_folder, 'index.html')

Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ================== NETWORKS ==================
@app.route("/networks", methods=["GET"])
def get_networks():
    db = next(get_db())
    return jsonify([{ "id": n.id, "name": n.name } for n in db.query(Network).all()])

@app.route("/networks", methods=["POST"])
def create_network():
    db = next(get_db())
    data = request.get_json()
    network = Network(name=data["name"])
    db.add(network)
    db.commit()
    return jsonify({"id": network.id, "name": network.name})

@app.route("/networks/<int:id>", methods=["PUT"])
def update_network(id):
    db = next(get_db())
    network = db.query(Network).get(id)
    if not network:
        return jsonify({"error": "Not found"}), 404
    data = request.get_json()
    network.name = data.get("name", network.name)
    db.commit()
    return jsonify({"id": network.id, "name": network.name})

@app.route("/networks/<int:id>", methods=["DELETE"])
def delete_network(id):
    db = next(get_db())
    network = db.query(Network).get(id)
    if not network:
        return jsonify({"error": "Not found"}), 404
    db.delete(network)
    db.commit()
    return jsonify({"message": "Deleted"})

# ================== GROUPS ==================
@app.route("/groups", methods=["GET"])
def get_groups():
    db = next(get_db())
    return jsonify([{ "id": g.id, "network_id": g.network_id } for g in db.query(Group).all()])

@app.route("/groups", methods=["POST"])
def create_group():
    db = next(get_db())
    data = request.get_json()
    group = Group(network_id=data["network_id"])
    db.add(group)
    db.commit()
    return jsonify({"id": group.id})

@app.route("/groups/<int:id>", methods=["PUT"])
def update_group(id):
    db = next(get_db())
    group = db.query(Group).get(id)
    if not group:
        return jsonify({"error": "Not found"}), 404
    data = request.get_json()
    group.network_id = data.get("network_id", group.network_id)
    db.commit()
    return jsonify({"id": group.id, "network_id": group.network_id})

@app.route("/groups/<int:id>", methods=["DELETE"])
def delete_group(id):
    db = next(get_db())
    group = db.query(Group).get(id)
    if not group:
        return jsonify({"error": "Not found"}), 404
    db.delete(group)
    db.commit()
    return jsonify({"message": "Deleted"})

# ================== NODES ==================
@app.route("/nodes", methods=["GET"])
def get_nodes():
    db = next(get_db())
    return jsonify([{ "id": n.id, "type": n.type, "network_id": n.network_id } for n in db.query(Node).all()])

@app.route("/nodes", methods=["POST"])
def create_node():
    db = next(get_db())
    data = request.get_json()
    node = Node(type=data["type"], group_id=data.get("group_id"))
    db.add(node)
    db.commit()
    return jsonify({"id": node.id, "type": node.type})

@app.route("/nodes/<int:id>", methods=["PUT"])
def update_node(id):
    db = next(get_db())
    node = db.query(Node).get(id)
    if not node:
        return jsonify({"error": "Not found"}), 404
    data = request.get_json()
    node.type = data.get("type", node.type)
    node.group_id = data.get("group_id", node.group_id)
    db.commit()
    return jsonify({"id": node.id, "type": node.type})

@app.route("/nodes/<int:id>", methods=["DELETE"])
def delete_node(id):
    db = next(get_db())
    node = db.query(Node).get(id)
    if not node:
        return jsonify({"error": "Not found"}), 404
    db.delete(node)
    db.commit()
    return jsonify({"message": "Deleted"})

# ================== INTERFACES ==================
@app.route("/interfaces", methods=["GET"])
def get_interfaces():
    db = next(get_db())
    return jsonify([{ "id": i.id, "ip": i.ip, "node_id": i.node_id } for i in db.query(Interface).all()])

@app.route("/interfaces", methods=["POST"])
def create_interface():
    db = next(get_db())
    data = request.get_json()
    interface = Interface(node_id=data["node_id"], ip=data["ip"])
    db.add(interface)
    db.commit()
    return jsonify({"id": interface.id, "ip": interface.ip})

@app.route("/interfaces/<int:id>", methods=["PUT"])
def update_interface(id):
    db = next(get_db())
    interface = db.query(Interface).get(id)
    if not interface:
        return jsonify({"error": "Not found"}), 404
    data = request.get_json()
    interface.ip = data.get("ip", interface.ip)
    db.commit()
    return jsonify({"id": interface.id, "ip": interface.ip})

@app.route("/interfaces/<int:id>", methods=["DELETE"])
def delete_interface(id):
    db = next(get_db())
    interface = db.query(Interface).get(id)
    if not interface:
        return jsonify({"error": "Not found"}), 404
    db.delete(interface)
    db.commit()
    return jsonify({"message": "Deleted"})

# ================== LINKS ==================
@app.route("/links", methods=["GET"])
def get_links():
    db = next(get_db())
    return jsonify([
        {"source_id": l.source_id, "destination_id": l.destination_id, "description": l.description, "network_id": l.network_id}
        for l in db.query(Link).all()
    ])

@app.route("/links", methods=["POST"])
def create_link():
    db = next(get_db())
    data = request.get_json()
    link = Link(source_id=data["source_id"], destination_id=data["destination_id"],
                description=data.get("description"))
    db.add(link)
    db.commit()
    return jsonify({"source_id": link.source_id, "destination_id": link.destination_id})

@app.route("/links", methods=["PUT"])
def update_link():
    db = next(get_db())
    source_id = request.args.get("source_id", type=int)
    destination_id = request.args.get("destination_id", type=int)
    link = db.query(Link).filter_by(source_id=source_id, destination_id=destination_id).first()
    if not link:
        return jsonify({"error": "Not found"}), 404
    data = request.get_json()
    link.description = data.get("description", link.description)
    db.commit()
    return jsonify({"source_id": link.source_id, "destination_id": link.destination_id})

@app.route("/links", methods=["DELETE"])
def delete_link():
    db = next(get_db())
    source_id = request.args.get("source_id", type=int)
    destination_id = request.args.get("destination_id", type=int)
    link = db.query(Link).filter_by(source_id=source_id, destination_id=destination_id).first()
    if not link:
        return jsonify({"error": "Not found"}), 404
    db.delete(link)
    db.commit()
    return jsonify({"message": "Deleted"})

# ================== MESSAGES ==================
@app.route("/messages", methods=["GET"])
def get_messages():
    db = next(get_db())
    return jsonify([
        {"id": m.id, "date": m.date.isoformat(), "source_id": m.source_id, "type": m.type, "message": m.message}
        for m in db.query(Message).all()
    ])

@app.route("/messages", methods=["POST"])
def create_message():
    db = next(get_db())
    data = request.get_json()
    message = Message(
        date=datetime.fromisoformat(data["date"]),
        source_id=data["source_id"],
        type=data["type"],
        message=data["message"]
    )
    db.add(message)
    db.commit()
    return jsonify({"id": message.id})

@app.route("/messages/<int:id>", methods=["PUT"])
def update_message(id):
    db = next(get_db())
    message = db.query(Message).get(id)
    if not message:
        return jsonify({"error": "Not found"}), 404
    data = request.get_json()
    message.message = data.get("message", message.message)
    message.type = data.get("type", message.type)
    db.commit()
    return jsonify({"id": message.id})

@app.route("/messages/<int:id>", methods=["DELETE"])
def delete_message(id):
    db = next(get_db())
    message = db.query(Message).get(id)
    if not message:
        return jsonify({"error": "Not found"}), 404
    db.delete(message)
    db.commit()
    return jsonify({"message": "Deleted"})


if __name__ == '__main__':
    app.run(debug=True)
