(() => {
  const qs = (id) => document.getElementById(id);

  function getApiKey() {
    return localStorage.getItem('wdm_api_key') || '';
  }

  function setApiKey(value) {
    localStorage.setItem('wdm_api_key', value || '');
  }

  async function api(path, options = {}) {
    const headers = options.headers || {};
    const key = getApiKey();
    if (key) headers['X-API-Key'] = key;
    const res = await fetch(path, { ...options, headers });
    if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
    const ct = res.headers.get('content-type') || '';
    if (ct.includes('application/json')) return res.json();
    return res.text();
  }

  function setOutput(msg, isError = false) {
    const out = qs('output');
    out.textContent = msg;
    out.classList.toggle('muted', !isError);
  }

  function renderStatus(s) {
    qs('hostname').textContent = s.hostname;
    qs('os').textContent = s.os;
    qs('uptime').textContent = s.uptime_human;
    qs('cpu').textContent = `${s.cpu_percent}%`;
    const gb = (n) => (n / (1024 ** 3)).toFixed(1);
    qs('mem').textContent = `${gb(s.memory.used || (s.memory.total - s.memory.available))}/${gb(s.memory.total)} GB (${s.memory.percent}%)`;
    qs('version').textContent = s.version;
  }

  async function refreshStatus() {
    setOutput('Refreshing status…');
    try {
      const s = await api('/api/status');
      renderStatus(s);
      const ips = (s.network || []).map((n) => `${n.iface}: ${n.ip}`).join(', ');
      setOutput(`OK @ ${s.time_utc}\nIPs: ${ips}`);
    } catch (e) {
      setOutput(`Failed: ${e.message}`, true);
    }
  }

  async function doAction(endpoint, successMsg) {
    setOutput(`Calling ${endpoint}…`);
    try {
      await api(endpoint, { method: 'POST' });
      setOutput(successMsg);
    } catch (e) {
      setOutput(`Failed: ${e.message}`, true);
    }
  }

  // Wire up events
  window.addEventListener('DOMContentLoaded', () => {
    qs('apiKey').value = getApiKey();
    qs('saveKey').addEventListener('click', () => {
      setApiKey(qs('apiKey').value.trim());
      setOutput('API key saved');
    });
    qs('refresh').addEventListener('click', refreshStatus);
    qs('reboot').addEventListener('click', () => doAction('/api/reboot', 'Reboot requested.'));
    qs('shutdown').addEventListener('click', () => doAction('/api/shutdown', 'Shutdown requested.'));
    qs('update').addEventListener('click', async () => {
      setOutput('Checking for updates…');
      try {
        const r = await api('/api/update', { method: 'POST' });
        setOutput(JSON.stringify(r, null, 2));
      } catch (e) {
        setOutput(`Failed: ${e.message}`, true);
      }
    });
    refreshStatus();
    setInterval(refreshStatus, 5000);
  });
})();
