# <!-- MADE BY AI: -->
# <!-- 1. Gemini 3.8 Flash (High) -->
# <!-- 2. Claude Sonnet 4.6 (Thinking) -->
# <!-- 3. Claude Opus 4.6 Thinking -->
# <!-- 4. GPT OSS 120B (Medium) -->

import time
import random
import requests
import urllib3
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Union

# Nonaktifkan warning SSL self-signed certificate khas MikroTik di lingkungan lab
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class MikrotikRestClient:
    """
    Client resmi berstandar RouterOS v7 REST API.
    Mendukung koneksi langsung (HTTP/HTTPS) dan Mode Simulasi/Demo untuk pengujian & presentasi TR.
    Menyediakan operasi CRUD lengkap (Create, Read, Update, Delete) di semua fitur:
    - System: Resource, Identity, RouterBOARD, Reboot
    - Interfaces: List, State Toggle, Edit MTU & Comment
    - IP Addresses: Full CRUD
    - DHCP Servers & Static Leases: Full CRUD
    - IP Pools: Full CRUD
    - DNS Settings & DNS Static Records: Full CRUD
    - Firewall: Filter Rules & NAT Rules Full CRUD
    - Hotspot: Users Full CRUD, Active Sessions & Disconnect/Kick, Profiles
    - Realtime Monitoring: Traffic Rx/Tx, CPU/RAM telemetry, Connections, Logs
    """

    def __init__(
        self,
        host: str,
        port: int = 443,
        username: str = "admin",
        password: str = "",
        use_ssl: bool = True,
        demo_mode: bool = False,
        timeout: int = 6,
    ):
        self.host = host.strip()
        self.port = int(port)
        self.username = username.strip()
        self.password = password
        self.use_ssl = use_ssl
        self.demo_mode = demo_mode
        self.timeout = timeout

        protocol = "https" if self.use_ssl else "http"
        self.base_url = f"{protocol}://{self.host}:{self.port}/rest"

        self.session = requests.Session()
        self.session.auth = (self.username, self.password)
        self.session.verify = False
        self.session.headers.update(
            {"Content-Type": "application/json", "Accept": "application/json"}
        )
        self._pre_sync_clock_offset: Optional[timedelta] = None

        if self.demo_mode:
            self._init_mock_data()

    # ==================== UNIFIED REST REQUEST DISPATCHER ====================

    def _request(
        self,
        method: str,
        endpoint: str,
        json_data: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Wrapper terpadu untuk mengeksekusi request ke RouterOS v7 REST API.
        Mendukung parsing pesan error JSON khas RouterOS (detail, message, error).
        """
        if self.demo_mode:
            return {"success": True}

        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        method = method.upper()

        try:
            res = self.session.request(
                method=method,
                url=url,
                json=json_data,
                params=params,
                timeout=self.timeout,
            )

            # Fallback otomatis ke RouterOS RPC command (/add, /set, /remove) jika HTTP REST
            # ditolak dengan 405 atau 400 "missing or invalid resource identifier" (RouterOS 7.23+)
            err_lower = res.text.lower() if res.text else ""
            needs_rpc_fallback = (
                res.status_code == 405
                or (
                    res.status_code == 400
                    and (
                        "missing or invalid resource identifier" in err_lower
                        or "no such command" in err_lower
                    )
                )
            )
            if needs_rpc_fallback:
                clean_url = url.rstrip("/")
                if method == "PUT" and not clean_url.endswith("/add"):
                    res = self.session.request(
                        method="POST",
                        url=f"{clean_url}/add",
                        json=json_data,
                        params=params,
                        timeout=self.timeout,
                    )
                elif method in ("PATCH", "DELETE") and "/" in endpoint.strip("/"):
                    menu_url, last_seg = clean_url.rsplit("/", 1)
                    if last_seg.startswith("*"):
                        rpc_cmd = "set" if method == "PATCH" else "remove"
                        rpc_payload = dict(json_data) if (method == "PATCH" and json_data) else {}
                        rpc_payload[".id"] = last_seg
                        res = self.session.request(
                            method="POST",
                            url=f"{menu_url}/{rpc_cmd}",
                            json=rpc_payload,
                            params=params,
                            timeout=self.timeout,
                        )
                        if res.status_code == 400 and "numbers" in (res.text or "").lower():
                            rpc_payload.pop(".id", None)
                            rpc_payload["numbers"] = last_seg
                            res = self.session.request(
                                method="POST",
                                url=f"{menu_url}/{rpc_cmd}",
                                json=rpc_payload,
                                params=params,
                                timeout=self.timeout,
                            )

            # RouterOS v7 mengembalikan 200, 201 (Created), atau 204 (No Content) untuk sukses
            if res.status_code in (200, 201, 204):
                try:
                    payload = res.json() if res.text.strip() else {}
                except Exception:
                    payload = {"raw": res.text}
                return {"success": True, "status_code": res.status_code, "data": payload}

            # Parsing error dari RouterOS v7
            error_msg = f"HTTP {res.status_code}"
            try:
                err_json = res.json()
                error_msg = (
                    err_json.get("detail")
                    or err_json.get("message")
                    or err_json.get("error")
                    or res.text[:160]
                )
            except Exception:
                if res.text.strip():
                    error_msg = res.text[:160]

            return {
                "success": False,
                "status_code": res.status_code,
                "error": error_msg,
            }

        except requests.exceptions.SSLError as e:
            return {
                "success": False,
                "status_code": 0,
                "error": f"Kesalahan SSL: Periksa port HTTPS atau nonaktifkan SSL jika menggunakan HTTP. ({e})",
            }
        except requests.exceptions.ConnectionError:
            return {
                "success": False,
                "status_code": 0,
                "error": f"Tidak dapat terhubung ke {self.host}:{self.port}. Pastikan IP router dan port benar serta satu jaringan.",
            }
        except requests.exceptions.Timeout:
            return {
                "success": False,
                "status_code": 0,
                "error": f"Koneksi timeout ({self.timeout}s). Router MikroTik tidak merespon.",
            }
        except Exception as e:
            return {"success": False, "status_code": 0, "error": str(e)}

    def _update_singleton(
        self, endpoint: str, json_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Update menu singleton RouterOS v7 (mis. /system/identity dan /ip/dns)
        yang tidak memiliki .id record.
        RouterOS v7 terbaru (seperti v7.23+) membutuhkan POST /<menu>/set,
        sedangkan build lain dapat memakai PATCH /<menu>.
        """
        base = f"/{endpoint.strip('/')}"
        res = self._request("POST", f"{base}/set", json_data=json_data)
        if res.get("success"):
            return res

        # Fallback ke PATCH jika build RouterOS tidak menerima /set
        if res.get("status_code") in (400, 404, 405):
            patch_res = self._request("PATCH", base, json_data=json_data)
            if patch_res.get("success"):
                return patch_res
        return res

    # ==================== TEST & AUTHENTICATION ====================

    def test_connection(self) -> Dict[str, Any]:
        """Uji konektivitas ke MikroTik RouterOS v7 REST API"""
        if self.demo_mode:
            return {
                "success": True,
                "message": "Terhubung ke MikroTik RouterOS (Mode Simulasi Demo)",
                "identity": self.mock_identity["name"],
                "version": "7.15.2 (stable)",
                "board": "RB4011iGS+5HacQ2HnD-IN",
            }

        res = self._request("GET", "/system/resource")
        if res.get("success"):
            data = res.get("data", {})
            identity = self.get_identity().get("name", "MikroTik")
            return {
                "success": True,
                "message": "Koneksi REST API berhasil terhubung",
                "identity": identity,
                "version": data.get("version", "RouterOS v7"),
                "board": data.get("board-name", "RouterBoard"),
            }
        elif res.get("status_code") == 401:
            return {
                "success": False,
                "message": "Autentikasi gagal: Username atau Password salah",
            }
        elif res.get("status_code") == 404:
            return {
                "success": False,
                "message": "REST API tidak ditemukan. Pastikan RouterOS adalah v7.1+ dan layanan www-ssl/www aktif di /ip service.",
            }
        else:
            return {
                "success": False,
                "message": res.get("error") or "Gagal terhubung ke router",
            }

    # ==================== 1. SYSTEM RESOURCE & OVERVIEW ====================

    def get_resource(self) -> Dict[str, Any]:
        """GET /rest/system/resource"""
        if self.demo_mode:
            self._update_mock_resource()
            return self.mock_resource
        res = self._request("GET", "/system/resource")
        return res.get("data", {}) if res.get("success") else {}

    def get_identity(self) -> Dict[str, Any]:
        """GET /rest/system/identity"""
        if self.demo_mode:
            return self.mock_identity
        res = self._request("GET", "/system/identity")
        return res.get("data", {"name": "MikroTik"}) if res.get("success") else {"name": "MikroTik"}

    def set_identity(self, name: str) -> Dict[str, Any]:
        """POST /rest/system/identity/set (fallback PATCH /rest/system/identity)"""
        if self.demo_mode:
            self.mock_identity["name"] = name
            return {"success": True, "name": name}
        res = self._update_singleton("/system/identity", {"name": name})
        if res.get("success"):
            return {"success": True, "name": name, "data": res.get("data", {})}
        return res

    def get_routerboard(self) -> Dict[str, Any]:
        """GET /rest/system/routerboard"""
        if self.demo_mode:
            return self.mock_routerboard
        res = self._request("GET", "/system/routerboard")
        return res.get("data", {}) if res.get("success") else {}

    def reboot(self) -> Dict[str, Any]:
        """POST /rest/system/reboot"""
        if self.demo_mode:
            return {"success": True, "message": "Perintah reboot berhasil dieksekusi (Simulasi Lab)"}
        res = self._request("POST", "/system/reboot", json_data={})
        if res.get("success"):
            return {"success": True, "message": "Perintah reboot berhasil dikirim ke router"}
        return {"success": False, "error": res.get("error", "Gagal melakukan reboot")}

    def get_clock(self) -> Dict[str, Any]:
        """GET /rest/system/clock"""
        if self.demo_mode:
            now = datetime.now()
            if not getattr(self, "mock_clock", None):
                self.mock_clock = {
                    "date": now.strftime("%Y-%m-%d"),
                    "time": now.strftime("%H:%M:%S"),
                    "time-zone-name": "Asia/Jakarta",
                    "gmt-offset": "+07:00",
                    "time-zone-autodetect": "false",
                }
            return self.mock_clock
        res = self._request("GET", "/system/clock")
        return res.get("data", {}) if res.get("success") else {}

    def set_clock(
        self, date_str: str, time_str: str, timezone_name: str = ""
    ) -> Dict[str, Any]:
        """POST /rest/system/clock/set (fallback PATCH /rest/system/clock)"""
        payload: Dict[str, Any] = {
            "date": date_str.strip(),
            "time": time_str.strip(),
        }
        if timezone_name and timezone_name.strip():
            payload["time-zone-autodetect"] = "false"
            payload["time-zone-name"] = timezone_name.strip()

        if self.demo_mode:
            self.mock_clock["date"] = payload["date"]
            self.mock_clock["time"] = payload["time"]
            if timezone_name:
                self.mock_clock["time-zone-name"] = timezone_name.strip()
            return {"success": True, "clock": self.mock_clock}

        res = self._update_singleton("/system/clock", payload)
        # Jika RouterOS menolak nama timezone tertentu, coba set date & time saja
        if not res.get("success") and "time-zone-name" in payload:
            fallback_payload = {"date": payload["date"], "time": payload["time"]}
            fallback_res = self._update_singleton("/system/clock", fallback_payload)
            if fallback_res.get("success"):
                return fallback_res
        return res

    # ==================== 2. INTERFACES (CRUD) ====================

    def get_interfaces(self) -> List[Dict[str, Any]]:
        """GET /rest/interface (Read All)"""
        if self.demo_mode:
            self._update_mock_interface_stats()
            return self.mock_interfaces
        res = self._request("GET", "/interface")
        data = res.get("data", [])
        return data if isinstance(data, list) else []

    def get_interface(self, interface_id: str) -> Dict[str, Any]:
        """GET /rest/interface/{id} (Read One)"""
        if self.demo_mode:
            for i in self.mock_interfaces:
                if i.get(".id") == interface_id or i.get("name") == interface_id:
                    return {"success": True, "interface": i}
            return {"success": False, "error": "Interface tidak ditemukan"}
        res = self._request("GET", f"/interface/{interface_id}")
        return res

    def set_interface_state(self, interface_id: str, disabled: bool) -> Dict[str, Any]:
        """PATCH /rest/interface/{id} (Toggle State)"""
        val = "yes" if disabled else "no"
        if self.demo_mode:
            for iface in self.mock_interfaces:
                if iface.get(".id") == interface_id or iface.get("name") == interface_id:
                    iface["disabled"] = "true" if disabled else "false"
                    iface["running"] = "false" if disabled else "true"
                    return {"success": True, "interface": iface}
            return {"success": False, "error": "Interface tidak ditemukan"}

        res = self._request("PATCH", f"/interface/{interface_id}", json_data={"disabled": val})
        return res

    def update_interface(
        self,
        interface_id: str,
        comment: Optional[str] = None,
        mtu: Optional[Union[str, int]] = None,
        name: Optional[str] = None,
        disabled: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """PATCH /rest/interface/{id} (Update Properties)"""
        payload: Dict[str, Any] = {}
        if comment is not None:
            payload["comment"] = comment
        if mtu is not None and str(mtu).strip():
            payload["mtu"] = str(mtu).strip()
        if name is not None and name.strip():
            payload["name"] = name.strip()
        if disabled is not None:
            payload["disabled"] = "yes" if disabled else "no"

        if self.demo_mode:
            for iface in self.mock_interfaces:
                if iface.get(".id") == interface_id or iface.get("name") == interface_id:
                    if comment is not None:
                        iface["comment"] = comment
                    if mtu is not None and str(mtu).strip():
                        iface["mtu"] = str(mtu).strip()
                    if name is not None and name.strip():
                        iface["name"] = name.strip()
                    if disabled is not None:
                        iface["disabled"] = "true" if disabled else "false"
                    return {"success": True, "interface": iface}
            return {"success": False, "error": "Interface tidak ditemukan"}

        res = self._request("PATCH", f"/interface/{interface_id}", json_data=payload)
        return res

    # ==================== 3. IP ADDRESSES (CRUD) ====================

    def get_ip_addresses(self) -> List[Dict[str, Any]]:
        """GET /rest/ip/address (Read All)"""
        if self.demo_mode:
            return self.mock_ip_addresses
        res = self._request("GET", "/ip/address")
        data = res.get("data", [])
        return data if isinstance(data, list) else []

    def get_ip_address(self, address_id: str) -> Dict[str, Any]:
        """GET /rest/ip/address/{id} (Read One)"""
        if self.demo_mode:
            for item in self.mock_ip_addresses:
                if item.get(".id") == address_id:
                    return {"success": True, "address": item}
            return {"success": False, "error": "IP Address tidak ditemukan"}
        return self._request("GET", f"/ip/address/{address_id}")

    def add_ip_address(
        self, address: str, interface: str, comment: str = ""
    ) -> Dict[str, Any]:
        """PUT /rest/ip/address (Create)"""
        payload = {"address": address, "interface": interface}
        if comment:
            payload["comment"] = comment

        if self.demo_mode:
            new_id = f"*{len(self.mock_ip_addresses) + 1:x}"
            new_item = {
                ".id": new_id,
                "address": address,
                "interface": interface,
                "network": address.split("/")[0],
                "disabled": "false",
                "comment": comment,
            }
            self.mock_ip_addresses.append(new_item)
            return {"success": True, "data": new_item}

        res = self._request("PUT", "/ip/address", json_data=payload)
        return res

    def update_ip_address(
        self,
        address_id: str,
        address: Optional[str] = None,
        interface: Optional[str] = None,
        comment: Optional[str] = None,
        disabled: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """PATCH /rest/ip/address/{id} (Update)"""
        payload: Dict[str, Any] = {}
        if address:
            payload["address"] = address
        if interface:
            payload["interface"] = interface
        if comment is not None:
            payload["comment"] = comment
        if disabled is not None:
            payload["disabled"] = "yes" if disabled else "no"

        if self.demo_mode:
            for item in self.mock_ip_addresses:
                if item.get(".id") == address_id:
                    if address:
                        item["address"] = address
                        item["network"] = address.split("/")[0]
                    if interface:
                        item["interface"] = interface
                    if comment is not None:
                        item["comment"] = comment
                    if disabled is not None:
                        item["disabled"] = "true" if disabled else "false"
                    return {"success": True, "data": item}
            return {"success": False, "error": "IP Address tidak ditemukan"}

        res = self._request("PATCH", f"/ip/address/{address_id}", json_data=payload)
        return res

    def delete_ip_address(self, address_id: str) -> Dict[str, Any]:
        """DELETE /rest/ip/address/{id} (Delete)"""
        if self.demo_mode:
            self.mock_ip_addresses = [
                x for x in self.mock_ip_addresses if x.get(".id") != address_id
            ]
            return {"success": True}

        res = self._request("DELETE", f"/ip/address/{address_id}")
        return res

    # ==================== 4. DHCP SERVER (CRUD) ====================

    def get_dhcp_servers(self) -> List[Dict[str, Any]]:
        """GET /rest/ip/dhcp-server (Read All)"""
        if self.demo_mode:
            return self.mock_dhcp_servers
        res = self._request("GET", "/ip/dhcp-server")
        data = res.get("data", [])
        return data if isinstance(data, list) else []

    def add_dhcp_server(
        self,
        name: str,
        interface: str,
        address_pool: str,
        lease_time: str = "10m",
        disabled: bool = False,
    ) -> Dict[str, Any]:
        """PUT /rest/ip/dhcp-server (Create)"""
        payload = {
            "name": name,
            "interface": interface,
            "address-pool": address_pool,
            "lease-time": lease_time or "10m",
            "disabled": "yes" if disabled else "no",
        }
        if self.demo_mode:
            new_item = {
                ".id": f"*{len(self.mock_dhcp_servers) + 1:x}",
                "name": name,
                "interface": interface,
                "address-pool": address_pool,
                "lease-time": lease_time or "10m",
                "disabled": "true" if disabled else "false",
            }
            self.mock_dhcp_servers.append(new_item)
            return {"success": True, "data": new_item}

        return self._request("PUT", "/ip/dhcp-server", json_data=payload)

    def update_dhcp_server(
        self,
        server_id: str,
        name: Optional[str] = None,
        interface: Optional[str] = None,
        address_pool: Optional[str] = None,
        lease_time: Optional[str] = None,
        disabled: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """PATCH /rest/ip/dhcp-server/{id} (Update)"""
        payload: Dict[str, Any] = {}
        if name:
            payload["name"] = name
        if interface:
            payload["interface"] = interface
        if address_pool:
            payload["address-pool"] = address_pool
        if lease_time:
            payload["lease-time"] = lease_time
        if disabled is not None:
            payload["disabled"] = "yes" if disabled else "no"

        if self.demo_mode:
            for s in self.mock_dhcp_servers:
                if s.get(".id") == server_id:
                    if name:
                        s["name"] = name
                    if interface:
                        s["interface"] = interface
                    if address_pool:
                        s["address-pool"] = address_pool
                    if lease_time:
                        s["lease-time"] = lease_time
                    if disabled is not None:
                        s["disabled"] = "true" if disabled else "false"
                    return {"success": True, "data": s}
            return {"success": False, "error": "DHCP Server tidak ditemukan"}

        return self._request("PATCH", f"/ip/dhcp-server/{server_id}", json_data=payload)

    def delete_dhcp_server(self, server_id: str) -> Dict[str, Any]:
        """DELETE /rest/ip/dhcp-server/{id} (Delete)"""
        if self.demo_mode:
            self.mock_dhcp_servers = [
                s for s in self.mock_dhcp_servers if s.get(".id") != server_id
            ]
            return {"success": True}
        return self._request("DELETE", f"/ip/dhcp-server/{server_id}")

    # ==================== 4B. DHCP CLIENT (CRUD) ====================

    def get_dhcp_clients(self) -> List[Dict[str, Any]]:
        """GET /rest/ip/dhcp-client (Read All)"""
        if self.demo_mode:
            return self.mock_dhcp_clients
        res = self._request("GET", "/ip/dhcp-client")
        data = res.get("data", [])
        return data if isinstance(data, list) else []

    def add_dhcp_client(
        self,
        interface: str,
        add_default_route: bool = True,
        use_peer_dns: bool = True,
        use_peer_ntp: bool = True,
        disabled: bool = False,
        comment: str = "",
    ) -> Dict[str, Any]:
        """PUT /rest/ip/dhcp-client (Create)"""
        payload: Dict[str, Any] = {
            "interface": interface,
            "add-default-route": "yes" if add_default_route else "no",
            "use-peer-dns": "yes" if use_peer_dns else "no",
            "use-peer-ntp": "yes" if use_peer_ntp else "no",
            "disabled": "true" if disabled else "false",
        }
        if comment:
            payload["comment"] = comment

        if self.demo_mode:
            new_item = {
                ".id": f"*{len(self.mock_dhcp_clients) + 1:x}",
                "interface": interface,
                "add-default-route": payload["add-default-route"],
                "use-peer-dns": payload["use-peer-dns"],
                "use-peer-ntp": payload["use-peer-ntp"],
                "status": "stopped" if disabled else "bound",
                "address": "" if disabled else "192.168.1.105/24",
                "gateway": "" if disabled else "192.168.1.1",
                "disabled": "true" if disabled else "false",
                "comment": comment,
            }
            self.mock_dhcp_clients.append(new_item)
            return {"success": True, "data": new_item}

        return self._request("PUT", "/ip/dhcp-client", json_data=payload)

    def update_dhcp_client(
        self,
        client_id: str,
        interface: Optional[str] = None,
        add_default_route: Optional[bool] = None,
        use_peer_dns: Optional[bool] = None,
        use_peer_ntp: Optional[bool] = None,
        disabled: Optional[bool] = None,
        comment: Optional[str] = None,
    ) -> Dict[str, Any]:
        """PATCH /rest/ip/dhcp-client/{id} (Update)"""
        payload: Dict[str, Any] = {}
        if interface:
            payload["interface"] = interface
        if add_default_route is not None:
            payload["add-default-route"] = "yes" if add_default_route else "no"
        if use_peer_dns is not None:
            payload["use-peer-dns"] = "yes" if use_peer_dns else "no"
        if use_peer_ntp is not None:
            payload["use-peer-ntp"] = "yes" if use_peer_ntp else "no"
        if disabled is not None:
            payload["disabled"] = "true" if disabled else "false"
        if comment is not None:
            payload["comment"] = comment

        if self.demo_mode:
            for item in self.mock_dhcp_clients:
                if item.get(".id") == client_id:
                    if interface:
                        item["interface"] = interface
                    if add_default_route is not None:
                        item["add-default-route"] = payload["add-default-route"]
                    if use_peer_dns is not None:
                        item["use-peer-dns"] = payload["use-peer-dns"]
                    if use_peer_ntp is not None:
                        item["use-peer-ntp"] = payload["use-peer-ntp"]
                    if disabled is not None:
                        item["disabled"] = payload["disabled"]
                        item["status"] = "stopped" if disabled else "bound"
                    if comment is not None:
                        item["comment"] = comment
                    return {"success": True, "data": item}
            return {"success": False, "error": "DHCP Client tidak ditemukan"}

        return self._request("PATCH", f"/ip/dhcp-client/{client_id}", json_data=payload)

    def delete_dhcp_client(self, client_id: str) -> Dict[str, Any]:
        """DELETE /rest/ip/dhcp-client/{id} (Delete)"""
        if self.demo_mode:
            self.mock_dhcp_clients = [
                c for c in self.mock_dhcp_clients if c.get(".id") != client_id
            ]
            return {"success": True}
        return self._request("DELETE", f"/ip/dhcp-client/{client_id}")

    # ==================== 4C. DHCP RELAY (CRUD) ====================

    def get_dhcp_relays(self) -> List[Dict[str, Any]]:
        """GET /rest/ip/dhcp-relay (Read All)"""
        if self.demo_mode:
            return self.mock_dhcp_relays
        res = self._request("GET", "/ip/dhcp-relay")
        data = res.get("data", [])
        return data if isinstance(data, list) else []

    def add_dhcp_relay(
        self,
        name: str,
        interface: str,
        dhcp_server: str,
        local_address: str = "0.0.0.0",
        disabled: bool = False,
    ) -> Dict[str, Any]:
        """PUT /rest/ip/dhcp-relay (Create)"""
        payload: Dict[str, Any] = {
            "name": name,
            "interface": interface,
            "dhcp-server": dhcp_server,
            "disabled": "true" if disabled else "false",
        }
        if local_address:
            payload["local-address"] = local_address

        if self.demo_mode:
            new_item = {
                ".id": f"*{len(self.mock_dhcp_relays) + 1:x}",
                "name": name,
                "interface": interface,
                "dhcp-server": dhcp_server,
                "local-address": local_address or "0.0.0.0",
                "disabled": "true" if disabled else "false",
            }
            self.mock_dhcp_relays.append(new_item)
            return {"success": True, "data": new_item}

        return self._request("PUT", "/ip/dhcp-relay", json_data=payload)

    def update_dhcp_relay(
        self,
        relay_id: str,
        name: Optional[str] = None,
        interface: Optional[str] = None,
        dhcp_server: Optional[str] = None,
        local_address: Optional[str] = None,
        disabled: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """PATCH /rest/ip/dhcp-relay/{id} (Update)"""
        payload: Dict[str, Any] = {}
        if name:
            payload["name"] = name
        if interface:
            payload["interface"] = interface
        if dhcp_server:
            payload["dhcp-server"] = dhcp_server
        if local_address is not None:
            payload["local-address"] = local_address or "0.0.0.0"
        if disabled is not None:
            payload["disabled"] = "true" if disabled else "false"

        if self.demo_mode:
            for item in self.mock_dhcp_relays:
                if item.get(".id") == relay_id:
                    if name:
                        item["name"] = name
                    if interface:
                        item["interface"] = interface
                    if dhcp_server:
                        item["dhcp-server"] = dhcp_server
                    if local_address is not None:
                        item["local-address"] = local_address or "0.0.0.0"
                    if disabled is not None:
                        item["disabled"] = payload["disabled"]
                    return {"success": True, "data": item}
            return {"success": False, "error": "DHCP Relay tidak ditemukan"}

        return self._request("PATCH", f"/ip/dhcp-relay/{relay_id}", json_data=payload)

    def delete_dhcp_relay(self, relay_id: str) -> Dict[str, Any]:
        """DELETE /rest/ip/dhcp-relay/{id} (Delete)"""
        if self.demo_mode:
            self.mock_dhcp_relays = [
                r for r in self.mock_dhcp_relays if r.get(".id") != relay_id
            ]
            return {"success": True}
        return self._request("DELETE", f"/ip/dhcp-relay/{relay_id}")

    # ==================== 5. DHCP LEASES (CRUD) ====================

    def get_dhcp_leases(self) -> List[Dict[str, Any]]:
        """GET /rest/ip/dhcp-server/lease (Read All)"""
        if self.demo_mode:
            return self.mock_dhcp_leases
        res = self._request("GET", "/ip/dhcp-server/lease")
        data = res.get("data", [])
        return data if isinstance(data, list) else []

    def add_static_lease(
        self, address: str, mac_address: str, comment: str = "", server: str = ""
    ) -> Dict[str, Any]:
        """PUT /rest/ip/dhcp-server/lease (Create Static Lease)"""
        payload = {"address": address, "mac-address": mac_address}
        if comment:
            payload["comment"] = comment
        if server:
            payload["server"] = server

        if self.demo_mode:
            new_lease = {
                ".id": f"*{len(self.mock_dhcp_leases) + 1:x}",
                "address": address,
                "mac-address": mac_address,
                "host-name": "Static-Device",
                "server": server or "dhcp-lan",
                "status": "bound",
                "dynamic": "false",
                "comment": comment,
            }
            self.mock_dhcp_leases.append(new_lease)
            return {"success": True, "data": new_lease}

        return self._request("PUT", "/ip/dhcp-server/lease", json_data=payload)

    def update_dhcp_lease(
        self,
        lease_id: str,
        address: Optional[str] = None,
        mac_address: Optional[str] = None,
        comment: Optional[str] = None,
        server: Optional[str] = None,
    ) -> Dict[str, Any]:
        """PATCH /rest/ip/dhcp-server/lease/{id} (Update)"""
        payload: Dict[str, Any] = {}
        if address:
            payload["address"] = address
        if mac_address:
            payload["mac-address"] = mac_address
        if comment is not None:
            payload["comment"] = comment
        if server:
            payload["server"] = server

        if self.demo_mode:
            for item in self.mock_dhcp_leases:
                if item.get(".id") == lease_id:
                    if address:
                        item["address"] = address
                    if mac_address:
                        item["mac-address"] = mac_address
                    if comment is not None:
                        item["comment"] = comment
                    if server:
                        item["server"] = server
                    return {"success": True, "data": item}
            return {"success": False, "error": "Lease tidak ditemukan"}

        return self._request("PATCH", f"/ip/dhcp-server/lease/{lease_id}", json_data=payload)

    def delete_dhcp_lease(self, lease_id: str) -> Dict[str, Any]:
        """DELETE /rest/ip/dhcp-server/lease/{id} (Delete)"""
        if self.demo_mode:
            self.mock_dhcp_leases = [
                x for x in self.mock_dhcp_leases if x.get(".id") != lease_id
            ]
            return {"success": True}
        return self._request("DELETE", f"/ip/dhcp-server/lease/{lease_id}")

    # ==================== 6. IP POOLS (CRUD) ====================

    def get_ip_pools(self) -> List[Dict[str, Any]]:
        """GET /rest/ip/pool (Read All)"""
        if self.demo_mode:
            return self.mock_ip_pools
        res = self._request("GET", "/ip/pool")
        data = res.get("data", [])
        return data if isinstance(data, list) else []

    def add_ip_pool(self, name: str, ranges: str) -> Dict[str, Any]:
        """PUT /rest/ip/pool (Create)"""
        payload = {"name": name, "ranges": ranges}
        if self.demo_mode:
            item = {".id": f"*{len(self.mock_ip_pools) + 1:x}", "name": name, "ranges": ranges}
            self.mock_ip_pools.append(item)
            return {"success": True, "data": item}
        return self._request("PUT", "/ip/pool", json_data=payload)

    def update_ip_pool(self, pool_id: str, name: str, ranges: str) -> Dict[str, Any]:
        """PATCH /rest/ip/pool/{id} (Update)"""
        payload = {"name": name, "ranges": ranges}
        if self.demo_mode:
            for item in self.mock_ip_pools:
                if item.get(".id") == pool_id:
                    item["name"] = name
                    item["ranges"] = ranges
                    return {"success": True, "data": item}
            return {"success": False, "error": "Pool tidak ditemukan"}
        return self._request("PATCH", f"/ip/pool/{pool_id}", json_data=payload)

    def delete_ip_pool(self, pool_id: str) -> Dict[str, Any]:
        """DELETE /rest/ip/pool/{id} (Delete)"""
        if self.demo_mode:
            self.mock_ip_pools = [p for p in self.mock_ip_pools if p.get(".id") != pool_id]
            return {"success": True}
        return self._request("DELETE", f"/ip/pool/{pool_id}")

    # ==================== 7. DNS & DNS STATIC RECORDS (CRUD) ====================

    def get_dns(self) -> Dict[str, Any]:
        """GET /rest/ip/dns (Read DNS Settings)"""
        if self.demo_mode:
            return self.mock_dns
        res = self._request("GET", "/ip/dns")
        return res.get("data", {}) if res.get("success") else {}

    def set_dns(self, servers: str, allow_remote_requests: bool = True) -> Dict[str, Any]:
        """POST /rest/ip/dns/set (fallback PATCH /rest/ip/dns)"""
        payload = {
            "servers": servers,
            "allow-remote-requests": "yes" if allow_remote_requests else "no",
        }
        if self.demo_mode:
            self.mock_dns["servers"] = servers
            self.mock_dns["allow-remote-requests"] = payload["allow-remote-requests"]
            return {"success": True, "dns": self.mock_dns}
        return self._update_singleton("/ip/dns", payload)

    def get_dns_static(self) -> List[Dict[str, Any]]:
        """GET /rest/ip/dns/static (Read DNS Static Records)"""
        if self.demo_mode:
            return self.mock_dns_static
        res = self._request("GET", "/ip/dns/static")
        data = res.get("data", [])
        return data if isinstance(data, list) else []

    def add_dns_static(
        self, name: str, address: str, ttl: str = "1d", comment: str = ""
    ) -> Dict[str, Any]:
        """PUT /rest/ip/dns/static (Create DNS Host Record / Domain)"""
        payload = {
            "name": name.strip(),
            "address": address.strip(),
            "ttl": ttl.strip() or "1d",
        }
        if comment:
            payload["comment"] = comment.strip()

        if self.demo_mode:
            item = {
                ".id": f"*{len(self.mock_dns_static) + 1:x}",
                "name": name.strip(),
                "address": address.strip(),
                "ttl": ttl.strip() or "1d",
                "comment": comment.strip(),
                "disabled": "false",
            }
            self.mock_dns_static.append(item)
            return {"success": True, "data": item}

        return self._request("PUT", "/ip/dns/static", json_data=payload)

    def update_dns_static(
        self,
        dns_id: str,
        name: Optional[str] = None,
        address: Optional[str] = None,
        ttl: Optional[str] = None,
        comment: Optional[str] = None,
    ) -> Dict[str, Any]:
        """PATCH /rest/ip/dns/static/{id} (Update DNS Static Record)"""
        payload: Dict[str, Any] = {}
        if name:
            payload["name"] = name.strip()
        if address:
            payload["address"] = address.strip()
        if ttl:
            payload["ttl"] = ttl.strip()
        if comment is not None:
            payload["comment"] = comment.strip()

        if self.demo_mode:
            for item in self.mock_dns_static:
                if item.get(".id") == dns_id:
                    if name:
                        item["name"] = name.strip()
                    if address:
                        item["address"] = address.strip()
                    if ttl:
                        item["ttl"] = ttl.strip()
                    if comment is not None:
                        item["comment"] = comment.strip()
                    return {"success": True, "data": item}
            return {"success": False, "error": "DNS Static record tidak ditemukan"}

        return self._request("PATCH", f"/ip/dns/static/{dns_id}", json_data=payload)

    def delete_dns_static(self, dns_id: str) -> Dict[str, Any]:
        """DELETE /rest/ip/dns/static/{id} (Delete DNS Static Record)"""
        if self.demo_mode:
            self.mock_dns_static = [
                d for d in self.mock_dns_static if d.get(".id") != dns_id
            ]
            return {"success": True}
        return self._request("DELETE", f"/ip/dns/static/{dns_id}")

    # ==================== 8. FIREWALL FILTER & NAT (CRUD) ====================

    def get_firewall_filters(self) -> List[Dict[str, Any]]:
        """GET /rest/ip/firewall/filter (Read All)"""
        if self.demo_mode:
            return self.mock_firewall_filters
        res = self._request("GET", "/ip/firewall/filter")
        data = res.get("data", [])
        return data if isinstance(data, list) else []

    def add_firewall_filter(
        self,
        chain: str,
        action: str,
        protocol: str = "",
        port: str = "",
        comment: str = "",
    ) -> Dict[str, Any]:
        """PUT /rest/ip/firewall/filter (Create)"""
        payload = {"chain": chain, "action": action}
        if protocol:
            payload["protocol"] = protocol
        if port:
            payload["dst-port"] = port
        if comment:
            payload["comment"] = comment

        if self.demo_mode:
            item = {
                ".id": f"*{len(self.mock_firewall_filters) + 1:x}",
                "chain": chain,
                "action": action,
                "protocol": protocol,
                "dst-port": port,
                "comment": comment,
                "bytes": "0",
                "packets": "0",
                "disabled": "false",
            }
            self.mock_firewall_filters.append(item)
            return {"success": True, "data": item}

        return self._request("PUT", "/ip/firewall/filter", json_data=payload)

    def update_firewall_filter(
        self,
        rule_id: str,
        chain: str,
        action: str,
        protocol: str = "",
        port: str = "",
        comment: str = "",
    ) -> Dict[str, Any]:
        """PATCH /rest/ip/firewall/filter/{id} (Update)"""
        payload = {"chain": chain, "action": action}
        if protocol:
            payload["protocol"] = protocol
        if port:
            payload["dst-port"] = port
        if comment is not None:
            payload["comment"] = comment

        if self.demo_mode:
            for item in self.mock_firewall_filters:
                if item.get(".id") == rule_id:
                    item["chain"] = chain
                    item["action"] = action
                    item["protocol"] = protocol
                    item["dst-port"] = port
                    item["comment"] = comment
                    return {"success": True, "data": item}
            return {"success": False, "error": "Filter rule tidak ditemukan"}

        return self._request("PATCH", f"/ip/firewall/filter/{rule_id}", json_data=payload)

    def get_firewall_nats(self) -> List[Dict[str, Any]]:
        """GET /rest/ip/firewall/nat (Read All)"""
        if self.demo_mode:
            return self.mock_firewall_nats
        res = self._request("GET", "/ip/firewall/nat")
        data = res.get("data", [])
        return data if isinstance(data, list) else []

    def add_firewall_nat(
        self,
        chain: str,
        action: str,
        out_interface: str = "",
        to_addresses: str = "",
        comment: str = "",
    ) -> Dict[str, Any]:
        """PUT /rest/ip/firewall/nat (Create)"""
        payload = {"chain": chain, "action": action}
        if out_interface:
            payload["out-interface"] = out_interface
        if to_addresses:
            payload["to-addresses"] = to_addresses
        if comment:
            payload["comment"] = comment

        if self.demo_mode:
            item = {
                ".id": f"*{len(self.mock_firewall_nats) + 1:x}",
                "chain": chain,
                "action": action,
                "out-interface": out_interface,
                "to-addresses": to_addresses,
                "comment": comment,
                "bytes": "0",
                "packets": "0",
                "disabled": "false",
            }
            self.mock_firewall_nats.append(item)
            return {"success": True, "data": item}

        return self._request("PUT", "/ip/firewall/nat", json_data=payload)

    def update_firewall_nat(
        self,
        rule_id: str,
        chain: str,
        action: str,
        out_interface: str = "",
        to_addresses: str = "",
        comment: str = "",
    ) -> Dict[str, Any]:
        """PATCH /rest/ip/firewall/nat/{id} (Update)"""
        payload = {"chain": chain, "action": action}
        if out_interface:
            payload["out-interface"] = out_interface
        if to_addresses:
            payload["to-addresses"] = to_addresses
        if comment is not None:
            payload["comment"] = comment

        if self.demo_mode:
            for item in self.mock_firewall_nats:
                if item.get(".id") == rule_id:
                    item["chain"] = chain
                    item["action"] = action
                    item["out-interface"] = out_interface
                    item["to-addresses"] = to_addresses
                    item["comment"] = comment
                    return {"success": True, "data": item}
            return {"success": False, "error": "NAT rule tidak ditemukan"}

        return self._request("PATCH", f"/ip/firewall/nat/{rule_id}", json_data=payload)

    def delete_firewall_rule(self, rule_type: str, rule_id: str) -> Dict[str, Any]:
        """DELETE /rest/ip/firewall/{type}/{id} (Delete Filter or NAT Rule)"""
        endpoint = "filter" if rule_type == "filter" else "nat"
        if self.demo_mode:
            if rule_type == "filter":
                self.mock_firewall_filters = [
                    x for x in self.mock_firewall_filters if x.get(".id") != rule_id
                ]
            else:
                self.mock_firewall_nats = [
                    x for x in self.mock_firewall_nats if x.get(".id") != rule_id
                ]
            return {"success": True}

        return self._request("DELETE", f"/ip/firewall/{endpoint}/{rule_id}")

    # ==================== 9. HOTSPOT (CRUD) ====================

    def get_hotspot_active(self) -> List[Dict[str, Any]]:
        """GET /rest/ip/hotspot/active (Read Active Users)"""
        if self.demo_mode:
            return self.mock_hotspot_active
        res = self._request("GET", "/ip/hotspot/active")
        data = res.get("data", [])
        return data if isinstance(data, list) else []

    def delete_hotspot_active(self, session_id: str) -> Dict[str, Any]:
        """DELETE /rest/ip/hotspot/active/{id} (Disconnect / Kick Active User Session)"""
        if self.demo_mode:
            self.mock_hotspot_active = [
                a for a in self.mock_hotspot_active if a.get(".id") != session_id
            ]
            return {"success": True, "message": "User hotspot berhasil diputuskan"}

        res = self._request("DELETE", f"/ip/hotspot/active/{session_id}")
        return res

    def get_hotspot_users(self) -> List[Dict[str, Any]]:
        """GET /rest/ip/hotspot/user (Read User Database)"""
        if self.demo_mode:
            return self.mock_hotspot_users
        res = self._request("GET", "/ip/hotspot/user")
        data = res.get("data", [])
        return data if isinstance(data, list) else []

    def get_hotspot_profiles(self) -> List[Dict[str, Any]]:
        """GET /rest/ip/hotspot/user/profile (Read User Profiles)"""
        if self.demo_mode:
            return self.mock_hotspot_profiles
        res = self._request("GET", "/ip/hotspot/user/profile")
        data = res.get("data", [])
        return data if isinstance(data, list) else []

    def add_hotspot_user(
        self, name: str, password: str, profile: str = "default", comment: str = ""
    ) -> Dict[str, Any]:
        """PUT /rest/ip/hotspot/user (Create User Account)"""
        payload = {"name": name, "password": password, "profile": profile or "default"}
        if comment:
            payload["comment"] = comment

        if self.demo_mode:
            item = {
                ".id": f"*{len(self.mock_hotspot_users) + 1:x}",
                "name": name,
                "profile": profile or "default",
                "comment": comment,
                "bytes-in": "0",
                "bytes-out": "0",
            }
            self.mock_hotspot_users.append(item)
            return {"success": True, "data": item}

        return self._request("PUT", "/ip/hotspot/user", json_data=payload)

    def update_hotspot_user(
        self,
        user_id: str,
        name: str,
        password: str = "",
        profile: str = "default",
        comment: str = "",
    ) -> Dict[str, Any]:
        """PATCH /rest/ip/hotspot/user/{id} (Update User Account)"""
        payload = {"name": name, "profile": profile or "default"}
        if password:
            payload["password"] = password
        if comment is not None:
            payload["comment"] = comment

        if self.demo_mode:
            for item in self.mock_hotspot_users:
                if item.get(".id") == user_id:
                    item["name"] = name
                    item["profile"] = profile or "default"
                    item["comment"] = comment
                    return {"success": True, "data": item}
            return {"success": False, "error": "User hotspot tidak ditemukan"}

        return self._request("PATCH", f"/ip/hotspot/user/{user_id}", json_data=payload)

    def delete_hotspot_user(self, user_id: str) -> Dict[str, Any]:
        """DELETE /rest/ip/hotspot/user/{id} (Delete User Account)"""
        if self.demo_mode:
            self.mock_hotspot_users = [
                u for u in self.mock_hotspot_users if u.get(".id") != user_id
            ]
            return {"success": True}

        return self._request("DELETE", f"/ip/hotspot/user/{user_id}")

    # ==================== 10. CONNECTIONS & LOGS ====================

    def get_connections(self, limit: int = 40) -> List[Dict[str, Any]]:
        """GET /rest/ip/firewall/connection"""
        if self.demo_mode:
            return self._generate_mock_connections(limit)
        res = self._request("GET", "/ip/firewall/connection")
        data = res.get("data", [])
        return data[:limit] if isinstance(data, list) else []

    def get_logs(self, limit: int = 50) -> List[Dict[str, Any]]:
        """GET /rest/log"""
        if self.demo_mode:
            return self._get_mock_logs(limit)
        res = self._request("GET", "/log")
        data = res.get("data", [])
        if isinstance(data, list):
            return list(reversed(data[-limit:]))
        return []

    @staticmethod
    def _parse_ros_datetime(
        raw_str: str, fallback_date: Optional[str] = None
    ) -> Optional[datetime]:
        """Parse berbagai format timestamp RouterOS v7 (ISO, jan/02/2026, jam saja)."""
        if not raw_str:
            return None
        s = str(raw_str).strip()
        if not s:
            return None

        # 1. ISO penuh: 2026-07-29 13:06:21
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
            try:
                return datetime.strptime(s[:19], fmt)
            except ValueError:
                pass

        # 2. Format bulan teks RouterOS: jul/29/2026 13:06:21
        try:
            parts = s.split()
            if len(parts) == 2 and "/" in parts[0]:
                d_parts = parts[0].split("/")
                if len(d_parts) == 3:
                    return datetime.strptime(
                        f"{d_parts[0].title()}/{d_parts[1]}/{d_parts[2]} {parts[1]}",
                        "%b/%d/%Y %H:%M:%S",
                    )
                if len(d_parts) == 2:
                    year = datetime.now().year
                    if fallback_date and len(fallback_date) >= 4 and fallback_date[:4].isdigit():
                        year = int(fallback_date[:4])
                    return datetime.strptime(
                        f"{d_parts[0].title()}/{d_parts[1]}/{year} {parts[1]}",
                        "%b/%d/%Y %H:%M:%S",
                    )
        except ValueError:
            pass

        # 3. Jam saja: 13:06:21 (log hari yang sama pada build RouterOS tertentu)
        if len(s) == 8 and s.count(":") == 2:
            base_date = None
            if fallback_date:
                fb = str(fallback_date).strip()
                for dfmt in ("%Y-%m-%d", "%b/%d/%Y"):
                    try:
                        fb_in = fb.title() if dfmt == "%b/%d/%Y" else fb
                        base_date = datetime.strptime(fb_in, dfmt).date()
                        break
                    except ValueError:
                        pass
            if base_date is None:
                base_date = datetime.now().date()
            try:
                t_obj = datetime.strptime(s, "%H:%M:%S").time()
                return datetime.combine(base_date, t_obj)
            except ValueError:
                pass

        return None

    def get_synced_logs(
        self, limit: int = 50, client_now_iso: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Ambil log RouterOS beserta normalisasi waktu terhadap jam lokal aktual.
        Mengatasi router tanpa baterai RTC (mis. RB941-2nD) yang jamnya tertinggal.
        """
        raw_logs = self.get_logs(limit=limit)

        reference_now = datetime.now()
        if client_now_iso:
            parsed_client = self._parse_ros_datetime(client_now_iso.replace("T", " "))
            if parsed_client:
                reference_now = parsed_client

        clock_data = self.get_clock()
        r_date = str(clock_data.get("date", "")).strip()
        r_time = str(clock_data.get("time", "")).strip()
        router_dt = self._parse_ros_datetime(f"{r_date} {r_time}".strip())

        is_synced = True
        offset: Optional[timedelta] = None
        offset_seconds = 0

        if router_dt is not None:
            diff = reference_now - router_dt
            offset_seconds = int(round(diff.total_seconds()))
            if abs(offset_seconds) > 60:
                is_synced = False
                offset = diff
                self._pre_sync_clock_offset = diff

        normalized_logs: List[Dict[str, Any]] = []
        for entry in raw_logs:
            item = dict(entry)
            raw_time = str(item.get("time", "")).strip()
            log_dt = self._parse_ros_datetime(raw_time, fallback_date=r_date)
            adjusted = False

            if log_dt is not None:
                final_dt = log_dt
                if not is_synced and offset is not None:
                    # Jika jam router belum sinkron, koreksi log yg selisihnya > 2 menit dari waktu lokal
                    if abs((reference_now - log_dt).total_seconds()) > 120:
                        final_dt = log_dt + offset
                        adjusted = True
                elif is_synced and self._pre_sync_clock_offset is not None:
                    # Setelah user klik sinkronisasi jam, log lama di buffer RAM masih bawa tanggal lama
                    if abs((reference_now - log_dt).total_seconds()) > 3600:
                        final_dt = log_dt + self._pre_sync_clock_offset
                        adjusted = True

                item["raw_time"] = raw_time
                item["time_adjusted"] = adjusted
                item["time"] = final_dt.strftime("%Y-%m-%d %H:%M:%S")
            else:
                item["raw_time"] = raw_time
                item["time_adjusted"] = False

            normalized_logs.append(item)

        return {
            "logs": normalized_logs,
            "clock": {
                "router_time": router_dt.strftime("%Y-%m-%d %H:%M:%S") if router_dt else None,
                "local_time": reference_now.strftime("%Y-%m-%d %H:%M:%S"),
                "timezone": clock_data.get("time-zone-name", "-"),
                "synced": is_synced,
                "offset_seconds": offset_seconds,
            },
        }

    # ==================== SIMULATION / MOCK DATA ENGINE ====================

    def _init_mock_data(self):
        """Membuat data realistis dan stateful untuk pengujian simulasi lab TR"""
        self.mock_identity = {"name": "Lab-MikroTik-RouterOS"}
        now_dt = datetime.now()
        self.mock_clock = {
            "date": now_dt.strftime("%Y-%m-%d"),
            "time": now_dt.strftime("%H:%M:%S"),
            "time-zone-name": "Asia/Jakarta",
            "gmt-offset": "+07:00",
            "time-zone-autodetect": "false",
        }
        self.mock_routerboard = {
            "routerboard": "true",
            "model": "RB4011iGS+5HacQ2HnD-IN",
            "serial-number": "H7E09923LK4",
            "current-firmware": "7.15.2",
            "upgrade-firmware": "7.15.2",
        }
        self.mock_resource = {
            "uptime": "14d 6h 32m 11s",
            "version": "7.15.2 (stable)",
            "build-time": "2024-06-15 11:20:41",
            "free-memory": 894524416,
            "total-memory": 1073741824,
            "cpu": "ARM 4-Core",
            "cpu-count": 4,
            "cpu-frequency": 1400,
            "cpu-load": 12,
            "free-hdd-space": 498565120,
            "total-hdd-space": 536870912,
            "architecture-name": "arm",
            "board-name": "RB4011iGS+",
            "platform": "MikroTik",
        }
        self.mock_interfaces = [
            {
                ".id": "*1",
                "name": "ether1-gateway",
                "type": "ether",
                "mtu": "1500",
                "mac-address": "DC:2C:6E:11:A2:01",
                "running": "true",
                "disabled": "false",
                "comment": "Uplink ISP Fiber",
                "rx-byte": 12456789012,
                "tx-byte": 5432198765,
                "rx-bps": 14500000,
                "tx-bps": 4200000,
            },
            {
                ".id": "*2",
                "name": "ether2-lan",
                "type": "ether",
                "mtu": "1500",
                "mac-address": "DC:2C:6E:11:A2:02",
                "running": "true",
                "disabled": "false",
                "comment": "LAN Internal Office",
                "rx-byte": 4321987654,
                "tx-byte": 11456789012,
                "rx-bps": 3800000,
                "tx-bps": 12400000,
            },
            {
                ".id": "*3",
                "name": "ether3-hotspot",
                "type": "ether",
                "mtu": "1500",
                "mac-address": "DC:2C:6E:11:A2:03",
                "running": "true",
                "disabled": "false",
                "comment": "Access Point Hotspot",
                "rx-byte": 1821987654,
                "tx-byte": 4145678901,
                "rx-bps": 1200000,
                "tx-bps": 3600000,
            },
            {
                ".id": "*4",
                "name": "wlan1-guest",
                "type": "wlan",
                "mtu": "1500",
                "mac-address": "DC:2C:6E:11:A2:04",
                "running": "true",
                "disabled": "false",
                "comment": "WiFi Lab 5GHz",
                "rx-byte": 821987654,
                "tx-byte": 1945678901,
                "rx-bps": 850000,
                "tx-bps": 2100000,
            },
        ]
        self.mock_ip_addresses = [
            {
                ".id": "*1",
                "address": "192.168.1.100/24",
                "network": "192.168.1.0",
                "interface": "ether1-gateway",
                "disabled": "false",
                "comment": "WAN IP Static",
            },
            {
                ".id": "*2",
                "address": "10.10.10.1/24",
                "network": "10.10.10.0",
                "interface": "ether2-lan",
                "disabled": "false",
                "comment": "LAN Gateway",
            },
            {
                ".id": "*3",
                "address": "172.16.0.1/22",
                "network": "172.16.0.0",
                "interface": "ether3-hotspot",
                "disabled": "false",
                "comment": "Hotspot Gateway",
            },
        ]
        self.mock_dhcp_servers = [
            {
                ".id": "*1",
                "name": "dhcp-lan",
                "interface": "ether2-lan",
                "lease-time": "1d",
                "address-pool": "pool-lan",
                "disabled": "false",
            },
            {
                ".id": "*2",
                "name": "dhcp-hotspot",
                "interface": "ether3-hotspot",
                "lease-time": "1h",
                "address-pool": "pool-hotspot",
                "disabled": "false",
            },
        ]
        self.mock_dhcp_clients = [
            {
                ".id": "*1",
                "interface": "ether1-gateway",
                "add-default-route": "yes",
                "use-peer-dns": "yes",
                "use-peer-ntp": "yes",
                "status": "bound",
                "address": "192.168.1.100/24",
                "gateway": "192.168.1.1",
                "disabled": "false",
                "comment": "WAN DHCP Client ISP",
            }
        ]
        self.mock_dhcp_relays = [
            {
                ".id": "*1",
                "name": "relay-cabang",
                "interface": "ether3-hotspot",
                "dhcp-server": "10.10.10.1",
                "local-address": "0.0.0.0",
                "disabled": "false",
            }
        ]
        self.mock_dhcp_leases = [
            {
                ".id": "*1",
                "address": "10.10.10.15",
                "mac-address": "40:8D:5C:33:91:02",
                "host-name": "Laptop-Dosen",
                "server": "dhcp-lan",
                "status": "bound",
                "dynamic": "false",
                "comment": "Ruang Dosen",
            },
            {
                ".id": "*2",
                "address": "10.10.10.24",
                "mac-address": "A4:C3:F0:8A:1E:44",
                "host-name": "PC-Lab-01",
                "server": "dhcp-lan",
                "status": "bound",
                "dynamic": "true",
                "comment": "Client Lab Komputer",
            },
            {
                ".id": "*3",
                "address": "172.16.1.45",
                "mac-address": "BC:D1:1F:55:62:EE",
                "host-name": "iPhone-15-Pro",
                "server": "dhcp-hotspot",
                "status": "bound",
                "dynamic": "true",
                "comment": "User Hotspot",
            },
            {
                ".id": "*4",
                "address": "172.16.1.88",
                "mac-address": "88:28:B3:99:11:AB",
                "host-name": "Samsung-Galaxy-S24",
                "server": "dhcp-hotspot",
                "status": "bound",
                "dynamic": "true",
                "comment": "User Hotspot",
            },
        ]
        self.mock_ip_pools = [
            {".id": "*1", "name": "pool-lan", "ranges": "10.10.10.10-10.10.10.250"},
            {".id": "*2", "name": "pool-hotspot", "ranges": "172.16.1.10-172.16.3.250"},
        ]
        self.mock_dns = {
            "servers": "1.1.1.1,8.8.8.8",
            "dynamic-servers": "192.168.1.1",
            "allow-remote-requests": "yes",
            "cache-size": "2048KiB",
            "cache-used": "428KiB",
        }
        self.mock_dns_static = [
            {
                ".id": "*1",
                "name": "dashboard.lab",
                "address": "192.168.1.100",
                "ttl": "1d",
                "comment": "Domain Lokal Dashboard MikroTik TR",
                "disabled": "false",
            },
            {
                ".id": "*2",
                "name": "router.lan",
                "address": "10.10.10.1",
                "ttl": "1d",
                "comment": "Router Gateway DNS Host",
                "disabled": "false",
            },
        ]
        self.mock_firewall_filters = [
            {
                ".id": "*1",
                "chain": "input",
                "action": "accept",
                "protocol": "icmp",
                "comment": "Izinkan ICMP Ping",
                "bytes": "452010",
                "packets": "5420",
                "disabled": "false",
            },
            {
                ".id": "*2",
                "chain": "input",
                "action": "accept",
                "protocol": "tcp",
                "dst-port": "443,80,8291",
                "comment": "Akses Manajemen Web & Winbox",
                "bytes": "8920110",
                "packets": "45900",
                "disabled": "false",
            },
            {
                ".id": "*3",
                "chain": "forward",
                "action": "drop",
                "protocol": "tcp",
                "dst-port": "23,445",
                "comment": "Block Telnet & SMB WAN",
                "bytes": "12904",
                "packets": "184",
                "disabled": "false",
            },
        ]
        self.mock_firewall_nats = [
            {
                ".id": "*1",
                "chain": "srcnat",
                "action": "masquerade",
                "out-interface": "ether1-gateway",
                "comment": "NAT Masquerade Internet WAN",
                "bytes": "16548920100",
                "packets": "19845200",
                "disabled": "false",
            }
        ]
        self.mock_hotspot_active = [
            {
                ".id": "*1",
                "user": "mahasiswa01",
                "address": "172.16.1.45",
                "mac-address": "BC:D1:1F:55:62:EE",
                "uptime": "2h 15m",
                "bytes-in": "125489000",
                "bytes-out": "845201000",
            },
            {
                ".id": "*2",
                "user": "tamu_seminar",
                "address": "172.16.1.88",
                "mac-address": "88:28:B3:99:11:AB",
                "uptime": "48m 10s",
                "bytes-in": "45120000",
                "bytes-out": "154200000",
            },
        ]
        self.mock_hotspot_users = [
            {
                ".id": "*1",
                "name": "mahasiswa01",
                "profile": "paket-2mbps",
                "comment": "Akun TR Mahasiswa",
                "bytes-in": "245000000",
                "bytes-out": "1200000000",
            },
            {
                ".id": "*2",
                "name": "dosen_penguji",
                "profile": "unlimited",
                "comment": "Akses Prioritas",
                "bytes-in": "850000000",
                "bytes-out": "4500000000",
            },
            {
                ".id": "*3",
                "name": "tamu_seminar",
                "profile": "tamu-1hari",
                "comment": "Voucher Hotspot",
                "bytes-in": "45120000",
                "bytes-out": "154200000",
            },
        ]
        self.mock_hotspot_profiles = [
            {".id": "*1", "name": "default", "rate-limit": "1M/1M"},
            {".id": "*2", "name": "paket-2mbps", "rate-limit": "2M/2M"},
            {".id": "*3", "name": "unlimited", "rate-limit": "50M/50M"},
            {".id": "*4", "name": "tamu-1hari", "rate-limit": "512k/1M"},
        ]

    def _update_mock_resource(self):
        self.mock_resource["cpu-load"] = random.randint(8, 38)
        base_mem = 850000000
        self.mock_resource["free-memory"] = base_mem + random.randint(-40000000, 40000000)

    def _update_mock_interface_stats(self):
        for iface in self.mock_interfaces:
            if iface.get("disabled") == "false":
                rx_delta = random.randint(400000, 3500000)
                tx_delta = random.randint(300000, 2800000)
                iface["rx-byte"] = iface.get("rx-byte", 0) + rx_delta
                iface["tx-byte"] = iface.get("tx-byte", 0) + tx_delta
                iface["rx-bps"] = rx_delta * 8
                iface["tx-bps"] = tx_delta * 8

    def _generate_mock_connections(self, limit: int) -> List[Dict[str, Any]]:
        protocols = ["tcp", "udp", "icmp"]
        states = ["established", "new", "related"]
        sample_conns = []
        for i in range(min(limit, 25)):
            proto = random.choice(protocols)
            sport = random.randint(30000, 65000)
            dport = random.choice([80, 443, 53, 8080, 22, 8291, 3306])
            sample_conns.append(
                {
                    ".id": f"*{i+1:x}",
                    "protocol": proto,
                    "src-address": f"10.10.10.{random.randint(10, 50)}:{sport}",
                    "dst-address": f"{random.randint(50, 190)}.{random.randint(1, 250)}.{random.randint(1, 250)}.{random.randint(1, 250)}:{dport}",
                    "reply-src-address": f"192.168.1.100:{sport}",
                    "reply-dst-address": f"10.10.10.{random.randint(10, 50)}:{sport}",
                    "tcp-state": random.choice(states) if proto == "tcp" else "",
                    "timeout": f"{random.randint(10, 3600)}s",
                    "orig-bytes": f"{random.randint(1200, 850000)}",
                    "orig-packets": f"{random.randint(10, 1200)}",
                }
            )
        return sample_conns

    def _get_mock_logs(self, limit: int) -> List[Dict[str, Any]]:
        messages = [
            ("system,info", "user admin logged in from 10.10.10.15 via rest"),
            ("dhcp,info", "dhcp-lan assigned 10.10.10.24 to A4:C3:F0:8A:1E:44"),
            ("firewall,info", "forward: in:ether2-lan out:ether1-gateway, proto TCP (SYN), 10.10.10.24:54122->1.1.1.1:443"),
            ("dns,packet", "query: google.com type A from 10.10.10.15"),
            ("interface,info", "ether1-gateway link up (speed 1Gbps, full duplex)"),
            ("system,info", "configuration changed by admin via web-dashboard"),
            ("hotspot,info", "mahasiswa01 (172.16.1.45): logged in"),
            ("system,warning", "high CPU usage detected: 42% on Core 2"),
            ("dhcp,info", "dhcp-hotspot assigned 172.16.1.88 to 88:28:B3:99:11:AB"),
            ("ntp,info", "time synchronized with id.pool.ntp.org"),
        ]
        logs = []
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for i, (topics, msg) in enumerate(messages[:limit]):
            logs.append(
                {
                    ".id": f"*{i+1:x}",
                    "time": now,
                    "topics": topics,
                    "message": msg,
                }
            )
        return logs
