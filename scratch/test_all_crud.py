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

    # 14. System Identity
    res = client.post("/api/system/identity", json={"name": "Router-TR-MikroTik"})
    assert res.status_code == 200
    print("✅ 14. POST System Identity successful")

    print("=" * 60)
    print("🎉 SELURUH PENGUJIAN REKONSTRUKSI REST API BERHASIL 100%!")
    print("=" * 60)

if __name__ == "__main__":
    run_tests()
