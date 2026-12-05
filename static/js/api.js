/* MADE BY AI:
1. Gemini 3.8 Flash (High)
2. Claude Sonnet 4.6 (Thinking)
3. Claude Opus 4.6 Thinking
4. GPT OSS 120B (Medium) */

/**
 * MIKROTIK REST API CLIENT (FRONTEND CONNECTOR)
 * Berkomunikasi dengan Flask Backend yang merepresentasikan REST API MikroTik RouterOS v7.
 * Mengikuti standar metode HTTP RESTful: GET, POST (Create), PATCH/PUT (Update), DELETE (Delete).
 */

const API = {
  async request(endpoint, options = {}) {
    try {
      const res = await fetch(endpoint, {
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json',
          ...(options.headers || {})
        },
        ...options
      });

      const data = await res.json();
      if (!res.ok || data.success === false) {
        if (res.status === 401 && !endpoint.includes('/api/auth/login')) {
          // Sesi expired atau belum login
          window.dispatchEvent(new CustomEvent('mikrotik:unauthorized'));
        }
        throw new Error(data.message || data.error || `HTTP error ${res.status}`);
      }
      return data;
    } catch (err) {
      console.error(`API Error on ${options.method || 'GET'} ${endpoint}:`, err);
      throw err;
    }
  },

  // ==================== AUTH ====================
  login(payload) {
    return this.request('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload)
    });
  },

  logout() {
    return this.request('/api/auth/logout', { method: 'POST' });
  },

  checkAuthStatus() {
    return this.request('/api/auth/status');
  },

  // ==================== DASHBOARD & MONITORING ====================
  getDashboardSummary() {
    return this.request('/api/dashboard/summary');
  },

  getTraffic() {
    return this.request('/api/monitoring/traffic');
  },

  getResources() {
    return this.request('/api/monitoring/resources');
  },

  getConnections(limit = 40) {
    return this.request(`/api/monitoring/connections?limit=${limit}`);
  },

  getLogs(limit = 50) {
    const now = new Date();
    const pad = (n) => String(n).padStart(2, '0');
    const localTs = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`;
    return this.request(`/api/monitoring/logs?limit=${limit}&client_time=${encodeURIComponent(localTs)}`);
  },

  // ==================== INTERFACES ====================
  getInterfaces() {
    return this.request('/api/interfaces');
  },

  getInterface(id) {
    return this.request(`/api/interfaces/${encodeURIComponent(id)}`);
  },

  updateInterface(id, payload) {
    return this.request(`/api/interfaces/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload)
    });
  },

  toggleInterface(id, disabled) {
    return this.request(`/api/interfaces/${encodeURIComponent(id)}/toggle`, {
      method: 'POST',
      body: JSON.stringify({ disabled })
    });
  },

  // ==================== IP ADDRESSES ====================
  getIpAddresses() {
    return this.request('/api/ip/addresses');
  },

  getIpAddress(id) {
    return this.request(`/api/ip/addresses/${encodeURIComponent(id)}`);
  },

  addIpAddress(address, iface, comment) {
    return this.request('/api/ip/addresses', {
      method: 'POST',
      body: JSON.stringify({ address, interface: iface, comment })
    });
  },

  updateIpAddress(id, address, iface, comment) {
    return this.request(`/api/ip/addresses/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify({ address, interface: iface, comment })
    });
  },

  deleteIpAddress(id) {
    return this.request(`/api/ip/addresses/${encodeURIComponent(id)}`, {
      method: 'DELETE'
    });
  },

  // ==================== DHCP SERVERS ====================
  getDhcpServers() {
    return this.request('/api/ip/dhcp-servers');
  },

  getDhcpServer(id) {
    return this.request(`/api/ip/dhcp-servers/${encodeURIComponent(id)}`);
  },

  addDhcpServer(payload) {
    return this.request('/api/ip/dhcp-servers', {
      method: 'POST',
      body: JSON.stringify(payload)
    });
  },

  updateDhcpServer(id, payload) {
    return this.request(`/api/ip/dhcp-servers/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload)
    });
  },

  deleteDhcpServer(id) {
    return this.request(`/api/ip/dhcp-servers/${encodeURIComponent(id)}`, {
      method: 'DELETE'
    });
  },

  // ==================== DHCP CLIENTS ====================
  getDhcpClients() {
    return this.request('/api/ip/dhcp-clients');
  },

  getDhcpClient(id) {
    return this.request(`/api/ip/dhcp-clients/${encodeURIComponent(id)}`);
  },

  addDhcpClient(payload) {
    return this.request('/api/ip/dhcp-clients', {
      method: 'POST',
      body: JSON.stringify(payload)
    });
  },

  updateDhcpClient(id, payload) {
    return this.request(`/api/ip/dhcp-clients/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload)
    });
  },

  deleteDhcpClient(id) {
    return this.request(`/api/ip/dhcp-clients/${encodeURIComponent(id)}`, {
      method: 'DELETE'
    });
  },

  // ==================== DHCP RELAYS ====================
  getDhcpRelays() {
    return this.request('/api/ip/dhcp-relays');
  },

  getDhcpRelay(id) {
    return this.request(`/api/ip/dhcp-relays/${encodeURIComponent(id)}`);
  },

  addDhcpRelay(payload) {
    return this.request('/api/ip/dhcp-relays', {
      method: 'POST',
      body: JSON.stringify(payload)
    });
  },

  updateDhcpRelay(id, payload) {
    return this.request(`/api/ip/dhcp-relays/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload)
    });
  },

  deleteDhcpRelay(id) {
    return this.request(`/api/ip/dhcp-relays/${encodeURIComponent(id)}`, {
      method: 'DELETE'
    });
  },

  // ==================== DHCP LEASES ====================
  getDhcpLeases() {
    return this.request('/api/ip/dhcp-leases');
  },

  getDhcpLease(id) {
    return this.request(`/api/ip/dhcp-leases/${encodeURIComponent(id)}`);
  },

  addDhcpLease(address, mac, comment) {
    return this.request('/api/ip/dhcp-leases', {
      method: 'POST',
      body: JSON.stringify({ address, mac_address: mac, comment })
    });
  },

  updateDhcpLease(id, address, mac, comment) {
    return this.request(`/api/ip/dhcp-leases/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify({ address, mac_address: mac, comment })
    });
  },

  deleteDhcpLease(id) {
    return this.request(`/api/ip/dhcp-leases/${encodeURIComponent(id)}`, {
      method: 'DELETE'
    });
  },

  // ==================== IP POOLS ====================
  getIpPools() {
    return this.request('/api/ip/pools');
  },

  getIpPool(id) {
    return this.request(`/api/ip/pools/${encodeURIComponent(id)}`);
  },

  addIpPool(name, ranges) {
    return this.request('/api/ip/pools', {
      method: 'POST',
      body: JSON.stringify({ name, ranges })
    });
  },

  updateIpPool(id, name, ranges) {
    return this.request(`/api/ip/pools/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify({ name, ranges })
    });
  },

  deleteIpPool(id) {
    return this.request(`/api/ip/pools/${encodeURIComponent(id)}`, {
      method: 'DELETE'
    });
  },

  // ==================== DNS & DNS STATIC (DOMAIN RECORDS) ====================
  getDns() {
    return this.request('/api/ip/dns');
  },

  updateDns(servers, allowRemote) {
    return this.request('/api/ip/dns', {
      method: 'POST',
      body: JSON.stringify({ servers, allow_remote_requests: allowRemote })
    });
  },

  getDnsStatic() {
    return this.request('/api/ip/dns/static');
  },

  getSingleDnsStatic(id) {
    return this.request(`/api/ip/dns/static/${encodeURIComponent(id)}`);
  },

  addDnsStatic(payload) {
    return this.request('/api/ip/dns/static', {
      method: 'POST',
      body: JSON.stringify(payload)
    });
  },

  updateDnsStatic(id, payload) {
    return this.request(`/api/ip/dns/static/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload)
    });
  },

  deleteDnsStatic(id) {
    return this.request(`/api/ip/dns/static/${encodeURIComponent(id)}`, {
      method: 'DELETE'
    });
  },

  // ==================== FIREWALL FILTERS & NAT ====================
  getFirewallFilters() {
    return this.request('/api/firewall/filters');
  },

  addFirewallFilter(payload) {
    return this.request('/api/firewall/filters', {
      method: 'POST',
      body: JSON.stringify(payload)
    });
  },

  updateFirewallFilter(id, payload) {
    return this.request(`/api/firewall/filters/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload)
    });
  },

  deleteFirewallFilter(id) {
    return this.request(`/api/firewall/filters/${encodeURIComponent(id)}`, {
      method: 'DELETE'
    });
  },

  getFirewallNats() {
    return this.request('/api/firewall/nats');
  },

  addFirewallNat(payload) {
    return this.request('/api/firewall/nats', {
      method: 'POST',
      body: JSON.stringify(payload)
    });
  },

  updateFirewallNat(id, payload) {
    return this.request(`/api/firewall/nats/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload)
    });
  },

  deleteFirewallNat(id) {
    return this.request(`/api/firewall/nats/${encodeURIComponent(id)}`, {
      method: 'DELETE'
    });
  },

  // ==================== HOTSPOT ====================
  getHotspotActive() {
    return this.request('/api/hotspot/active');
  },

  kickHotspotActive(id) {
    return this.request(`/api/hotspot/active/${encodeURIComponent(id)}`, {
      method: 'DELETE'
    });
  },

  getHotspotProfiles() {
    return this.request('/api/hotspot/profiles');
  },

  getHotspotUsers() {
    return this.request('/api/hotspot/users');
  },

  addHotspotUser(payload) {
    return this.request('/api/hotspot/users', {
      method: 'POST',
      body: JSON.stringify(payload)
    });
  },

  updateHotspotUser(id, payload) {
    return this.request(`/api/hotspot/users/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload)
    });
  },

  deleteHotspotUser(id) {
    return this.request(`/api/hotspot/users/${encodeURIComponent(id)}`, {
      method: 'DELETE'
    });
  },

  // ==================== SYSTEM ====================
  getIdentity() {
    return this.request('/api/system/identity');
  },

  setIdentity(name) {
    return this.request('/api/system/identity', {
      method: 'POST',
      body: JSON.stringify({ name })
    });
  },

  getClock() {
    return this.request('/api/system/clock');
  },

  syncClock(payload) {
    return this.request('/api/system/clock/sync', {
      method: 'POST',
      body: JSON.stringify(payload || {})
    });
  },

  rebootRouter() {
    return this.request('/api/system/reboot', { method: 'POST' });
  }
};
