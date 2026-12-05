import os
import sys
import json

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from app import app

def run_tests():
    client = app.test_client()
    print("=" * 60)
    print("🧪 MEMULAI PENGUJIAN LENGKAP REKONSTRUKSI REST API MIKROTIK")
    print("=" * 60)

    # 1. Login with Demo Mode
    res = client.post("/api/auth/login", json={
        "host": "192.168.88.1",
        "port": 443,
        "username": "admin",
        "password": "",
        "use_ssl": True,
        "demo_mode": True
    })
    assert res.status_code == 200, f"Login failed: {res.data}"
    data = res.get_json()
    assert data["success"] is True
    print("✅ 1. Auth Login (Demo Mode) Berhasil:", data["session"]["identity"])

    # 2. Auth Status
    res = client.get("/api/auth/status")
    assert res.status_code == 200
    assert res.get_json()["authenticated"] is True
    print("✅ 2. Auth Status Verified")

    # 3. Dashboard Summary
    res = client.get("/api/dashboard/summary")
    assert res.status_code == 200
    summary = res.get_json()
    assert summary["success"] is True
    print(f"✅ 3. Dashboard Summary: CPU {summary['cpu_load']}%, Mem {summary['memory']['percent']}%, Model: {summary['model']}")

    # 4. Monitoring APIs
    res = client.get("/api/monitoring/traffic")
    assert res.status_code == 200
    print(f"✅ 4.1 Monitoring Traffic: {len(res.get_json()['interfaces'])} interfaces")

    res = client.get("/api/monitoring/resources")
    assert res.status_code == 200
    print(f"✅ 4.2 Monitoring Resources: Uptime {res.get_json()['uptime']}")

    res = client.get("/api/monitoring/connections")
    assert res.status_code == 200
    print(f"✅ 4.3 Monitoring Connections: {res.get_json()['count']} active connections")

    res = client.get("/api/monitoring/logs")
    assert res.status_code == 200
    print(f"✅ 4.4 Monitoring Logs: {res.get_json()['count']} log entries")

    # 5. Interface CRUD
    res = client.get("/api/interfaces")
    assert res.status_code == 200
    ifaces = res.get_json()["interfaces"]
    first_iface_id = ifaces[0][".id"]
    print(f"✅ 5.1 GET Interfaces: found {len(ifaces)} interfaces")

    # PATCH interface (mtu & comment)
    res = client.patch(f"/api/interfaces/{first_iface_id}", json={
        "mtu": 1492,
        "comment": "Uplink Fiber Optic Edited"
    })
    assert res.status_code == 200
    print("✅ 5.2 PATCH Interface successful")

    # Toggle interface
    res = client.post(f"/api/interfaces/{first_iface_id}/toggle", json={"disabled": True})
    assert res.status_code == 200
    print("✅ 5.3 Toggle Interface successful")

    # 6. IP Addresses CRUD
    # CREATE
    res = client.post("/api/ip/addresses", json={
        "address": "10.200.1.1/24",
        "interface": "ether2-lan",
        "comment": "Subnet Testing TR"
    })
    assert res.status_code == 201
    new_ip_id = res.get_json()["data"][".id"]
    print(f"✅ 6.1 POST (Create) IP Address: ID {new_ip_id}")

    # READ single
    res = client.get(f"/api/ip/addresses/{new_ip_id}")
    assert res.status_code == 200
    print("✅ 6.2 GET Single IP Address successful")

    # UPDATE (PATCH)
    res = client.patch(f"/api/ip/addresses/{new_ip_id}", json={
        "address": "10.200.1.254/24",
        "interface": "ether2-lan",
        "comment": "Subnet Testing TR Updated"
    })
    assert res.status_code == 200
    print("✅ 6.3 PATCH IP Address successful")

    # DELETE
    res = client.delete(f"/api/ip/addresses/{new_ip_id}")
    assert res.status_code == 200
    print("✅ 6.4 DELETE IP Address successful")

    # 7. DHCP Servers CRUD
    # CREATE
    res = client.post("/api/ip/dhcp-servers", json={
        "name": "dhcp-lab-test",
        "interface": "ether2-lan",
        "address_pool": "pool-lan",
        "lease_time": "1h"
    })
    assert res.status_code == 201
    new_srv_id = res.get_json()["data"][".id"]
    print(f"✅ 7.1 POST (Create) DHCP Server: ID {new_srv_id}")

    # READ
    res = client.get("/api/ip/dhcp-servers")
    assert res.status_code == 200
    print(f"✅ 7.2 GET DHCP Servers: count = {len(res.get_json()['servers'])}")

    # UPDATE (PATCH)
    res = client.patch(f"/api/ip/dhcp-servers/{new_srv_id}", json={
        "name": "dhcp-lab-test-renamed",
        "interface": "ether2-lan",
        "address_pool": "pool-lan",
        "lease_time": "2h"
    })
    assert res.status_code == 200
    print("✅ 7.3 PATCH DHCP Server successful")

    # DELETE
    res = client.delete(f"/api/ip/dhcp-servers/{new_srv_id}")
    assert res.status_code == 200
    print("✅ 7.4 DELETE DHCP Server successful")

    # 8. DHCP Leases CRUD
    # CREATE Static Lease
    res = client.post("/api/ip/dhcp-leases", json={
        "address": "10.10.10.99",
        "mac_address": "AA:BB:CC:DD:EE:FF",
        "comment": "Server TR Server"
    })
    assert res.status_code == 201
    new_lease_id = res.get_json()["data"][".id"]
    print(f"✅ 8.1 POST DHCP Lease: ID {new_lease_id}")

    # UPDATE (PATCH)
    res = client.patch(f"/api/ip/dhcp-leases/{new_lease_id}", json={
        "address": "10.10.10.100",
        "mac_address": "AA:BB:CC:DD:EE:FF",
        "comment": "Server TR Server Renamed"
    })
    assert res.status_code == 200
    print("✅ 8.2 PATCH DHCP Lease successful")

    # DELETE
    res = client.delete(f"/api/ip/dhcp-leases/{new_lease_id}")
    assert res.status_code == 200
    print("✅ 8.3 DELETE DHCP Lease successful")

    # 9. IP Pools CRUD
    # CREATE
    res = client.post("/api/ip/pools", json={
        "name": "pool-guest-lab",
        "ranges": "172.20.0.10-172.20.0.50"
    })
    assert res.status_code == 201
    new_pool_id = res.get_json()["data"][".id"]
    print(f"✅ 9.1 POST IP Pool: ID {new_pool_id}")

    # UPDATE (PATCH)
    res = client.patch(f"/api/ip/pools/{new_pool_id}", json={
        "name": "pool-guest-lab",
        "ranges": "172.20.0.10-172.20.0.100"
    })
    assert res.status_code == 200
    print("✅ 9.2 PATCH IP Pool successful")

    # DELETE
    res = client.delete(f"/api/ip/pools/{new_pool_id}")
    assert res.status_code == 200
    print("✅ 9.3 DELETE IP Pool successful")

    # 10. DNS & DNS Static (Domain Mapping)
    # UPDATE DNS Settings
    res = client.post("/api/ip/dns", json={
        "servers": "1.1.1.1,8.8.8.8",
        "allow_remote_requests": True
    })
    assert res.status_code == 200
    print("✅ 10.1 POST DNS Settings successful")

    # CREATE DNS Static Record
    res = client.post("/api/ip/dns/static", json={
        "name": "dashboard.lab",
        "address": "192.168.88.1",
        "ttl": "1d",
        "comment": "Domain Lokal Dashboard"
    })
    assert res.status_code == 201
    new_dns_id = res.get_json()["data"][".id"]
    print(f"✅ 10.2 POST (Create) DNS Static (Domain): ID {new_dns_id}")

    # READ DNS Static Records
    res = client.get("/api/ip/dns/static")
    assert res.status_code == 200
    static_records = res.get_json()["records"]
    assert any(r["name"] == "dashboard.lab" for r in static_records)
    print(f"✅ 10.3 GET DNS Static Records: {len(static_records)} records found")

    # UPDATE (PATCH) DNS Static Record
    res = client.patch(f"/api/ip/dns/static/{new_dns_id}", json={
        "name": "dashboard.mikrotik.lab",
        "address": "192.168.88.1",
        "ttl": "12h",
        "comment": "Domain Lokal Updated"
    })
    assert res.status_code == 200
    print("✅ 10.4 PATCH DNS Static Record successful")

    # DELETE DNS Static Record
    res = client.delete(f"/api/ip/dns/static/{new_dns_id}")
    assert res.status_code == 200
    print("✅ 10.5 DELETE DNS Static Record successful")

    # 11. Firewall Filters CRUD
    res = client.post("/api/firewall/filters", json={
        "chain": "input",
        "action": "drop",
        "protocol": "tcp",
        "port": "23",
        "comment": "Block Telnet"
    })
    assert res.status_code == 201
    new_filter_id = res.get_json()["data"][".id"]
    print(f"✅ 11.1 POST Firewall Filter: ID {new_filter_id}")

    res = client.delete(f"/api/firewall/filters/{new_filter_id}")
    assert res.status_code == 200
    print("✅ 11.2 DELETE Firewall Filter successful")

    # 12. Firewall NAT CRUD
    res = client.post("/api/firewall/nats", json={
        "chain": "dstnat",
        "action": "dst-nat",
        "out_interface": "",
        "to_addresses": "10.10.10.50",
        "comment": "Port forward web"
    })
    assert res.status_code == 201
    new_nat_id = res.get_json()["data"][".id"]
    print(f"✅ 12.1 POST Firewall NAT: ID {new_nat_id}")

    res = client.delete(f"/api/firewall/nats/{new_nat_id}")
    assert res.status_code == 200
    print("✅ 12.2 DELETE Firewall NAT successful")

    # 13. Hotspot Profiles, Users & Active Sessions
    # Profiles
    res = client.get("/api/hotspot/profiles")
    assert res.status_code == 200
    print(f"✅ 13.1 GET Hotspot Profiles: {len(res.get_json()['profiles'])} profiles found")

    # Active Hotspot & Kick
    res = client.get("/api/hotspot/active")
    assert res.status_code == 200
    active_users = res.get_json()["active"]
    print(f"✅ 13.2 GET Hotspot Active Sessions: {len(active_users)} active users")
    if active_users:
        kick_id = active_users[0][".id"]
        res = client.delete(f"/api/hotspot/active/{kick_id}")
        assert res.status_code == 200
        print(f"✅ 13.3 DELETE (Kick) Hotspot Active Session ID {kick_id} successful")

    # Hotspot Users CRUD
    res = client.post("/api/hotspot/users", json={
        "name": "tester_mhs",
        "password": "secretpassword123",
        "profile": "paket-2mbps",
        "comment": "Mahasiswa Ujian TR"
    })
    assert res.status_code == 201
    new_hs_id = res.get_json()["data"][".id"]
    print(f"✅ 13.4 POST Hotspot User: ID {new_hs_id}")

    res = client.patch(f"/api/hotspot/users/{new_hs_id}", json={
        "name": "tester_mhs_renamed",
        "password": "newpassword123",
        "profile": "unlimited",
        "comment": "Akun Premium Dosen"
    })
    assert res.status_code == 200
    print("✅ 13.5 PATCH Hotspot User successful")

    res = client.delete(f"/api/hotspot/users/{new_hs_id}")
    assert res.status_code == 200
    print("✅ 13.6 DELETE Hotspot User successful")

    # 14. System Identity (Demo Mode + Session persistence)
    res = client.post("/api/system/identity", json={"name": "Router-TR-MikroTik"})
    assert res.status_code == 200
    status_res = client.get("/api/auth/status")
    assert status_res.get_json()["identity"] == "Router-TR-MikroTik"
    print("✅ 14.1 POST System Identity + Session persistence successful")

    # 14.2 Singleton POST .../set & fallback verification (Simulasi RouterOS 7.23.3)
    from unittest.mock import MagicMock
    from mikrotik_client import MikrotikRestClient

    real_client = MikrotikRestClient(host="192.168.88.1", port=443, use_ssl=True, demo_mode=False)
    calls = []

    def mock_request(method, url, json=None, params=None, timeout=6):
        calls.append((method, url, json))
        resp = MagicMock()
        if method == "POST" and url.endswith("/rest/system/identity/set"):
            resp.status_code = 200
            resp.text = ""
            return resp
        if method == "POST" and url.endswith("/rest/ip/dns/set"):
            resp.status_code = 404
            resp.text = '{"detail":"no such command"}'
            resp.json.return_value = {"detail": "no such command"}
            return resp
        if method == "PATCH" and url.endswith("/rest/ip/dns"):
            resp.status_code = 200
            resp.text = "{}"
            resp.json.return_value = {}
            return resp
        resp.status_code = 400
        resp.text = '{"detail":"missing or invalid resource identifier"}'
        resp.json.return_value = {"detail": "missing or invalid resource identifier"}
        return resp

    real_client.session.request = mock_request
    id_res = real_client.set_identity("JowoMancing1")
    assert id_res["success"] is True and id_res["name"] == "JowoMancing1", f"Unexpected identity result: {id_res}"
    assert calls[0] == ("POST", "https://192.168.88.1:443/rest/system/identity/set", {"name": "JowoMancing1"})

    dns_res = real_client.set_dns("1.1.1.1,8.8.8.8", True)
    assert dns_res["success"] is True, f"Unexpected DNS result: {dns_res}"
    assert calls[1][0] == "POST" and calls[1][1].endswith("/rest/ip/dns/set")
    assert calls[2][0] == "PATCH" and calls[2][1].endswith("/rest/ip/dns")
    print("✅ 14.2 RouterOS 7.23+ Singleton POST /set & PATCH fallback verified")

    # 15. Hotspot PUT -> POST /add, PATCH -> POST /set, DELETE -> POST /remove fallbacks
    hs_calls = []

    def mock_hs_request(method, url, json=None, params=None, timeout=6):
        hs_calls.append((method, url, json))
        resp = MagicMock()
        if method == "PUT" and url.endswith("/rest/ip/hotspot/user"):
            resp.status_code = 400
            resp.text = '{"detail":"missing or invalid resource identifier","error":400}'
            resp.json.return_value = {"detail": "missing or invalid resource identifier"}
            return resp
        if method == "POST" and url.endswith("/rest/ip/hotspot/user/add"):
            resp.status_code = 200
            resp.text = '{"ret":"*9"}'
            resp.json.return_value = {"ret": "*9"}
            return resp
        if method == "PATCH" and url.endswith("/rest/ip/hotspot/user/*9"):
            resp.status_code = 400
            resp.text = '{"detail":"missing or invalid resource identifier"}'
            resp.json.return_value = {"detail": "missing or invalid resource identifier"}
            return resp
        if method == "POST" and url.endswith("/rest/ip/hotspot/user/set"):
            assert json.get(".id") == "*9"
            resp.status_code = 200
            resp.text = ""
            return resp
        if method == "DELETE" and url.endswith("/rest/ip/hotspot/user/*9"):
            resp.status_code = 400
            resp.text = '{"detail":"missing or invalid resource identifier"}'
            resp.json.return_value = {"detail": "missing or invalid resource identifier"}
            return resp
        if method == "POST" and url.endswith("/rest/ip/hotspot/user/remove"):
            assert json.get(".id") == "*9"
            resp.status_code = 200
            resp.text = ""
            return resp
        resp.status_code = 400
        resp.text = '{"error":"unexpected call"}'
        return resp

    real_client.session.request = mock_hs_request
    hs_add = real_client.add_hotspot_user("asdas", "123", "default", "sa")
    assert hs_add["success"] is True
    assert hs_calls[0][0] == "PUT" and hs_calls[1][0] == "POST" and hs_calls[1][1].endswith("/rest/ip/hotspot/user/add")

    hs_upd = real_client.update_hotspot_user("*9", "asdas", "", "default", "updated")
    assert hs_upd["success"] is True
    assert hs_calls[3][0] == "POST" and hs_calls[3][1].endswith("/rest/ip/hotspot/user/set")

    hs_del = real_client.delete_hotspot_user("*9")
    assert hs_del["success"] is True
    assert hs_calls[5][0] == "POST" and hs_calls[5][1].endswith("/rest/ip/hotspot/user/remove")
    print("✅ 15. Hotspot PUT/PATCH/DELETE -> POST /add, /set, /remove fallbacks verified")

    # 16. Log Timestamp Normalization & Router Clock Sync
    def mock_log_clock_request(method, url, json=None, params=None, timeout=6):
        resp = MagicMock()
        if method == "GET" and url.endswith("/rest/log"):
            resp.status_code = 200
            resp.text = '[...]'
            resp.json.return_value = [
                {".id": "*1", "time": "2026-07-29 13:06:21", "topics": "system,info", "message": "filter rule removed"}
            ]
            return resp
        if method == "GET" and url.endswith("/rest/system/clock"):
            resp.status_code = 200
            resp.text = '{...}'
            resp.json.return_value = {"date": "2026-07-29", "time": "13:09:21", "time-zone-name": "manual"}
            return resp
        if method == "POST" and url.endswith("/rest/system/clock/set"):
            resp.status_code = 200
            resp.text = ""
            return resp
        resp.status_code = 404
        resp.text = ""
        return resp

    real_client.session.request = mock_log_clock_request
    synced_logs = real_client.get_synced_logs(limit=20, client_now_iso="2026-12-05 12:35:00")
    assert synced_logs["clock"]["synced"] is False
    # 13:06:21 is 3m00s before router clock 13:09:21 -> adjusted must be 12:32:00 on 2026-12-05!
    assert synced_logs["logs"][0]["time"] == "2026-12-05 12:32:00", f"Got {synced_logs['logs'][0]}"
    assert synced_logs["logs"][0]["raw_time"] == "2026-07-29 13:06:21"
    assert synced_logs["logs"][0]["time_adjusted"] is True

    # Test clock sync endpoint in Demo Mode
    sync_res = client.post("/api/system/clock/sync", json={
        "date": "2026-12-05",
        "time": "12:35:00",
        "timezone": "Asia/Jakarta"
    })
    assert sync_res.status_code == 200
    assert sync_res.get_json()["success"] is True
    print("✅ 16. Log Timestamp Normalization & Clock Sync endpoint verified")

    # 17. DHCP Clients CRUD
    res = client.get("/api/ip/dhcp-clients")
    assert res.status_code == 200
    assert len(res.get_json()["clients"]) >= 1
    res = client.post("/api/ip/dhcp-clients", json={
        "interface": "ether4-backup",
        "add_default_route": True,
        "use_peer_dns": False,
        "use_peer_ntp": True,
        "disabled": False,
        "comment": "Backup WAN"
    })
    assert res.status_code == 201
    new_dhcpc_id = res.get_json()["data"][".id"]
    res = client.get(f"/api/ip/dhcp-clients/{new_dhcpc_id}")
    assert res.status_code == 200
    res = client.patch(f"/api/ip/dhcp-clients/{new_dhcpc_id}", json={
        "interface": "ether4-backup",
        "add_default_route": False,
        "use_peer_dns": True,
        "disabled": True,
        "comment": "Backup WAN Updated"
    })
    assert res.status_code == 200
    assert res.get_json()["data"]["disabled"] == "true"
    res = client.delete(f"/api/ip/dhcp-clients/{new_dhcpc_id}")
    assert res.status_code == 200
    print("✅ 17. DHCP Client Full CRUD (GET/POST/GET-one/PATCH/DELETE) verified")

    # 18. DHCP Relays CRUD
    res = client.get("/api/ip/dhcp-relays")
    assert res.status_code == 200
    assert len(res.get_json()["relays"]) >= 1
    res = client.post("/api/ip/dhcp-relays", json={
        "name": "relay-vlan20",
        "interface": "vlan20",
        "dhcp_server": "10.10.10.1",
        "local_address": "10.20.0.1",
        "disabled": False
    })
    assert res.status_code == 201
    new_dhcpr_id = res.get_json()["data"][".id"]
    res = client.get(f"/api/ip/dhcp-relays/{new_dhcpr_id}")
    assert res.status_code == 200
    res = client.patch(f"/api/ip/dhcp-relays/{new_dhcpr_id}", json={
        "name": "relay-vlan20-upd",
        "interface": "vlan20",
        "dhcp_server": "10.10.10.1,10.10.10.2",
        "local_address": "0.0.0.0",
        "disabled": True
    })
    assert res.status_code == 200
    assert res.get_json()["data"]["name"] == "relay-vlan20-upd"
    res = client.delete(f"/api/ip/dhcp-relays/{new_dhcpr_id}")
    assert res.status_code == 200
    print("✅ 18. DHCP Relay Full CRUD (GET/POST/GET-one/PATCH/DELETE) verified")

    print("=" * 60)
    print("🎉 SELURUH PENGUJIAN REKONSTRUKSI REST API BERHASIL 100%!")
    print("=" * 60)

if __name__ == "__main__":
    run_tests()
