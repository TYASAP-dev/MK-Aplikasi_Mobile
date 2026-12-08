// =====================================================================
//  api.js — "client API" untuk web admin.
//  Fungsinya sama dengan api_service.dart di Flutter:
//  mengirim HTTP request ke backend lalu membaca JSON-nya.
// =====================================================================

const API_KEY_STORAGE = 'notif_admin_api_key';

function getApiKey() {
  try { return localStorage.getItem(API_KEY_STORAGE) || ''; } catch { return ''; }
}

function setApiKey(key) {
  try { localStorage.setItem(API_KEY_STORAGE, key); } catch { /* abaikan */ }
}

/**
 * Panggil API.
 *   api('GET', '/api/users?search=budi')
 *   api('POST', '/api/notifications', { title: '...', ... })
 * Melempar Error jika success = false.
 */
async function api(method, path, body) {
  const options = {
    method,
    headers: { 'X-API-Key': getApiKey(), 'Accept': 'application/json' },
  };
  if (body !== undefined) {
    options.headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(body);
  }

  const started = performance.now();
  let response, json;
  try {
    response = await fetch(path, options);
    json = await response.json();
  } catch (e) {
    throw new Error('Tidak bisa terhubung ke server / respons bukan JSON');
  }
  // Tampilkan di console browser (F12) agar mahasiswa bisa melihat request-nya
  console.log(`[API] ${method} ${path} → ${response.status} (${Math.round(performance.now() - started)} ms)`, json);

  if (!json.success) {
    const err = new Error(json.message || `HTTP ${response.status}`);
    err.status = response.status;
    err.errors = json.errors;
    throw err;
  }
  return json;
}

// ---------- utilitas tampilan ----------

/** Escape teks sebelum dimasukkan ke HTML (mencegah XSS). */
function esc(value) {
  return String(value ?? '').replace(/[&<>"']/g, (c) => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]
  ));
}

function formatDate(iso) {
  if (!iso) return '-';
  return new Date(iso).toLocaleString('id-ID', { dateStyle: 'medium', timeStyle: 'short' });
}

function showMessage(el, text, type = 'ok') {
  el.className = `alert ${type}`;
  el.textContent = text;
  el.hidden = false;
}

// ---------- kotak API key di header ----------
document.addEventListener('DOMContentLoaded', () => {
  const input = document.getElementById('apiKey');
  if (!input) return;
  input.value = getApiKey();
  document.getElementById('saveKey').addEventListener('click', () => {
    setApiKey(input.value.trim());
    location.reload();
  });
});
