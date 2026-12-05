# <!-- MADE BY AI: -->
# <!-- 1. Gemini 3.8 Flash (High) -->
# <!-- 2. Claude Sonnet 4.6 (Thinking) -->
# <!-- 3. Claude Opus 4.6 Thinking -->
# <!-- 4. GPT OSS 120B (Medium) -->

import os
import uuid
import secrets
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, jsonify, session
from mikrotik_client import MikrotikRestClient

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", secrets.token_hex(24))

# Cache client instances per session
CLIENTS = {}


def _safe_int(val, default: int = 0) -> int:
    """Konversi aman angka dari JSON RouterOS (mencegah error jika None atau string kosong)."""
    try:
        if val is None or str(val).strip() == "":
            return default
        return int(float(val))
    except (TypeError, ValueError):
        return default


def get_client() -> MikrotikRestClient:
    """Mengambil atau menginisialisasi instance MikrotikRestClient dari session saat ini"""
    session_id = session.get("sid")
    if not session_id or session_id not in CLIENTS:
        cfg = session.get("mikrotik")
        if cfg:
            client = MikrotikRestClient(
                host=cfg.get("host", "192.168.88.1"),
                port=cfg.get("port", 443),
                username=cfg.get("username", "admin"),
                password=cfg.get("password", ""),
                use_ssl=cfg.get("use_ssl", True),
                demo_mode=cfg.get("demo_mode", False),
            )
            if not session_id:
                session_id = str(uuid.uuid4())
                session["sid"] = session_id
            CLIENTS[session_id] = client
            return client
        return None
    return CLIENTS.get(session_id)


def require_auth(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        client = get_client()
        if not client:
            return (
                jsonify(
                    {
                        "success": False,
                        "error": "Sesi belum terhubung ke MikroTik. Silakan login terlebih dahulu.",
                        "authenticated": False,
                    }
                ),
                401,
            )
        return f(client, *args, **kwargs)

    return decorated_function


# ==================== ERROR HANDLERS ====================


@app.errorhandler(400)
def handle_bad_request(e):
    return (
        jsonify(
            {
                "success": False,
                "error": getattr(e, "description", "Permintaan data tidak valid (Bad Request)."),
            }
        ),
        400,
    )


@app.errorhandler(404)
def handle_not_found(e):
    if request.path.startswith("/api/"):
        return (
            jsonify(
                {
                    "success": False,
                    "error": f"Endpoint API '{request.path}' tidak ditemukan.",
                }
            ),
            404,
        )
    return render_template("index.html"), 404


@app.errorhandler(405)
def handle_method_not_allowed(e):
    return (
        jsonify(
            {
                "success": False,
                "error": f"Metode HTTP {request.method} tidak diizinkan pada endpoint ini.",
            }
        ),
        405,
    )


@app.errorhandler(500)
def handle_internal_error(e):
    return (
        jsonify(
            {
                "success": False,
                "error": "Terjadi kesalahan internal pada server backend.",
            }
        ),
        500,
    )


# ==================== WEB PAGES ====================


@app.route("/")
def index():
    return render_template("index.html")


# ==================== AUTH / CONNECTION APIS ====================


@app.route("/api/auth/login", methods=["POST"])
def api_login():
    data = request.get_json() or {}
    host = data.get("host", "192.168.88.1").strip()
    port = int(data.get("port", 443))
    username = data.get("username", "admin").strip()
    password = data.get("password", "")
    use_ssl = bool(data.get("use_ssl", True))
    demo_mode = bool(data.get("demo_mode", False))

    client = MikrotikRestClient(
        host=host,
        port=port,
        username=username,
        password=password,
        use_ssl=use_ssl,
        demo_mode=demo_mode,
    )

    test = client.test_connection()
    if test.get("success"):
        sid = str(uuid.uuid4())
        session["sid"] = sid
        session["mikrotik"] = {
            "host": host,
            "port": port,
            "username": username,
            "password": password,
            "use_ssl": use_ssl,
            "demo_mode": demo_mode,
            "identity": test.get("identity", "MikroTik"),
            "board": test.get("board", "RouterBoard"),
            "version": test.get("version", "v7"),
        }
        CLIENTS[sid] = client
        return jsonify(
            {
                "success": True,
                "message": test.get("message"),
                "session": session["mikrotik"],
            }
        )
    else:
        return jsonify({"success": False, "message": test.get("message")}), 400


@app.route("/api/auth/logout", methods=["POST"])
def api_logout():
    sid = session.get("sid")
    if sid and sid in CLIENTS:
        del CLIENTS[sid]
    session.clear()
    return jsonify({"success": True, "message": "Berhasil logout dari MikroTik"})


@app.route("/api/auth/status", methods=["GET"])
def api_auth_status():
    client = get_client()
    if client:
        cfg = session.get("mikrotik", {})
        return jsonify(
            {
                "authenticated": True,
                "host": cfg.get("host"),
                "port": cfg.get("port"),
                "username": cfg.get("username"),
                "demo_mode": cfg.get("demo_mode", False),
                "identity": cfg.get("identity", "MikroTik"),
                "board": cfg.get("board", "RouterBoard"),
                "version": cfg.get("version", "v7"),
            }
        )
    return jsonify({"authenticated": False})


# ==================== DASHBOARD SUMMARY ====================


@app.route("/api/dashboard/summary", methods=["GET"])
@require_auth
def api_dashboard_summary(client: MikrotikRestClient):
    resource = client.get_resource()
    identity = client.get_identity()
    routerboard = client.get_routerboard()
    interfaces = client.get_interfaces()
    ip_addresses = client.get_ip_addresses()
    dhcp_leases = client.get_dhcp_leases()

    total_mem = _safe_int(resource.get("total-memory"), 1)
    free_mem = _safe_int(resource.get("free-memory"), 0)
    used_mem = max(0, total_mem - free_mem)
    mem_percent = round((used_mem / total_mem) * 100, 1) if total_mem else 0

    total_hdd = _safe_int(resource.get("total-hdd-space"), 1)
    free_hdd = _safe_int(resource.get("free-hdd-space"), 0)
    used_hdd = max(0, total_hdd - free_hdd)
    hdd_percent = round((used_hdd / total_hdd) * 100, 1) if total_hdd else 0

    running_ifaces = sum(1 for i in interfaces if str(i.get("running")).lower() == "true")
    disabled_ifaces = sum(1 for i in interfaces if str(i.get("disabled")).lower() == "true")

    return jsonify(
        {
            "success": True,
            "identity": identity.get("name", "MikroTik"),
            "model": routerboard.get("model")
            or resource.get("board-name", "RouterBoard"),
            "firmware": routerboard.get("current-firmware")
            or resource.get("version", "v7"),
            "serial": routerboard.get("serial-number", "N/A"),
            "uptime": resource.get("uptime", "0s"),
            "cpu_model": resource.get("cpu", "Generic CPU"),
            "cpu_cores": _safe_int(resource.get("cpu-count"), 1),
            "cpu_freq": _safe_int(resource.get("cpu-frequency"), 0),
            "cpu_load": _safe_int(resource.get("cpu-load"), 0),
            "memory": {
                "total": total_mem,
                "free": free_mem,
                "used": used_mem,
                "percent": mem_percent,
            },
            "hdd": {
                "total": total_hdd,
                "free": free_hdd,
                "used": used_hdd,
                "percent": hdd_percent,
            },
            "interface_stats": {
                "total": len(interfaces),
                "running": running_ifaces,
                "disabled": disabled_ifaces,
            },
            "ip_address_count": len(ip_addresses),
            "dhcp_lease_count": len(dhcp_leases),
            "demo_mode": client.demo_mode,
        }
    )


# ==================== MONITORING APIS ====================


@app.route("/api/monitoring/traffic", methods=["GET"])
@require_auth
def api_monitoring_traffic(client: MikrotikRestClient):
    interfaces = client.get_interfaces()
    traffic_data = []

    for iface in interfaces:
        rx_bps = _safe_int(iface.get("rx-bps"), 0)
        tx_bps = _safe_int(iface.get("tx-bps"), 0)
        rx_byte = _safe_int(iface.get("rx-byte"), 0)
        tx_byte = _safe_int(iface.get("tx-byte"), 0)
        traffic_data.append(
            {
                "id": iface.get(".id"),
                "name": iface.get("name"),
                "type": iface.get("type"),
                "running": str(iface.get("running")).lower() == "true",
                "disabled": str(iface.get("disabled")).lower() == "true",
                "mac": iface.get("mac-address", "-"),
                "rx_bps": rx_bps,
                "tx_bps": tx_bps,
                "rx_bytes": rx_byte,
                "tx_bytes": tx_byte,
                "comment": iface.get("comment", ""),
            }
        )

    return jsonify({"success": True, "interfaces": traffic_data})


@app.route("/api/monitoring/resources", methods=["GET"])
@require_auth
def api_monitoring_resources(client: MikrotikRestClient):
    res = client.get_resource()
    total_mem = _safe_int(res.get("total-memory"), 1)
    free_mem = _safe_int(res.get("free-memory"), 0)
    used_mem = max(0, total_mem - free_mem)
    mem_percent = round((used_mem / total_mem) * 100, 1) if total_mem else 0

    return jsonify(
        {
            "success": True,
            "cpu_load": _safe_int(res.get("cpu-load"), 0),
            "uptime": res.get("uptime", "0s"),
            "memory_percent": mem_percent,
            "memory_used": used_mem,
            "memory_total": total_mem,
            "free_memory": free_mem,
        }
    )


@app.route("/api/monitoring/connections", methods=["GET"])
@require_auth
def api_monitoring_connections(client: MikrotikRestClient):
    limit = int(request.args.get("limit", 40))
    conns = client.get_connections(limit=limit)
    return jsonify({"success": True, "count": len(conns), "connections": conns})


@app.route("/api/monitoring/logs", methods=["GET"])
@require_auth
def api_monitoring_logs(client: MikrotikRestClient):
    limit = _safe_int(request.args.get("limit"), 50) or 50
    client_time = request.args.get("client_time", "").strip() or None
    result = client.get_synced_logs(limit=limit, client_now_iso=client_time)
    logs = result.get("logs", [])
    return jsonify({
        "success": True,
        "count": len(logs),
        "logs": logs,
        "clock": result.get("clock", {}),
    })


# ==================== CONFIGURATION & CRUD FEATURES ====================

# 1. INTERFACES CRUD & TOGGLE
@app.route("/api/interfaces", methods=["GET"])
@require_auth
def api_get_interfaces(client: MikrotikRestClient):
    ifaces = client.get_interfaces()
    return jsonify({"success": True, "interfaces": ifaces})


@app.route("/api/interfaces/<path:iface_id>", methods=["GET"])
@require_auth
def api_get_single_interface(client: MikrotikRestClient, iface_id: str):
    ifaces = client.get_interfaces()
    matched = next((i for i in ifaces if str(i.get(".id")) == str(iface_id) or str(i.get("name")) == str(iface_id)), None)
    if matched:
        return jsonify({"success": True, "interface": matched})
    return jsonify({"success": False, "error": f"Interface ID '{iface_id}' tidak ditemukan"}), 404


@app.route("/api/interfaces/<path:iface_id>", methods=["PATCH", "PUT"])
@app.route("/api/interfaces/<path:iface_id>/update", methods=["POST"])
@require_auth
def api_update_interface(client: MikrotikRestClient, iface_id: str):
    data = request.get_json() or {}
    mtu = data.get("mtu")
    comment = data.get("comment")
    disabled = data.get("disabled")
    res = client.update_interface(iface_id, mtu=mtu, comment=comment, disabled=disabled)
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/interfaces/<path:iface_id>/toggle", methods=["POST"])
@require_auth
def api_toggle_interface(client: MikrotikRestClient, iface_id: str):
    data = request.get_json() or {}
    disabled = bool(data.get("disabled", False))
    res = client.set_interface_state(iface_id, disabled)
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


# 2. IP ADDRESSES CRUD
@app.route("/api/ip/addresses", methods=["GET"])
@require_auth
def api_get_ip_addresses(client: MikrotikRestClient):
    addrs = client.get_ip_addresses()
    return jsonify({"success": True, "addresses": addrs})


@app.route("/api/ip/addresses", methods=["POST"])
@require_auth
def api_add_ip_address(client: MikrotikRestClient):
    data = request.get_json() or {}
    address = data.get("address", "").strip()
    interface = data.get("interface", "").strip()
    comment = data.get("comment", "").strip()

    if not address or not interface:
        return (
            jsonify({"success": False, "error": "IP Address dan Interface wajib diisi"}),
            400,
        )

    res = client.add_ip_address(address, interface, comment)
    status_code = 201 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/ip/addresses/<path:addr_id>", methods=["GET"])
@require_auth
def api_get_single_ip_address(client: MikrotikRestClient, addr_id: str):
    addrs = client.get_ip_addresses()
    matched = next((a for a in addrs if str(a.get(".id")) == str(addr_id)), None)
    if matched:
        return jsonify({"success": True, "address": matched})
    return jsonify({"success": False, "error": "Alamat IP tidak ditemukan"}), 404


@app.route("/api/ip/addresses/<path:addr_id>", methods=["PATCH", "PUT"])
@app.route("/api/ip/addresses/<path:addr_id>/update", methods=["POST"])
@require_auth
def api_update_ip_address(client: MikrotikRestClient, addr_id: str):
    data = request.get_json() or {}
    address = data.get("address", "").strip()
    interface = data.get("interface", "").strip()
    comment = data.get("comment", "").strip()
    if not address or not interface:
        return jsonify({"success": False, "error": "IP Address dan Interface wajib diisi"}), 400
    res = client.update_ip_address(addr_id, address, interface, comment)
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/ip/addresses/<path:addr_id>", methods=["DELETE"])
@require_auth
def api_delete_ip_address(client: MikrotikRestClient, addr_id: str):
    res = client.delete_ip_address(addr_id)
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


# 3. DHCP SERVERS CRUD
@app.route("/api/ip/dhcp-servers", methods=["GET"])
@require_auth
def api_get_dhcp_servers(client: MikrotikRestClient):
    servers = client.get_dhcp_servers()
    return jsonify({"success": True, "servers": servers})


@app.route("/api/ip/dhcp-servers", methods=["POST"])
@require_auth
def api_add_dhcp_server(client: MikrotikRestClient):
    data = request.get_json() or {}
    name = data.get("name", "").strip()
    interface = data.get("interface", "").strip()
    address_pool = data.get("address_pool", "").strip()
    lease_time = data.get("lease_time", "10m").strip()
    disabled = bool(data.get("disabled", False))

    if not name or not interface or not address_pool:
        return (
            jsonify({"success": False, "error": "Nama, Interface, dan Address Pool wajib diisi"}),
            400,
        )

    res = client.add_dhcp_server(name, interface, address_pool, lease_time, disabled)
    status_code = 201 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/ip/dhcp-servers/<path:server_id>", methods=["GET"])
@require_auth
def api_get_single_dhcp_server(client: MikrotikRestClient, server_id: str):
    servers = client.get_dhcp_servers()
    matched = next((s for s in servers if str(s.get(".id")) == str(server_id)), None)
    if matched:
        return jsonify({"success": True, "server": matched})
    return jsonify({"success": False, "error": "DHCP Server tidak ditemukan"}), 404


@app.route("/api/ip/dhcp-servers/<path:server_id>", methods=["PATCH", "PUT"])
@app.route("/api/ip/dhcp-servers/<path:server_id>/update", methods=["POST"])
@require_auth
def api_update_dhcp_server(client: MikrotikRestClient, server_id: str):
    data = request.get_json() or {}
    name = data.get("name", "").strip()
    interface = data.get("interface", "").strip()
    address_pool = data.get("address_pool", "").strip()
    lease_time = data.get("lease_time", "10m").strip()
    disabled = bool(data.get("disabled", False))

    if not name or not interface or not address_pool:
        return (
            jsonify({"success": False, "error": "Nama, Interface, dan Address Pool wajib diisi"}),
            400,
        )

    res = client.update_dhcp_server(server_id, name, interface, address_pool, lease_time, disabled)
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/ip/dhcp-servers/<path:server_id>", methods=["DELETE"])
@require_auth
def api_delete_dhcp_server(client: MikrotikRestClient, server_id: str):
    res = client.delete_dhcp_server(server_id)
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


# 3B. DHCP CLIENTS CRUD
@app.route("/api/ip/dhcp-clients", methods=["GET"])
@require_auth
def api_get_dhcp_clients(client: MikrotikRestClient):
    clients = client.get_dhcp_clients()
    return jsonify({"success": True, "clients": clients})


@app.route("/api/ip/dhcp-clients", methods=["POST"])
@require_auth
def api_add_dhcp_client(client: MikrotikRestClient):
    data = request.get_json() or {}
    interface = data.get("interface", "").strip()
    if not interface:
        return jsonify({"success": False, "error": "Interface wajib diisi"}), 400

    res = client.add_dhcp_client(
        interface=interface,
        add_default_route=bool(data.get("add_default_route", True)),
        use_peer_dns=bool(data.get("use_peer_dns", True)),
        use_peer_ntp=bool(data.get("use_peer_ntp", True)),
        disabled=bool(data.get("disabled", False)),
        comment=data.get("comment", "").strip(),
    )
    status_code = 201 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/ip/dhcp-clients/<path:client_id>", methods=["GET"])
@require_auth
def api_get_single_dhcp_client(client: MikrotikRestClient, client_id: str):
    clients = client.get_dhcp_clients()
    matched = next((c for c in clients if str(c.get(".id")) == str(client_id)), None)
    if matched:
        return jsonify({"success": True, "client": matched})
    return jsonify({"success": False, "error": "DHCP Client tidak ditemukan"}), 404


@app.route("/api/ip/dhcp-clients/<path:client_id>", methods=["PATCH", "PUT"])
@app.route("/api/ip/dhcp-clients/<path:client_id>/update", methods=["POST"])
@require_auth
def api_update_dhcp_client(client: MikrotikRestClient, client_id: str):
    data = request.get_json() or {}
    interface = data.get("interface", "").strip()
    if not interface:
        return jsonify({"success": False, "error": "Interface wajib diisi"}), 400

    res = client.update_dhcp_client(
        client_id=client_id,
        interface=interface,
        add_default_route=bool(data.get("add_default_route", True)) if "add_default_route" in data else None,
        use_peer_dns=bool(data.get("use_peer_dns", True)) if "use_peer_dns" in data else None,
        use_peer_ntp=bool(data.get("use_peer_ntp", True)) if "use_peer_ntp" in data else None,
        disabled=bool(data.get("disabled", False)) if "disabled" in data else None,
        comment=data.get("comment", "").strip() if "comment" in data else None,
    )
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/ip/dhcp-clients/<path:client_id>", methods=["DELETE"])
@require_auth
def api_delete_dhcp_client(client: MikrotikRestClient, client_id: str):
    res = client.delete_dhcp_client(client_id)
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


# 3C. DHCP RELAYS CRUD
@app.route("/api/ip/dhcp-relays", methods=["GET"])
@require_auth
def api_get_dhcp_relays(client: MikrotikRestClient):
    relays = client.get_dhcp_relays()
    return jsonify({"success": True, "relays": relays})


@app.route("/api/ip/dhcp-relays", methods=["POST"])
@require_auth
def api_add_dhcp_relay(client: MikrotikRestClient):
    data = request.get_json() or {}
    name = data.get("name", "").strip()
    interface = data.get("interface", "").strip()
    dhcp_server = data.get("dhcp_server", "").strip()
    local_address = data.get("local_address", "0.0.0.0").strip()
    disabled = bool(data.get("disabled", False))

    if not name or not interface or not dhcp_server:
        return (
            jsonify({"success": False, "error": "Nama, Interface, dan IP DHCP Server tujuan wajib diisi"}),
            400,
        )

    res = client.add_dhcp_relay(
        name=name,
        interface=interface,
        dhcp_server=dhcp_server,
        local_address=local_address or "0.0.0.0",
        disabled=disabled,
    )
    status_code = 201 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/ip/dhcp-relays/<path:relay_id>", methods=["GET"])
@require_auth
def api_get_single_dhcp_relay(client: MikrotikRestClient, relay_id: str):
    relays = client.get_dhcp_relays()
    matched = next((r for r in relays if str(r.get(".id")) == str(relay_id)), None)
    if matched:
        return jsonify({"success": True, "relay": matched})
    return jsonify({"success": False, "error": "DHCP Relay tidak ditemukan"}), 404


@app.route("/api/ip/dhcp-relays/<path:relay_id>", methods=["PATCH", "PUT"])
@app.route("/api/ip/dhcp-relays/<path:relay_id>/update", methods=["POST"])
@require_auth
def api_update_dhcp_relay(client: MikrotikRestClient, relay_id: str):
    data = request.get_json() or {}
    name = data.get("name", "").strip()
    interface = data.get("interface", "").strip()
    dhcp_server = data.get("dhcp_server", "").strip()
    local_address = data.get("local_address", "0.0.0.0").strip()
    disabled = bool(data.get("disabled", False)) if "disabled" in data else None

    if not name or not interface or not dhcp_server:
        return (
            jsonify({"success": False, "error": "Nama, Interface, dan IP DHCP Server tujuan wajib diisi"}),
            400,
        )

    res = client.update_dhcp_relay(
        relay_id=relay_id,
        name=name,
        interface=interface,
        dhcp_server=dhcp_server,
        local_address=local_address or "0.0.0.0",
        disabled=disabled,
    )
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/ip/dhcp-relays/<path:relay_id>", methods=["DELETE"])
@require_auth
def api_delete_dhcp_relay(client: MikrotikRestClient, relay_id: str):
    res = client.delete_dhcp_relay(relay_id)
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


# 4. DHCP LEASES CRUD
@app.route("/api/ip/dhcp-leases", methods=["GET"])
@require_auth
def api_get_dhcp_leases(client: MikrotikRestClient):
    leases = client.get_dhcp_leases()
    return jsonify({"success": True, "leases": leases})


@app.route("/api/ip/dhcp-leases", methods=["POST"])
@require_auth
def api_add_dhcp_lease(client: MikrotikRestClient):
    data = request.get_json() or {}
    address = data.get("address", "").strip()
    mac = data.get("mac_address", "").strip()
    comment = data.get("comment", "").strip()

    if not address or not mac:
        return (
            jsonify({"success": False, "error": "IP Address dan MAC Address wajib diisi"}),
            400,
        )

    res = client.add_static_lease(address, mac, comment)
    status_code = 201 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/ip/dhcp-leases/<path:lease_id>", methods=["GET"])
@require_auth
def api_get_single_dhcp_lease(client: MikrotikRestClient, lease_id: str):
    leases = client.get_dhcp_leases()
    matched = next((l for l in leases if str(l.get(".id")) == str(lease_id)), None)
    if matched:
        return jsonify({"success": True, "lease": matched})
    return jsonify({"success": False, "error": "DHCP Lease tidak ditemukan"}), 404


@app.route("/api/ip/dhcp-leases/<path:lease_id>", methods=["PATCH", "PUT"])
@app.route("/api/ip/dhcp-leases/<path:lease_id>/update", methods=["POST"])
@require_auth
def api_update_dhcp_lease(client: MikrotikRestClient, lease_id: str):
    data = request.get_json() or {}
    address = data.get("address", "").strip()
    mac = data.get("mac_address", "").strip()
    comment = data.get("comment", "").strip()
    if not address or not mac:
        return jsonify({"success": False, "error": "IP Address dan MAC Address wajib diisi"}), 400
    res = client.update_dhcp_lease(lease_id, address, mac, comment)
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/ip/dhcp-leases/<path:lease_id>", methods=["DELETE"])
@require_auth
def api_delete_dhcp_lease(client: MikrotikRestClient, lease_id: str):
    res = client.delete_dhcp_lease(lease_id)
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


# 5. IP POOLS CRUD
@app.route("/api/ip/pools", methods=["GET"])
@require_auth
def api_get_ip_pools(client: MikrotikRestClient):
    pools = client.get_ip_pools()
    return jsonify({"success": True, "pools": pools})


@app.route("/api/ip/pools", methods=["POST"])
@require_auth
def api_add_ip_pool(client: MikrotikRestClient):
    data = request.get_json() or {}
    name = data.get("name", "").strip()
    ranges = data.get("ranges", "").strip()
    if not name or not ranges:
        return jsonify({"success": False, "error": "Nama Pool dan Range IP wajib diisi"}), 400
    res = client.add_ip_pool(name, ranges)
    status_code = 201 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/ip/pools/<path:pool_id>", methods=["GET"])
@require_auth
def api_get_single_ip_pool(client: MikrotikRestClient, pool_id: str):
    pools = client.get_ip_pools()
    matched = next((p for p in pools if str(p.get(".id")) == str(pool_id)), None)
    if matched:
        return jsonify({"success": True, "pool": matched})
    return jsonify({"success": False, "error": "IP Pool tidak ditemukan"}), 404


@app.route("/api/ip/pools/<path:pool_id>", methods=["PATCH", "PUT"])
@app.route("/api/ip/pools/<path:pool_id>/update", methods=["POST"])
@require_auth
def api_update_ip_pool(client: MikrotikRestClient, pool_id: str):
    data = request.get_json() or {}
    name = data.get("name", "").strip()
    ranges = data.get("ranges", "").strip()
    if not name or not ranges:
        return jsonify({"success": False, "error": "Nama Pool dan Range IP wajib diisi"}), 400
    res = client.update_ip_pool(pool_id, name, ranges)
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/ip/pools/<path:pool_id>", methods=["DELETE"])
@require_auth
def api_delete_ip_pool(client: MikrotikRestClient, pool_id: str):
    res = client.delete_ip_pool(pool_id)
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


# 6. DNS SETTINGS & DNS STATIC RECORDS (DOMAIN MAPPING)
@app.route("/api/ip/dns", methods=["GET"])
@require_auth
def api_get_dns(client: MikrotikRestClient):
    dns = client.get_dns()
    return jsonify({"success": True, "dns": dns})


@app.route("/api/ip/dns", methods=["POST", "PUT", "PATCH"])
@require_auth
def api_update_dns(client: MikrotikRestClient):
    data = request.get_json() or {}
    servers = data.get("servers", "").strip()
    allow_remote = bool(data.get("allow_remote_requests", True))
    res = client.set_dns(servers, allow_remote)
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/ip/dns/static", methods=["GET"])
@require_auth
def api_get_dns_static(client: MikrotikRestClient):
    records = client.get_dns_static()
    return jsonify({"success": True, "records": records})


@app.route("/api/ip/dns/static", methods=["POST"])
@require_auth
def api_add_dns_static(client: MikrotikRestClient):
    data = request.get_json() or {}
    name = data.get("name", "").strip()
    address = data.get("address", "").strip()
    ttl = data.get("ttl", "1d").strip()
    comment = data.get("comment", "").strip()

    if not name or not address:
        return jsonify({"success": False, "error": "Nama Domain/Host dan IP Address tujuan wajib diisi"}), 400

    res = client.add_dns_static(name, address, ttl, comment)
    status_code = 201 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/ip/dns/static/<path:dns_id>", methods=["GET"])
@require_auth
def api_get_single_dns_static(client: MikrotikRestClient, dns_id: str):
    records = client.get_dns_static()
    matched = next((r for r in records if str(r.get(".id")) == str(dns_id)), None)
    if matched:
        return jsonify({"success": True, "record": matched})
    return jsonify({"success": False, "error": "DNS Static record tidak ditemukan"}), 404


@app.route("/api/ip/dns/static/<path:dns_id>", methods=["PATCH", "PUT"])
@app.route("/api/ip/dns/static/<path:dns_id>/update", methods=["POST"])
@require_auth
def api_update_dns_static(client: MikrotikRestClient, dns_id: str):
    data = request.get_json() or {}
    name = data.get("name", "").strip()
    address = data.get("address", "").strip()
    ttl = data.get("ttl", "1d").strip()
    comment = data.get("comment", "").strip()

    if not name or not address:
        return jsonify({"success": False, "error": "Nama Domain/Host dan IP Address tujuan wajib diisi"}), 400

    res = client.update_dns_static(dns_id, name, address, ttl, comment)
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/ip/dns/static/<path:dns_id>", methods=["DELETE"])
@require_auth
def api_delete_dns_static(client: MikrotikRestClient, dns_id: str):
    res = client.delete_dns_static(dns_id)
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


# 7. FIREWALL FILTER & NAT CRUD
@app.route("/api/firewall/filters", methods=["GET"])
@require_auth
def api_get_firewall_filters(client: MikrotikRestClient):
    rules = client.get_firewall_filters()
    return jsonify({"success": True, "rules": rules})


@app.route("/api/firewall/filters", methods=["POST"])
@require_auth
def api_add_firewall_filter(client: MikrotikRestClient):
    data = request.get_json() or {}
    chain = data.get("chain", "input").strip()
    action = data.get("action", "accept").strip()
    protocol = data.get("protocol", "").strip()
    port = data.get("port", "").strip()
    comment = data.get("comment", "").strip()
    res = client.add_firewall_filter(chain, action, protocol, port, comment)
    status_code = 201 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/firewall/filters/<path:rule_id>", methods=["GET"])
@require_auth
def api_get_single_firewall_filter(client: MikrotikRestClient, rule_id: str):
    rules = client.get_firewall_filters()
    matched = next((r for r in rules if str(r.get(".id")) == str(rule_id)), None)
    if matched:
        return jsonify({"success": True, "rule": matched})
    return jsonify({"success": False, "error": "Firewall Filter rule tidak ditemukan"}), 404


@app.route("/api/firewall/filters/<path:rule_id>", methods=["PATCH", "PUT"])
@app.route("/api/firewall/filters/<path:rule_id>/update", methods=["POST"])
@require_auth
def api_update_firewall_filter(client: MikrotikRestClient, rule_id: str):
    data = request.get_json() or {}
    chain = data.get("chain", "input").strip()
    action = data.get("action", "accept").strip()
    protocol = data.get("protocol", "").strip()
    port = data.get("port", "").strip()
    comment = data.get("comment", "").strip()
    res = client.update_firewall_filter(rule_id, chain, action, protocol, port, comment)
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/firewall/filters/<path:rule_id>", methods=["DELETE"])
@require_auth
def api_delete_firewall_filter(client: MikrotikRestClient, rule_id: str):
    res = client.delete_firewall_rule("filter", rule_id)
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/firewall/nats", methods=["GET"])
@require_auth
def api_get_firewall_nats(client: MikrotikRestClient):
    rules = client.get_firewall_nats()
    return jsonify({"success": True, "rules": rules})


@app.route("/api/firewall/nats", methods=["POST"])
@require_auth
def api_add_firewall_nat(client: MikrotikRestClient):
    data = request.get_json() or {}
    chain = data.get("chain", "srcnat").strip()
    action = data.get("action", "masquerade").strip()
    out_interface = data.get("out_interface", "").strip()
    to_addresses = data.get("to_addresses", "").strip()
    comment = data.get("comment", "").strip()
    res = client.add_firewall_nat(chain, action, out_interface, to_addresses, comment)
    status_code = 201 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/firewall/nats/<path:rule_id>", methods=["GET"])
@require_auth
def api_get_single_firewall_nat(client: MikrotikRestClient, rule_id: str):
    rules = client.get_firewall_nats()
    matched = next((r for r in rules if str(r.get(".id")) == str(rule_id)), None)
    if matched:
        return jsonify({"success": True, "rule": matched})
    return jsonify({"success": False, "error": "Firewall NAT rule tidak ditemukan"}), 404


@app.route("/api/firewall/nats/<path:rule_id>", methods=["PATCH", "PUT"])
@app.route("/api/firewall/nats/<path:rule_id>/update", methods=["POST"])
@require_auth
def api_update_firewall_nat(client: MikrotikRestClient, rule_id: str):
    data = request.get_json() or {}
    chain = data.get("chain", "srcnat").strip()
    action = data.get("action", "masquerade").strip()
    out_interface = data.get("out_interface", "").strip()
    to_addresses = data.get("to_addresses", "").strip()
    comment = data.get("comment", "").strip()
    res = client.update_firewall_nat(rule_id, chain, action, out_interface, to_addresses, comment)
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/firewall/nats/<path:rule_id>", methods=["DELETE"])
@require_auth
def api_delete_firewall_nat(client: MikrotikRestClient, rule_id: str):
    res = client.delete_firewall_rule("nat", rule_id)
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


# 8. HOTSPOT CRUD & ACTIVE SESSION MANAGEMENT
@app.route("/api/hotspot/active", methods=["GET"])
@require_auth
def api_get_hotspot_active(client: MikrotikRestClient):
    active = client.get_hotspot_active()
    return jsonify({"success": True, "active": active})


@app.route("/api/hotspot/active/<path:active_id>", methods=["DELETE"])
@app.route("/api/hotspot/active/<path:active_id>/kick", methods=["POST"])
@require_auth
def api_kick_hotspot_active(client: MikrotikRestClient, active_id: str):
    res = client.delete_hotspot_active(active_id)
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/hotspot/profiles", methods=["GET"])
@require_auth
def api_get_hotspot_profiles(client: MikrotikRestClient):
    profiles = client.get_hotspot_profiles()
    return jsonify({"success": True, "profiles": profiles})


@app.route("/api/hotspot/users", methods=["GET"])
@require_auth
def api_get_hotspot_users(client: MikrotikRestClient):
    users = client.get_hotspot_users()
    return jsonify({"success": True, "users": users})


@app.route("/api/hotspot/users", methods=["POST"])
@require_auth
def api_add_hotspot_user(client: MikrotikRestClient):
    data = request.get_json() or {}
    name = data.get("name", "").strip()
    password = data.get("password", "")
    profile = data.get("profile", "default").strip()
    comment = data.get("comment", "").strip()
    if not name or not password:
        return jsonify({"success": False, "error": "Username dan Password wajib diisi"}), 400
    res = client.add_hotspot_user(name, password, profile, comment)
    status_code = 201 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/hotspot/users/<path:user_id>", methods=["GET"])
@require_auth
def api_get_single_hotspot_user(client: MikrotikRestClient, user_id: str):
    users = client.get_hotspot_users()
    matched = next((u for u in users if str(u.get(".id")) == str(user_id)), None)
    if matched:
        return jsonify({"success": True, "user": matched})
    return jsonify({"success": False, "error": "Hotspot user tidak ditemukan"}), 404


@app.route("/api/hotspot/users/<path:user_id>", methods=["PATCH", "PUT"])
@app.route("/api/hotspot/users/<path:user_id>/update", methods=["POST"])
@require_auth
def api_update_hotspot_user(client: MikrotikRestClient, user_id: str):
    data = request.get_json() or {}
    name = data.get("name", "").strip()
    password = data.get("password", "")
    profile = data.get("profile", "default").strip()
    comment = data.get("comment", "").strip()
    if not name:
        return jsonify({"success": False, "error": "Username wajib diisi"}), 400
    res = client.update_hotspot_user(user_id, name, password, profile, comment)
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/hotspot/users/<path:user_id>", methods=["DELETE"])
@require_auth
def api_delete_hotspot_user(client: MikrotikRestClient, user_id: str):
    res = client.delete_hotspot_user(user_id)
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


# 9. SYSTEM (IDENTITY & REBOOT)
@app.route("/api/system/identity", methods=["GET"])
@require_auth
def api_get_identity(client: MikrotikRestClient):
    ident = client.get_identity()
    return jsonify({"success": True, "identity": ident.get("name", "MikroTik")})


@app.route("/api/system/identity", methods=["POST", "PUT", "PATCH"])
@require_auth
def api_set_identity(client: MikrotikRestClient):
    data = request.get_json() or {}
    name = data.get("name", "").strip()
    if not name:
        return jsonify({"success": False, "error": "Nama identity tidak boleh kosong"}), 400
    res = client.set_identity(name)
    if res.get("success") and "mikrotik" in session:
        session["mikrotik"]["identity"] = name
        session.modified = True
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


@app.route("/api/system/clock", methods=["GET"])
@require_auth
def api_get_clock(client: MikrotikRestClient):
    clock = client.get_clock()
    return jsonify({"success": True, "clock": clock})


@app.route("/api/system/clock/sync", methods=["POST"])
@require_auth
def api_sync_clock(client: MikrotikRestClient):
    data = request.get_json(silent=True) or {}
    now = datetime.now()
    date_str = str(data.get("date") or now.strftime("%Y-%m-%d")).strip()
    time_str = str(data.get("time") or now.strftime("%H:%M:%S")).strip()
    timezone_name = str(data.get("timezone") or "Asia/Jakarta").strip()

    res = client.set_clock(date_str, time_str, timezone_name)
    status_code = 200 if res.get("success") else 400
    if res.get("success"):
        return jsonify({
            "success": True,
            "message": f"Jam router berhasil disinkronkan ke {date_str} {time_str}",
            "clock": client.get_clock(),
        }), 200
    return jsonify(res), status_code


@app.route("/api/system/reboot", methods=["POST"])
@require_auth
def api_system_reboot(client: MikrotikRestClient):
    res = client.reboot()
    status_code = 200 if res.get("success") else 400
    return jsonify(res), status_code


if __name__ == "__main__":
    print("=" * 60)
    print("  🚀 MikroTik REST API Web Dashboard Running")
    print("  🌐 Buka browser Anda di: http://127.0.0.1:5000")
    print("=" * 60)
    app.run(host="0.0.0.0", port=5000, debug=True)
