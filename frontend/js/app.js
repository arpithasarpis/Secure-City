/**
 * Secure City — Frontend Application Engine v2.0
 * Full 4-department support: Police, PWD, Municipal, Panchayat
 * Features: AI classification, GPS routing, multi-file upload, SOS emergency,
 * login+register modal, department stats, role-based dashboards, i18n.
 */

const API_BASE = '/api';

const state = {
  currentLang: 'en',
  locales: {},
  currentUser: null,
  token: localStorage.getItem('securecity_token') || null,
  activeTab: 'home',
  selectedCase: null,
  selectedMediaFiles: []  // Array of {file, url, media_type} for multi-upload
};

const LOCATION_PRESETS = {
  "indiranagar": { name: "Indiranagar 100ft Road", lat: 12.9784, lon: 77.6408 },
  "koramangala": { name: "Koramangala 80ft Road", lat: 12.9352, lon: 77.6245 },
  "whitefield": { name: "Whitefield Main Road", lat: 12.9698, lon: 77.7499 },
  "jayanagar": { name: "Jayanagar 4th Block", lat: 12.9250, lon: 77.5838 },
  "mg_road": { name: "MG Road Metro Station", lat: 12.9756, lon: 77.6066 }
};

const DEPT_COLORS = {
  police: { bg: 'rgba(59, 130, 246, 0.2)', color: '#60a5fa', icon: '🚨' },
  pwd: { bg: 'rgba(251, 146, 60, 0.2)', color: '#fb923c', icon: '🏗️' },
  municipal: { bg: 'rgba(168, 85, 247, 0.2)', color: '#a855f7', icon: '🏙️' },
  panchayat: { bg: 'rgba(16, 185, 129, 0.2)', color: '#34d399', icon: '🌿' }
};

const SEVERITY_COLORS = {
  'Low': '#34d399',
  'Medium': '#fbbf24',
  'High': '#f97316',
  'Critical': '#f43f5e'
};

// ==========================================================================
// Initialization & Localization
// ==========================================================================
document.addEventListener('DOMContentLoaded', async () => {
  const savedLang = localStorage.getItem('securecity_lang') || 'en';
  await loadLanguage(savedLang);
  initNavigation();
  initClassifierDebounce();
  initLocationSelector();
  initDragAndDrop();
  initFormSubmissions();

  if (state.token) {
    await fetchCurrentUser();
  }

  loadDepartmentStats();

  const urlParams = new URLSearchParams(window.location.search);
  const trackId = urlParams.get('track');
  if (trackId) {
    switchTab('track');
    document.getElementById('track-input').value = trackId;
    trackComplaint(trackId);
  }
});

async function loadLanguage(lang) {
  try {
    const res = await fetch(`${API_BASE}/locales/${lang}`);
    if (res.ok) {
      state.locales = await res.json();
      state.currentLang = lang;
      localStorage.setItem('securecity_lang', lang);
      applyTranslations();
      const langSelect = document.getElementById('lang-select');
      if (langSelect) langSelect.value = lang;
    }
  } catch (err) {
    console.warn('Localization fallback:', err);
  }
}

function changeLanguage(lang) { loadLanguage(lang); }

function applyTranslations() {
  document.querySelectorAll('[data-i18n]').forEach(el => {
    const key = el.getAttribute('data-i18n');
    if (state.locales[key]) {
      if (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') {
        el.placeholder = state.locales[key];
      } else {
        el.textContent = state.locales[key];
      }
    }
  });
}

function t(key, fallback = '') { return state.locales[key] || fallback; }

// ==========================================================================
// Navigation & Tab Switching
// ==========================================================================
function initNavigation() {
  document.querySelectorAll('.nav-item').forEach(item => {
    item.addEventListener('click', (e) => {
      e.preventDefault();
      const target = item.getAttribute('data-tab');
      switchTab(target);
    });
  });
}

function switchTab(tabName) {
  state.activeTab = tabName;
  document.querySelectorAll('.nav-item').forEach(el => {
    el.classList.toggle('active', el.getAttribute('data-tab') === tabName);
  });
  document.querySelectorAll('.tab-content').forEach(el => {
    el.classList.toggle('active', el.id === `tab-${tabName}`);
  });

  if (tabName === 'citizen') loadCitizenDashboard();
  if (tabName === 'police') loadPoliceDashboard();
  if (tabName === 'pwd') loadPWDDashboard();
  if (tabName === 'municipal') loadMunicipalDashboard();
  if (tabName === 'panchayat') loadPanchayatDashboard();
  if (tabName === 'admin') loadAdminDashboard();
  if (tabName === 'notifications') loadNotifications();
  if (tabName === 'home') loadDepartmentStats();
}

// ==========================================================================
// Authentication & Demo Accounts
// ==========================================================================
async function quickDemoLogin(username, password, roleHint) {
  try {
    const res = await fetch(`${API_BASE}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password })
    });
    const data = await res.json();
    if (res.ok) {
      setAuth(data.access_token, data.user);
      showToast(`✅ Logged in as ${roleHint} (${username})`, 'success');
      const role = data.user.role;
      if (role === 'Citizen') switchTab('citizen');
      else if (role === 'Police Official') switchTab('police');
      else if (role === 'PWD Official') switchTab('pwd');
      else if (role === 'Municipal Official') switchTab('municipal');
      else if (role === 'Panchayat Official') switchTab('panchayat');
      else if (role === 'Admin') switchTab('admin');
    } else {
      showToast(data.detail || 'Login failed', 'error');
    }
  } catch (err) {
    showToast('Login error occurred', 'error');
  }
}

function setAuth(token, user) {
  state.token = token;
  state.currentUser = user;
  localStorage.setItem('securecity_token', token);
  updateAuthUI();
  fetchUnreadNotificationsCount();
}

function logout() {
  state.token = null;
  state.currentUser = null;
  localStorage.removeItem('securecity_token');
  updateAuthUI();
  switchTab('home');
  showToast('Logged out successfully');
}

async function fetchCurrentUser() {
  try {
    const res = await fetch(`${API_BASE}/auth/me`, {
      headers: { 'Authorization': `Bearer ${state.token}` }
    });
    if (res.ok) {
      state.currentUser = await res.json();
      updateAuthUI();
      fetchUnreadNotificationsCount();
    } else {
      logout();
    }
  } catch (e) {
    logout();
  }
}

function updateAuthUI() {
  const authContainer = document.getElementById('nav-auth-container');
  if (state.currentUser) {
    const roleEmoji = {
      'Citizen': '👤', 'Police Official': '🚨', 'PWD Official': '🏗️',
      'Municipal Official': '🏙️', 'Panchayat Official': '🌿', 'Admin': '🛡️'
    }[state.currentUser.role] || '👤';
    authContainer.innerHTML = `
      <span style="font-size: 0.82rem; font-weight: 600; color: var(--text-secondary);">
        ${roleEmoji} ${state.currentUser.username}
      </span>
      <button class="btn-secondary" style="padding: 0.35rem 0.7rem; font-size: 0.78rem;" onclick="logout()">Logout</button>
    `;
  } else {
    authContainer.innerHTML = `<button class="btn-auth" onclick="openAuthModal()">Login / Register</button>`;
  }
}

// ==========================================================================
// Auth Modal — Login & Register
// ==========================================================================
function openAuthModal() { document.getElementById('auth-modal').classList.add('active'); }

function switchAuthTab(tab) {
  document.getElementById('auth-login-form').style.display = tab === 'login' ? 'block' : 'none';
  document.getElementById('auth-register-form').style.display = tab === 'register' ? 'block' : 'none';
  document.getElementById('auth-tab-login').classList.toggle('active', tab === 'login');
  document.getElementById('auth-tab-register').classList.toggle('active', tab === 'register');
}

async function handleModalLogin(e) {
  e.preventDefault();
  const username = document.getElementById('auth-username').value;
  const password = document.getElementById('auth-password').value;
  await quickDemoLogin(username, password, 'User');
  closeModal('auth-modal');
}

function checkPasswordStrength(password) {
  const bar = document.getElementById('password-strength-bar');
  const msg = document.getElementById('password-strength-msg');
  if (!bar || !msg) return;

  let score = 0;
  const checks = {
    length: password.length >= 8,
    upper: /[A-Z]/.test(password),
    lower: /[a-z]/.test(password),
    digit: /[0-9]/.test(password),
    special: /[@#$%&*]/.test(password)
  };

  score = Object.values(checks).filter(Boolean).length;

  const colors = ['#f43f5e', '#f97316', '#fbbf24', '#34d399', '#10b981'];
  const labels = ['Very Weak', 'Weak', 'Fair', 'Strong', 'Very Strong'];
  const failed = [];
  if (!checks.length) failed.push('8+ characters');
  if (!checks.upper) failed.push('uppercase letter');
  if (!checks.lower) failed.push('lowercase letter');
  if (!checks.digit) failed.push('digit (0–9)');
  if (!checks.special) failed.push('special char (@ # $ % & *)');

  bar.style.width = `${score * 20}%`;
  bar.style.background = colors[score - 1] || '#374151';
  bar.style.width = score > 0 ? `${score * 20}%` : '0%';

  if (score === 5) {
    msg.style.color = '#10b981';
    msg.textContent = '✅ Strong password!';
  } else {
    msg.style.color = '#9ca3af';
    msg.textContent = `Missing: ${failed.join(', ')}`;
  }
}

async function handleModalRegister(e) {
  e.preventDefault();
  const name = document.getElementById('reg-name').value.trim();
  const role = document.getElementById('reg-role').value;
  const username = document.getElementById('reg-username').value.trim();
  const password = document.getElementById('reg-password').value;
  const confirmPassword = document.getElementById('reg-confirm-password').value;
  const errDiv = document.getElementById('reg-error');

  errDiv.style.display = 'none';
  errDiv.textContent = '';

  // Client-side password validation
  if (password !== confirmPassword) {
    errDiv.textContent = 'Passwords do not match.';
    errDiv.style.display = 'block';
    return;
  }

  const pwdChecks = [
    [password.length >= 8, 'Password must be at least 8 characters.'],
    [/[A-Z]/.test(password), 'Password must contain an uppercase letter.'],
    [/[a-z]/.test(password), 'Password must contain a lowercase letter.'],
    [/[0-9]/.test(password), 'Password must contain a digit (0–9).'],
    [/[@#$%&*]/.test(password), 'Password must contain a special character (@ # $ % & *).']
  ];
  for (const [ok, msg] of pwdChecks) {
    if (!ok) { errDiv.textContent = msg; errDiv.style.display = 'block'; return; }
  }

  const roleMap = {
    'Citizen': 'Citizen',
    'Police Official': 'Police Official',
    'PWD Official': 'PWD Official',
    'Municipal Official': 'Municipal Official',
    'Panchayat Official': 'Panchayat Official'
  };

  try {
    const res = await fetch(`${API_BASE}/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        username,
        password,
        confirm_password: confirmPassword,
        role: roleMap[role] || 'Citizen',
        name
      })
    });
    const data = await res.json();
    if (res.ok) {
      setAuth(data.access_token, data.user);
      closeModal('auth-modal');
      showToast(`✅ Account created! Welcome, ${username}!`, 'success');
      const userRole = data.user.role;
      if (userRole === 'Citizen') switchTab('citizen');
      else if (userRole === 'Police Official') switchTab('police');
      else if (userRole === 'PWD Official') switchTab('pwd');
      else if (userRole === 'Municipal Official') switchTab('municipal');
      else if (userRole === 'Panchayat Official') switchTab('panchayat');
    } else {
      const detail = data.detail;
      if (Array.isArray(detail)) {
        errDiv.textContent = detail.map(d => d.msg).join(' ');
      } else {
        errDiv.textContent = detail || 'Registration failed.';
      }
      errDiv.style.display = 'block';
    }
  } catch (err) {
    errDiv.textContent = 'Network error. Please try again.';
    errDiv.style.display = 'block';
  }
}

// ==========================================================================
// Public Department Statistics
// ==========================================================================
async function loadDepartmentStats() {
  try {
    const res = await fetch(`${API_BASE}/stats/departments`);
    if (!res.ok) return;
    const data = await res.json();
    renderDepartmentStats(data);
  } catch (e) {
    console.warn('Could not load department stats:', e);
  }
}

function renderDepartmentStats(data) {
  const grid = document.getElementById('dept-stats-grid');
  if (!grid) return;

  const depts = [
    { key: 'police', label: 'Police', icon: '🚨', color: '#60a5fa', d: data.police },
    { key: 'pwd', label: 'PWD', icon: '🏗️', color: '#fb923c', d: data.pwd },
    { key: 'municipal', label: 'Municipal', icon: '🏙️', color: '#a855f7', d: data.municipal },
    { key: 'panchayat', label: 'Panchayath', icon: '🌿', color: '#34d399', d: data.panchayat }
  ];

  grid.innerHTML = depts.map(({ key, label, icon, color, d }) => `
    <div class="stat-card" style="cursor: pointer;" onclick="switchTab('${key}')">
      <div class="stat-icon" style="background: ${DEPT_COLORS[key]?.bg}; color: ${color}; font-size: 1.5rem;">${icon}</div>
      <div class="stat-info">
        <div class="stat-value" style="color: ${color};">${d.total}</div>
        <div class="stat-label">${label} Dept.</div>
        <div style="display: flex; gap: 0.5rem; margin-top: 0.35rem; flex-wrap: wrap;">
          <span style="font-size: 0.7rem; color: #fbbf24;">⏳ ${d.pending} Pending</span>
          <span style="font-size: 0.7rem; color: #60a5fa;">⚙️ ${d.in_progress} Active</span>
          <span style="font-size: 0.7rem; color: #34d399;">✅ ${d.resolved} Resolved</span>
        </div>
      </div>
    </div>
  `).join('') + `
    <div class="stat-card">
      <div class="stat-icon" style="background: rgba(99,102,241,0.2); color: #818cf8; font-size: 1.5rem;">📊</div>
      <div class="stat-info">
        <div class="stat-value">${data.grand_total}</div>
        <div class="stat-label">Total Complaints</div>
        <div style="font-size: 0.7rem; color: var(--text-muted); margin-top: 0.35rem;">All departments combined</div>
      </div>
    </div>
  `;
}

// ==========================================================================
// SOS Emergency Flow
// ==========================================================================
function openSOSModal() {
  document.getElementById('sos-modal').classList.add('active');
  document.getElementById('sos-location-status').innerHTML = '📡 Click "SEND" to capture GPS and alert nearest police station.';
}

async function sendSOSEmergency() {
  const btn = document.getElementById('sos-send-btn');
  const statusDiv = document.getElementById('sos-location-status');
  const description = document.getElementById('sos-description').value.trim() || 'SOS Emergency Alert';

  btn.disabled = true;
  btn.textContent = '📡 Getting GPS Location...';
  statusDiv.innerHTML = '📡 Capturing GPS coordinates...';

  const getLocation = () => new Promise((resolve, reject) => {
    if (!navigator.geolocation) {
      reject(new Error('Geolocation not supported'));
      return;
    }
    navigator.geolocation.getCurrentPosition(resolve, reject, {
      enableHighAccuracy: true,
      timeout: 8000
    });
  });

  let lat = 12.9716, lon = 77.5946, locationName = 'GPS Location';

  try {
    const pos = await getLocation();
    lat = parseFloat(pos.coords.latitude.toFixed(6));
    lon = parseFloat(pos.coords.longitude.toFixed(6));
    locationName = `GPS: ${lat.toFixed(4)}, ${lon.toFixed(4)}`;
    statusDiv.style.color = '#34d399';
    statusDiv.innerHTML = `📍 <strong>GPS Captured:</strong> ${lat.toFixed(4)}, ${lon.toFixed(4)}`;
  } catch (e) {
    statusDiv.style.color = '#fbbf24';
    statusDiv.innerHTML = '⚠️ GPS unavailable — using default Bengaluru location. Alert still being sent.';
  }

  btn.textContent = '⚡ Sending Alert...';

  const headers = { 'Content-Type': 'application/json' };
  if (state.token) headers['Authorization'] = `Bearer ${state.token}`;

  try {
    const res = await fetch(`${API_BASE}/complaints/sos`, {
      method: 'POST',
      headers,
      body: JSON.stringify({ description, latitude: lat, longitude: lon, location_name: locationName })
    });
    const data = await res.json();
    if (res.ok) {
      closeModal('sos-modal');
      document.getElementById('success-modal-body').innerHTML = `
        <div style="text-align: center; padding: 1.5rem 0;">
          <div style="font-size: 3rem; margin-bottom: 1rem; animation: pulse 1s 3;">✅</div>
          <h2 style="font-weight: 800; color: #34d399; margin-bottom: 0.5rem;">SOS Alert Sent!</h2>
          <p style="color: var(--text-secondary); margin-bottom: 1.5rem;">
            Nearest Police Station has been alerted with your GPS location. Help is on the way.
          </p>
          <div style="background: rgba(15, 23, 42, 0.8); border: 1px solid rgba(244, 63, 94, 0.4); padding: 1.25rem; border-radius: var(--radius-md); margin-bottom: 1.5rem;">
            <div style="font-size: 0.8rem; color: var(--text-muted);">EMERGENCY CASE ID</div>
            <div style="font-size: 1.75rem; font-weight: 800; color: #f43f5e; font-family: monospace;">${data.complaint_id}</div>
            <div style="font-size: 0.85rem; color: var(--text-muted); margin-top: 0.5rem;">📍 Location: ${locationName}</div>
          </div>
          <button class="btn-primary" onclick="trackComplaint('${data.complaint_id}'); closeModal('success-modal'); switchTab('track');">
            Track Emergency Status
          </button>
        </div>
      `;
      document.getElementById('success-modal').classList.add('active');
      btn.disabled = false;
      btn.textContent = '🆘 SEND EMERGENCY ALERT NOW';
      document.getElementById('sos-description').value = '';
    } else {
      showToast(data.detail || 'SOS failed. Please call 112 immediately.', 'error');
      btn.disabled = false;
      btn.textContent = '🆘 SEND EMERGENCY ALERT NOW';
    }
  } catch (err) {
    showToast('Network error. Please call 112 immediately!', 'error');
    btn.disabled = false;
    btn.textContent = '🆘 SEND EMERGENCY ALERT NOW';
  }
}

// ==========================================================================
// AI Live Auto-Categorization & Geolocation Routing
// ==========================================================================
let classifyTimer = null;

function initClassifierDebounce() {
  const descInput = document.getElementById('complaint-description');
  if (!descInput) return;

  descInput.addEventListener('input', () => {
    clearTimeout(classifyTimer);
    const text = descInput.value.trim();
    if (text.length < 5) {
      document.getElementById('ai-category-badge').style.display = 'none';
      return;
    }

    classifyTimer = setTimeout(async () => {
      try {
        const res = await fetch(`${API_BASE}/ai/classify`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ text })
        });
        if (res.ok) {
          const data = await res.json();
          const badge = document.getElementById('ai-category-badge');
          badge.style.display = 'inline-flex';
          const sevColor = SEVERITY_COLORS[data.severity] || '#fbbf24';
          badge.innerHTML = `
            ✨ AI: <strong>${data.category}</strong> → ${data.assigned_authority_type || data.department || 'Dept'}
            &nbsp;|&nbsp; <span style="color:${sevColor};">⚡ ${data.severity || 'Medium'} Severity</span>
            ${data.police_involvement ? '&nbsp;|&nbsp; 🚨 Police Needed' : ''}
          `;
          badge.className = 'ai-badge active';

          const catSelect = document.getElementById('complaint-category');
          if (catSelect && data.category) {
            for (let i = 0; i < catSelect.options.length; i++) {
              if (catSelect.options[i].value === data.category) {
                catSelect.selectedIndex = i;
                break;
              }
            }
          }
          updateRoutePreview(data.complaint_type);
        }
      } catch (e) {
        console.warn('AI Classifier request failed:', e);
      }
    }, 400);
  });
}

function initLocationSelector() {
  const locSelect = document.getElementById('location-preset-select');
  if (!locSelect) return;

  locSelect.addEventListener('change', () => {
    const key = locSelect.value;
    if (LOCATION_PRESETS[key]) {
      const p = LOCATION_PRESETS[key];
      document.getElementById('complaint-location').value = p.name;
      document.getElementById('complaint-lat').value = p.lat;
      document.getElementById('complaint-lon').value = p.lon;
      const sb = document.getElementById('location-detection-badge');
      if (sb) sb.style.display = 'none';
      updateRoutePreview();
    }
  });
}

function triggerLiveRoutingPreview() { updateRoutePreview(); }

// ==========================================================================
// GPS Location Detection
// ==========================================================================
async function detectCurrentLocation() {
  const btn = document.getElementById('btn-auto-locate');
  const btnText = document.getElementById('locate-btn-text');
  const statusBadge = document.getElementById('location-detection-badge');

  if (!navigator.geolocation) {
    showToast('Geolocation not supported by your browser', 'error');
    return;
  }

  if (btnText) btnText.textContent = 'Tracing GPS...';
  if (btn) btn.classList.add('loading');
  if (statusBadge) {
    statusBadge.style.display = 'block';
    statusBadge.className = 'location-status-badge info';
    statusBadge.innerHTML = '📡 Connecting to GPS...';
  }

  navigator.geolocation.getCurrentPosition(
    async (position) => {
      const lat = parseFloat(position.coords.latitude.toFixed(6));
      const lon = parseFloat(position.coords.longitude.toFixed(6));
      const accuracy = Math.round(position.coords.accuracy || 10);

      document.getElementById('complaint-lat').value = lat;
      document.getElementById('complaint-lon').value = lon;

      let detectedName = `Location (${lat}, ${lon})`;

      try {
        const response = await fetch(`https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lon}`, {
          headers: { 'Accept-Language': state.currentLang || 'en' }
        });
        if (response.ok) {
          const data = await response.json();
          if (data && data.display_name) {
            const parts = data.display_name.split(',');
            detectedName = parts.slice(0, 3).join(',').trim();
          }
        }
      } catch (e) {
        let minD = 999999, closest = null;
        for (const [k, p] of Object.entries(LOCATION_PRESETS)) {
          const d = Math.hypot(p.lat - lat, p.lon - lon);
          if (d < minD) { minD = d; closest = p.name; }
        }
        if (closest && minD < 0.15) detectedName = `Near ${closest}`;
      }

      document.getElementById('complaint-location').value = detectedName;

      if (statusBadge) {
        statusBadge.className = 'location-status-badge success';
        statusBadge.innerHTML = `📍 <strong>Auto-Detected:</strong> ${detectedName} <span style="opacity: 0.85;">(±${accuracy}m)</span>`;
      }
      if (btnText) btnText.textContent = '✓ Location Detected';
      if (btn) btn.classList.remove('loading');
      triggerLiveRoutingPreview();
      showToast('Location detected!', 'success');
    },
    (error) => {
      if (btnText) btnText.textContent = 'Auto-Detect My Location';
      if (btn) btn.classList.remove('loading');
      if (statusBadge) {
        statusBadge.className = 'location-status-badge warning';
        statusBadge.innerHTML = '⚠️ GPS unavailable. Please type your location.';
      }
      showToast('GPS unavailable. Type your location manually.', 'warning');
    },
    { enableHighAccuracy: true, timeout: 8000, maximumAge: 0 }
  );
}

// ==========================================================================
// Multi-File Evidence Upload
// ==========================================================================
function initDragAndDrop() {
  const dropzone = document.getElementById('file-dropzone');
  if (!dropzone) return;

  ['dragenter', 'dragover'].forEach(eventName => {
    dropzone.addEventListener(eventName, (e) => {
      e.preventDefault(); e.stopPropagation();
      dropzone.classList.add('dragover');
    }, false);
  });

  ['dragleave', 'drop'].forEach(eventName => {
    dropzone.addEventListener(eventName, (e) => {
      e.preventDefault(); e.stopPropagation();
      dropzone.classList.remove('dragover');
    }, false);
  });

  dropzone.addEventListener('drop', (e) => {
    const dt = e.dataTransfer;
    if (dt.files && dt.files.length > 0) {
      handleEvidenceFilesSelect({ target: { files: dt.files } });
    }
  }, false);
}

function handleEvidenceFilesSelect(event) {
  const files = event.target.files;
  if (!files || files.length === 0) return;

  for (const file of files) {
    const isImage = file.type.startsWith('image/');
    const isVideo = file.type.startsWith('video/');
    if (!isImage && !isVideo) continue;
    if (file.size > 50 * 1024 * 1024) { showToast(`File "${file.name}" exceeds 50MB limit.`, 'error'); continue; }
    if (state.selectedMediaFiles.length >= 10) { showToast('Maximum 10 files per complaint.', 'error'); break; }
    if (state.selectedMediaFiles.some(f => f.file.name === file.name && f.file.size === file.size)) continue;
    state.selectedMediaFiles.push({ file, url: URL.createObjectURL(file), media_type: isImage ? 'image' : 'video' });
  }

  renderMultiMediaPreview();
}

function renderMultiMediaPreview() {
  const container = document.getElementById('media-preview-container');
  if (!container) return;

  if (state.selectedMediaFiles.length === 0) {
    container.style.display = 'none';
    container.innerHTML = '';
    return;
  }

  container.style.display = 'block';
  container.innerHTML = `
    <div style="margin-bottom: 0.75rem; font-size: 0.85rem; color: var(--text-secondary);">
      📎 ${state.selectedMediaFiles.length} file(s) selected
    </div>
    <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 0.75rem;">
      ${state.selectedMediaFiles.map((item, idx) => `
        <div class="media-preview-card" style="position: relative; padding: 0.5rem;">
          <button type="button" onclick="removeMediaFile(${idx})" style="position: absolute; top: 2px; right: 2px; background: rgba(244,63,94,0.8); border: none; border-radius: 50%; width: 22px; height: 22px; cursor: pointer; color: white; font-size: 0.7rem; display: flex; align-items: center; justify-content: center; z-index: 2;">✕</button>
          ${item.media_type === 'image'
            ? `<img src="${item.url}" style="width: 100%; height: 100px; object-fit: cover; border-radius: 6px;" alt="Evidence">`
            : `<video src="${item.url}" style="width: 100%; height: 100px; object-fit: cover; border-radius: 6px;" muted></video>`
          }
          <div style="font-size: 0.7rem; color: var(--text-muted); margin-top: 0.35rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${item.file.name}</div>
        </div>
      `).join('')}
    </div>
  `;
}

function removeMediaFile(idx) {
  state.selectedMediaFiles.splice(idx, 1);
  renderMultiMediaPreview();
}

function removeSelectedMedia() {
  state.selectedMediaFiles = [];
  const fi = document.getElementById('evidence-file-input');
  if (fi) fi.value = '';
  renderMultiMediaPreview();
}

async function updateRoutePreview(complaintType = null) {
  const lat = parseFloat(document.getElementById('complaint-lat')?.value);
  const lon = parseFloat(document.getElementById('complaint-lon')?.value);
  const cat = document.getElementById('complaint-category')?.value;

  if (isNaN(lat) || isNaN(lon)) return;

  try {
    const res = await fetch(`${API_BASE}/ai/route`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ latitude: lat, longitude: lon, category: cat || 'General Issue' })
    });
    if (res.ok) {
      const data = await res.json();
      const routeInfo = document.getElementById('route-preview-box');
      if (routeInfo) {
        routeInfo.style.display = 'block';
        routeInfo.innerHTML = `
          📍 <strong>Nearest Assigned Unit:</strong> ${data.authority_name} (${data.authority_type})<br/>
          <small style="color: var(--text-muted);">Distance: ${data.distance_km} km • Jurisdiction: ${data.location_address}</small>
        `;
      }
    }
  } catch (e) {
    console.warn('Routing preview error:', e);
  }
}

// ==========================================================================
// Complaint Submission
// ==========================================================================
function initFormSubmissions() {
  const form = document.getElementById('complaint-submit-form');
  if (!form) return;

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const description = document.getElementById('complaint-description').value;
    const location_name = document.getElementById('complaint-location').value;
    const category = document.getElementById('complaint-category').value;
    const latitude = parseFloat(document.getElementById('complaint-lat').value) || 12.9716;
    const longitude = parseFloat(document.getElementById('complaint-lon').value) || 77.5946;
    const identity_disclosed = document.getElementById('identity-consent-checkbox').checked;

    let mediaUrl = null;
    let mediaType = null;
    let mediaUrlsJson = null;

    if (state.selectedMediaFiles.length > 0) {
      try {
        const formData = new FormData();
        state.selectedMediaFiles.forEach(item => formData.append('files', item.file));
        const uploadRes = await fetch(`${API_BASE}/complaints/upload-multiple`, {
          method: 'POST',
          body: formData
        });
        if (uploadRes.ok) {
          const uploadData = await uploadRes.json();
          if (uploadData.uploaded && uploadData.uploaded.length > 0) {
            mediaUrlsJson = JSON.stringify(uploadData.uploaded.map(u => u.url));
            // Also set legacy fields to first file
            mediaUrl = uploadData.uploaded[0].url;
            mediaType = uploadData.uploaded[0].media_type;
          }
        } else {
          showToast('Failed to upload evidence files', 'error');
        }
      } catch (err) {
        console.warn('Evidence upload failed:', err);
      }
    }

    const payload = {
      description,
      location_name,
      latitude,
      longitude,
      identity_disclosed,
      media_url: mediaUrl,
      media_type: mediaType,
      media_urls: mediaUrlsJson
    };
    if (category) payload.category = category;

    const headers = { 'Content-Type': 'application/json' };
    if (state.token) headers['Authorization'] = `Bearer ${state.token}`;

    try {
      const res = await fetch(`${API_BASE}/complaints`, {
        method: 'POST',
        headers,
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      if (res.ok) {
        form.reset();
        removeSelectedMedia();
        document.getElementById('ai-category-badge').style.display = 'none';
        document.getElementById('route-preview-box').style.display = 'none';
        const statusBadge = document.getElementById('location-detection-badge');
        if (statusBadge) statusBadge.style.display = 'none';
        showSubmissionSuccessModal(data);
        loadDepartmentStats();
      } else {
        const errMsg = Array.isArray(data.detail) ? data.detail.map(d => d.msg).join(', ') : (data.detail || 'Submission failed');
        showToast(errMsg, 'error');
      }
    } catch (err) {
      showToast('Error submitting complaint', 'error');
    }
  });
}

function showSubmissionSuccessModal(caseData) {
  const modal = document.getElementById('success-modal');
  const body = document.getElementById('success-modal-body');
  const sevColor = SEVERITY_COLORS[caseData.severity] || '#fbbf24';
  body.innerHTML = `
    <div style="text-align: center; padding: 1rem 0;">
      <div style="font-size: 3rem; margin-bottom: 1rem;">✅</div>
      <h2 style="font-weight: 800; margin-bottom: 0.5rem;">Complaint Filed Successfully!</h2>
      <p style="color: var(--text-secondary); margin-bottom: 1.5rem;">
        AI has classified and routed your complaint to the correct department.
      </p>

      <div style="background: rgba(15, 23, 42, 0.8); border: 1px solid var(--border-glow); padding: 1.5rem; border-radius: var(--radius-md); margin-bottom: 1.5rem; text-align: left;">
        <div style="text-align: center; margin-bottom: 1rem;">
          <div style="font-size: 0.8rem; color: var(--text-muted);">CASE ID</div>
          <div style="font-size: 1.8rem; font-weight: 800; color: var(--accent-cyan); font-family: monospace;">${caseData.complaint_id}</div>
        </div>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem; font-size: 0.85rem;">
          <div><span style="color: var(--text-muted);">Category:</span> <strong>${caseData.category}</strong></div>
          <div><span style="color: var(--text-muted);">Department:</span> <strong>${caseData.authority_type}</strong></div>
          <div><span style="color: var(--text-muted);">Severity:</span> <strong style="color:${sevColor};">⚡ ${caseData.severity || 'Medium'}</strong></div>
          <div><span style="color: var(--text-muted);">Police Needed:</span> <strong>${caseData.police_involvement ? '🚨 Yes' : 'No'}</strong></div>
        </div>
        ${caseData.ai_summary ? `
          <div style="margin-top: 0.75rem; padding-top: 0.75rem; border-top: 1px solid var(--border-color); font-size: 0.8rem; color: var(--text-muted);">
            🤖 ${caseData.ai_summary}
          </div>
        ` : ''}
      </div>

      <p style="font-size: 0.88rem; color: var(--text-secondary); margin-bottom: 1.5rem;">
        🔒 <strong>Identity:</strong> ${caseData.identity_disclosed ? 'Shared with consent' : '100% Protected Anonymous'}
      </p>

      <button class="btn-primary" onclick="trackComplaint('${caseData.complaint_id}'); closeModal('success-modal'); switchTab('track');">
        Track Case Timeline →
      </button>
    </div>
  `;
  modal.classList.add('active');
}

// ==========================================================================
// Public Case Tracking
// ==========================================================================
async function handleTrackSubmit(e) {
  if (e) e.preventDefault();
  const caseId = document.getElementById('track-input').value.trim();
  if (!caseId) return;
  trackComplaint(caseId);
}

async function trackComplaint(caseIdentifier) {
  try {
    const res = await fetch(`${API_BASE}/citizen/track/${encodeURIComponent(caseIdentifier)}`);
    const container = document.getElementById('track-result-container');
    if (res.ok) {
      const data = await res.json();
      state.selectedCase = data;
      renderTrackDetails(data);
    } else {
      container.innerHTML = `
        <div class="card" style="text-align: center; color: var(--accent-rose);">
          <h3>No Case Found: "${caseIdentifier}"</h3>
          <p style="color: var(--text-secondary); margin-top: 0.5rem;">Check format: POL-2026-00001, PWD-2026-00001, MUN-2026-00001, CIV-2026-00001</p>
        </div>
      `;
    }
  } catch (err) {
    showToast('Failed to track case', 'error');
  }
}

function renderTrackDetails(c) {
  const container = document.getElementById('track-result-container');
  const statusBadgeClass = `badge-${c.status.toLowerCase().replace(/\s+/g, '-')}`;
  const sevColor = SEVERITY_COLORS[c.severity] || '#fbbf24';

  let historyHTML = '';
  if (c.status_history && c.status_history.length > 0) {
    historyHTML = [...c.status_history].reverse().map(h => `
      <div class="timeline-item">
        <div class="timeline-date">${new Date(h.changed_at).toLocaleString()}</div>
        <div class="timeline-content">
          <div class="timeline-title">${h.new_status} <small style="color: var(--text-muted);">by ${h.changed_by_name}</small></div>
          <div class="timeline-desc">${h.remarks || 'Status update logged.'}</div>
        </div>
      </div>
    `).join('');
  } else {
    historyHTML = '<p style="color: var(--text-muted);">No timeline updates recorded yet.</p>';
  }

  // Build media gallery if multiple files
  let mediaHTML = '';
  if (c.media_urls) {
    try {
      const urls = JSON.parse(c.media_urls);
      if (urls && urls.length > 0) {
        mediaHTML = `
          <div style="background: rgba(15, 23, 42, 0.6); padding: 1.25rem; border-radius: var(--radius-md); margin-bottom: 2rem; border: 1px solid rgba(6, 182, 212, 0.3);">
            <label class="form-label" style="font-size: 0.8rem; color: var(--accent-cyan); margin-bottom: 0.75rem;">📎 EVIDENCE (${urls.length} file(s))</label>
            <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 0.75rem;">
              ${urls.map(url => {
                const isVideo = url.match(/\.(mp4|webm|ogg|mov)$/i);
                return isVideo
                  ? `<video src="${url}" controls style="width: 100%; height: 120px; object-fit: cover; border-radius: 6px; background: #000;"></video>`
                  : `<a href="${url}" target="_blank"><img src="${url}" style="width: 100%; height: 120px; object-fit: cover; border-radius: 6px; cursor: zoom-in;" alt="Evidence"></a>`;
              }).join('')}
            </div>
          </div>
        `;
      }
    } catch (e) { /* fall through to single media */ }
  }
  if (!mediaHTML && c.media_url) {
    const isVideo = c.media_type === 'video';
    mediaHTML = `
      <div style="background: rgba(15, 23, 42, 0.6); padding: 1.25rem; border-radius: var(--radius-md); margin-bottom: 2rem; border: 1px solid rgba(6, 182, 212, 0.3);">
        <label class="form-label" style="font-size: 0.8rem; color: var(--accent-cyan); margin-bottom: 0.75rem;">${isVideo ? '🎬' : '📸'} EVIDENCE</label>
        ${isVideo
          ? `<video src="${c.media_url}" controls style="width: 100%; max-height: 400px; border-radius: var(--radius-sm); background: #000;"></video>`
          : `<a href="${c.media_url}" target="_blank"><img src="${c.media_url}" alt="Evidence" style="max-width: 100%; max-height: 380px; border-radius: var(--radius-sm); border: 1px solid var(--border-color); object-fit: contain; cursor: zoom-in;"></a>`}
      </div>
    `;
  }

  container.innerHTML = `
    <div class="card">
      <div class="card-header">
        <div>
          <div style="font-size: 0.8rem; color: var(--text-muted);">CASE RECORD</div>
          <div class="card-title" style="color: var(--accent-cyan); font-family: monospace;">${c.complaint_id}${c.is_sos ? ' 🆘 SOS' : ''}</div>
        </div>
        <div style="display: flex; gap: 0.5rem; flex-wrap: wrap; align-items: center;">
          ${c.severity ? `<span style="background: rgba(0,0,0,0.3); border: 1px solid ${sevColor}; color: ${sevColor}; padding: 0.2rem 0.6rem; border-radius: 999px; font-size: 0.75rem; font-weight: 700;">⚡ ${c.severity}</span>` : ''}
          <span class="badge ${statusBadgeClass}">${c.status}</span>
        </div>
      </div>

      <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 1.25rem; margin-bottom: 2rem;">
        <div><label class="form-label" style="font-size: 0.75rem; color: var(--text-muted);">CATEGORY</label><div style="font-weight: 600;">${c.category} (${c.complaint_type})</div></div>
        <div><label class="form-label" style="font-size: 0.75rem; color: var(--text-muted);">DEPARTMENT</label><div style="font-weight: 600;">${c.authority_type}</div></div>
        <div><label class="form-label" style="font-size: 0.75rem; color: var(--text-muted);">ASSIGNED TO</label><div style="font-weight: 600;">${c.assigned_authority ? c.assigned_authority.name : 'Central Unit'}</div></div>
        <div><label class="form-label" style="font-size: 0.75rem; color: var(--text-muted);">LOCATION</label><div style="font-weight: 600;">${c.location_name || '—'}</div></div>
        <div><label class="form-label" style="font-size: 0.75rem; color: var(--text-muted);">FILED ON</label><div style="font-weight: 600;">${new Date(c.created_at).toLocaleString()}</div></div>
        ${c.police_involvement ? `<div><label class="form-label" style="font-size: 0.75rem; color: var(--text-muted);">POLICE FLAG</label><div style="font-weight: 600; color: #f43f5e;">🚨 Police Involvement</div></div>` : ''}
      </div>

      <div style="background: rgba(15, 23, 42, 0.6); padding: 1.25rem; border-radius: var(--radius-md); margin-bottom: 1.5rem; border: 1px solid var(--border-color);">
        <label class="form-label" style="font-size: 0.8rem; color: var(--text-muted);">INCIDENT DESCRIPTION</label>
        <p style="color: var(--text-primary); font-size: 0.95rem;">${c.description}</p>
      </div>

      ${c.ai_summary ? `
        <div style="background: rgba(99,102,241,0.1); padding: 1rem; border-radius: var(--radius-md); margin-bottom: 1.5rem; border: 1px solid rgba(99,102,241,0.3); font-size: 0.82rem; color: var(--text-secondary);">
          🤖 <strong>AI Summary:</strong> ${c.ai_summary}
        </div>
      ` : ''}

      ${mediaHTML}

      <h3 style="font-weight: 700; margin-bottom: 1rem; display: flex; align-items: center; gap: 0.5rem;">⏱️ Action Timeline</h3>
      <div class="timeline">${historyHTML}</div>
    </div>
  `;
}

// ==========================================================================
// Citizen Dashboard
// ==========================================================================
async function loadCitizenDashboard() {
  if (!state.token) { showLoginPrompt('tab-citizen-content'); return; }
  try {
    const [statsRes, complaintsRes] = await Promise.all([
      fetch(`${API_BASE}/citizen/statistics`, { headers: { 'Authorization': `Bearer ${state.token}` } }),
      fetch(`${API_BASE}/citizen/complaints`, { headers: { 'Authorization': `Bearer ${state.token}` } })
    ]);
    if (statsRes.ok && complaintsRes.ok) {
      const stats = await statsRes.json();
      const complaints = await complaintsRes.json();
      renderCitizenPortal(stats, complaints);
    }
  } catch (err) {
    showToast('Failed to load citizen data', 'error');
  }
}

function renderCitizenPortal(stats, complaints) {
  const container = document.getElementById('tab-citizen-content');
  const deptBadge = (dept) => {
    const d = dept.toLowerCase();
    if (d === 'police') return 'badge-police';
    if (d === 'pwd') return 'badge-pwd';
    if (d === 'municipal') return 'badge-municipal';
    return 'badge-panchayat';
  };

  let rows = complaints.map(c => `
    <tr>
      <td style="font-family: monospace; font-weight: 700; color: var(--accent-cyan);">${c.complaint_id}${c.is_sos ? ' 🆘' : ''}</td>
      <td><span class="badge ${deptBadge(c.authority_type)}">${c.authority_type}</span></td>
      <td>${c.category}</td>
      <td>${c.location_name || '—'}</td>
      <td><span class="badge badge-${c.status.toLowerCase().replace(/\s+/g, '-')}">${c.status}</span></td>
      <td>${c.severity ? `<span style="color: ${SEVERITY_COLORS[c.severity] || '#fbbf24'}; font-size: 0.8rem; font-weight: 600;">⚡ ${c.severity}</span>` : '—'}</td>
      <td>${new Date(c.created_at).toLocaleDateString()}</td>
      <td>
        <button class="btn-secondary" style="padding: 0.3rem 0.65rem; font-size: 0.78rem;" onclick="trackComplaint('${c.complaint_id}'); switchTab('track');">Track</button>
      </td>
    </tr>
  `).join('');

  if (complaints.length === 0) {
    rows = `<tr><td colspan="8" style="text-align: center; color: var(--text-muted); padding: 2rem;">No complaints filed yet. <button class="btn-link" onclick="switchTab('submit')">File one now →</button></td></tr>`;
  }

  container.innerHTML = `
    <div class="stats-grid">
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(99, 102, 241, 0.2); color: var(--accent-indigo);">📋</div>
        <div class="stat-info"><div class="stat-value">${stats.total_complaints}</div><div class="stat-label">Total Filed</div></div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(245, 158, 11, 0.2); color: var(--accent-amber);">⏳</div>
        <div class="stat-info"><div class="stat-value">${stats.active_complaints}</div><div class="stat-label">Active Cases</div></div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(16, 185, 129, 0.2); color: var(--accent-emerald);">✅</div>
        <div class="stat-info"><div class="stat-value">${stats.resolved_complaints}</div><div class="stat-label">Resolved</div></div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div class="card-title">My Filed Complaints</div>
        <div style="display: flex; gap: 0.75rem;">
          <button class="btn-secondary" style="padding: 0.45rem 0.9rem; font-size: 0.82rem;" onclick="openSOSModal()">🆘 SOS</button>
          <button class="btn-primary" style="padding: 0.45rem 0.9rem; font-size: 0.82rem;" onclick="switchTab('submit')">+ File Complaint</button>
        </div>
      </div>
      <div class="table-responsive">
        <table class="custom-table">
          <thead>
            <tr><th>Case ID</th><th>Dept.</th><th>Category</th><th>Location</th><th>Status</th><th>Severity</th><th>Filed</th><th>Action</th></tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
    </div>
  `;
}

// ==========================================================================
// Police Dashboard
// ==========================================================================
async function loadPoliceDashboard() {
  if (!state.token || !state.currentUser || (state.currentUser.role !== 'Police Official' && state.currentUser.role !== 'Admin')) {
    showRoleForbiddenPrompt('tab-police-content', 'Police Official');
    return;
  }
  try {
    const [statsRes, casesRes] = await Promise.all([
      fetch(`${API_BASE}/police/statistics`, { headers: { 'Authorization': `Bearer ${state.token}` } }),
      fetch(`${API_BASE}/police/cases`, { headers: { 'Authorization': `Bearer ${state.token}` } })
    ]);
    if (statsRes.ok && casesRes.ok) {
      renderPolicePortal(await statsRes.json(), await casesRes.json());
    }
  } catch (err) {
    showToast('Failed to load police dashboard', 'error');
  }
}

function renderPolicePortal(stats, cases) {
  const container = document.getElementById('tab-police-content');
  renderDeptDashboard(container, '🚨 Police Department', cases, stats, {
    total: stats.total_cases,
    pending: stats.new_cases,
    in_progress: stats.under_investigation,
    resolved: stats.resolved_cases
  }, 'police', [
    'Case Generated', 'Acknowledged', 'Investigation in Progress', 'Resolved', 'Closed'
  ], '#60a5fa');
}

// ==========================================================================
// PWD Dashboard
// ==========================================================================
async function loadPWDDashboard() {
  if (!state.token || !state.currentUser || (state.currentUser.role !== 'PWD Official' && state.currentUser.role !== 'Admin')) {
    showRoleForbiddenPrompt('tab-pwd-content', 'PWD Official');
    return;
  }
  try {
    const [statsRes, complaintsRes] = await Promise.all([
      fetch(`${API_BASE}/pwd/statistics`, { headers: { 'Authorization': `Bearer ${state.token}` } }),
      fetch(`${API_BASE}/pwd/complaints`, { headers: { 'Authorization': `Bearer ${state.token}` } })
    ]);
    if (statsRes.ok && complaintsRes.ok) {
      const stats = await statsRes.json();
      const complaints = await complaintsRes.json();
      renderPWDPortal(stats, complaints);
    }
  } catch (err) {
    showToast('Failed to load PWD dashboard', 'error');
  }
}

function renderPWDPortal(stats, complaints) {
  const container = document.getElementById('tab-pwd-content');
  renderDeptDashboard(container, '🏗️ PWD Department — Infrastructure', complaints, stats, {
    total: stats.total_complaints,
    pending: stats.pending,
    in_progress: stats.in_progress,
    resolved: stats.resolved
  }, 'pwd', [
    'PWD Assigned', 'Received', 'Site Inspection', 'Estimate Prepared',
    'Approval Pending', 'Work Started', 'Work Completed', 'Resolved', 'Closed'
  ], '#fb923c');
}

// ==========================================================================
// Municipal Dashboard
// ==========================================================================
async function loadMunicipalDashboard() {
  if (!state.token || !state.currentUser || (state.currentUser.role !== 'Municipal Official' && state.currentUser.role !== 'Admin')) {
    showRoleForbiddenPrompt('tab-municipal-content', 'Municipal Official');
    return;
  }
  try {
    const [statsRes, complaintsRes] = await Promise.all([
      fetch(`${API_BASE}/municipal/statistics`, { headers: { 'Authorization': `Bearer ${state.token}` } }),
      fetch(`${API_BASE}/municipal/complaints`, { headers: { 'Authorization': `Bearer ${state.token}` } })
    ]);
    if (statsRes.ok && complaintsRes.ok) {
      const stats = await statsRes.json();
      const complaints = await complaintsRes.json();
      renderMunicipalPortal(stats, complaints);
    }
  } catch (err) {
    showToast('Failed to load municipal dashboard', 'error');
  }
}

function renderMunicipalPortal(stats, complaints) {
  const container = document.getElementById('tab-municipal-content');
  renderDeptDashboard(container, '🏙️ Municipal Department', complaints, stats, {
    total: stats.total_complaints,
    pending: stats.pending,
    in_progress: stats.in_progress,
    resolved: stats.resolved
  }, 'municipal', [
    'Municipal Assigned', 'Received', 'Inspection', 'Action Started', 'Work Completed', 'Resolved', 'Closed'
  ], '#a855f7');
}

// ==========================================================================
// Panchayat Dashboard
// ==========================================================================
async function loadPanchayatDashboard() {
  if (!state.token || !state.currentUser || (state.currentUser.role !== 'Panchayat Official' && state.currentUser.role !== 'Admin')) {
    showRoleForbiddenPrompt('tab-panchayat-content', 'Panchayat Official');
    return;
  }
  try {
    const [statsRes, complaintsRes] = await Promise.all([
      fetch(`${API_BASE}/panchayat/statistics`, { headers: { 'Authorization': `Bearer ${state.token}` } }),
      fetch(`${API_BASE}/panchayat/complaints`, { headers: { 'Authorization': `Bearer ${state.token}` } })
    ]);
    if (statsRes.ok && complaintsRes.ok) {
      renderPanchayatPortal(await statsRes.json(), await complaintsRes.json());
    }
  } catch (err) {
    showToast('Failed to load panchayat dashboard', 'error');
  }
}

function renderPanchayatPortal(stats, complaints) {
  const container = document.getElementById('tab-panchayat-content');
  renderDeptDashboard(container, '🌿 Panchayat Department — Civic', complaints, stats, {
    total: stats.total_complaints,
    pending: stats.submitted,
    in_progress: stats.in_progress,
    resolved: stats.resolved
  }, 'panchayat', [
    'Submitted', 'Acknowledged', 'In Progress', 'Resolved'
  ], '#34d399');
}

// ==========================================================================
// Generic Department Dashboard Renderer
// ==========================================================================
function renderDeptDashboard(container, title, complaints, statsRaw, stats, deptKey, allowedStatuses, accentColor) {
  const dc = DEPT_COLORS[deptKey] || { bg: 'rgba(99,102,241,0.2)', color: accentColor, icon: '🏢' };

  const endpointMap = {
    police: { list: `${API_BASE}/police/cases`, detail: (id) => `${API_BASE}/police/cases/${id}`, update: (id) => `${API_BASE}/police/cases/${id}/status` },
    pwd: { list: `${API_BASE}/pwd/complaints`, detail: (id) => `${API_BASE}/pwd/complaints/${id}`, update: (id) => `${API_BASE}/pwd/complaints/${id}/status` },
    municipal: { list: `${API_BASE}/municipal/complaints`, detail: (id) => `${API_BASE}/municipal/complaints/${id}`, update: (id) => `${API_BASE}/municipal/complaints/${id}/status` },
    panchayat: { list: `${API_BASE}/panchayat/complaints`, detail: (id) => `${API_BASE}/panchayat/complaints/${id}`, update: (id) => `${API_BASE}/panchayat/complaints/${id}/status` }
  };

  let rows = complaints.map(c => {
    const sevColor = SEVERITY_COLORS[c.severity] || '#fbbf24';
    return `
    <tr>
      <td style="font-family: monospace; font-weight: 700; color: ${accentColor};">${c.complaint_id}${c.is_sos ? ' 🆘' : ''}</td>
      <td><strong>${c.category}</strong></td>
      <td>${c.location_name || '—'}</td>
      <td><span class="badge badge-${c.status.toLowerCase().replace(/\s+/g, '-')}">${c.status}</span></td>
      <td>${c.severity ? `<span style="color: ${sevColor}; font-size: 0.8rem; font-weight: 700;">⚡ ${c.severity}</span>` : '—'}</td>
      <td>${c.identity_disclosed ? '🔓 Disclosed' : '🔒 Protected'}</td>
      <td>
        <button class="btn-primary" style="padding: 0.3rem 0.65rem; font-size: 0.78rem;" onclick="openCaseManageModal('${c.complaint_id}', '${deptKey}')">Manage</button>
      </td>
    </tr>
    `;
  }).join('');

  if (complaints.length === 0) {
    rows = `<tr><td colspan="7" style="text-align: center; color: var(--text-muted); padding: 2rem;">No complaints assigned to this department yet.</td></tr>`;
  }

  container.innerHTML = `
    <div class="stats-grid">
      <div class="stat-card">
        <div class="stat-icon" style="background: ${dc.bg}; color: ${accentColor};">${dc.icon}</div>
        <div class="stat-info"><div class="stat-value">${stats.total}</div><div class="stat-label">Total Assigned</div></div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(244, 63, 94, 0.2); color: #f43f5e;">⚡</div>
        <div class="stat-info"><div class="stat-value">${stats.pending}</div><div class="stat-label">Pending</div></div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(245, 158, 11, 0.2); color: var(--accent-amber);">🔍</div>
        <div class="stat-info"><div class="stat-value">${stats.in_progress}</div><div class="stat-label">In Progress</div></div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(16, 185, 129, 0.2); color: var(--accent-emerald);">🎯</div>
        <div class="stat-info"><div class="stat-value">${stats.resolved}</div><div class="stat-label">Resolved</div></div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div class="card-title">${title}</div>
        <span style="font-size: 0.82rem; color: var(--text-muted);">🔒 Citizen Identity Protected</span>
      </div>
      <div class="table-responsive">
        <table class="custom-table">
          <thead>
            <tr><th>Case ID</th><th>Category</th><th>Location</th><th>Status</th><th>Severity</th><th>Identity</th><th>Action</th></tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
    </div>
  `;
}

// ==========================================================================
// Admin & Audit Dashboard
// ==========================================================================
async function loadAdminDashboard() {
  if (!state.token || !state.currentUser || state.currentUser.role !== 'Admin') {
    showRoleForbiddenPrompt('tab-admin-content', 'System Admin');
    return;
  }
  try {
    const [statsRes, logsRes, authRes] = await Promise.all([
      fetch(`${API_BASE}/audit/stats`, { headers: { 'Authorization': `Bearer ${state.token}` } }),
      fetch(`${API_BASE}/audit?limit=25`, { headers: { 'Authorization': `Bearer ${state.token}` } }),
      fetch(`${API_BASE}/ai/authorities`)
    ]);
    if (statsRes.ok && logsRes.ok) {
      const stats = await statsRes.json();
      const logs = await logsRes.json();
      const authorities = authRes.ok ? await authRes.json() : [];
      renderAdminPortal(stats, logs, authorities);
    }
  } catch (err) {
    showToast('Failed to load admin console', 'error');
  }
}

function renderAdminPortal(stats, logs, authorities) {
  const container = document.getElementById('tab-admin-content');

  let auditRows = logs.map(l => `
    <tr>
      <td style="font-size: 0.78rem; color: var(--text-muted);">${new Date(l.timestamp).toLocaleTimeString()}</td>
      <td style="font-family: monospace; font-weight: 700; color: var(--accent-cyan);">${l.complaint_case_id || 'System'}</td>
      <td><strong>${l.action}</strong></td>
      <td>${l.user_role} (${l.performed_by_name})</td>
      <td style="font-size: 0.82rem; color: var(--text-secondary);">${l.details || ''}</td>
    </tr>
  `).join('');

  const authByType = {};
  authorities.forEach(a => {
    if (!authByType[a.authority_type]) authByType[a.authority_type] = [];
    authByType[a.authority_type].push(a);
  });

  let authCards = Object.entries(authByType).map(([type, auths]) => `
    <div>
      <h4 style="font-size: 0.85rem; font-weight: 700; color: var(--text-muted); text-transform: uppercase; margin-bottom: 0.75rem;">${type}</h4>
      ${auths.map(a => `
        <div style="background: rgba(15, 23, 42, 0.6); border: 1px solid var(--border-color); padding: 0.85rem; border-radius: var(--radius-md); margin-bottom: 0.5rem;">
          <div style="display: flex; justify-content: space-between; margin-bottom: 0.2rem;">
            <strong style="font-size: 0.88rem;">${a.name}</strong>
            <span class="badge badge-${a.authority_type.toLowerCase()}">${a.authority_type}</span>
          </div>
          <div style="font-size: 0.78rem; color: var(--text-muted);">${a.location}</div>
          <div style="font-size: 0.78rem; color: var(--accent-cyan); margin-top: 0.25rem;">📞 ${a.contact}</div>
        </div>
      `).join('')}
    </div>
  `).join('');

  container.innerHTML = `
    <div class="stats-grid">
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(168, 85, 247, 0.2); color: var(--accent-purple);">📜</div>
        <div class="stat-info"><div class="stat-value">${stats.total_events}</div><div class="stat-label">Audit Events</div></div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(6, 182, 212, 0.2); color: var(--accent-cyan);">🏢</div>
        <div class="stat-info"><div class="stat-value">${authorities.length}</div><div class="stat-label">Active Authorities</div></div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div class="card-title">Immutable Audit Trail</div>
        <span style="font-size: 0.82rem; color: var(--text-muted);">Real-time Activity Stream</span>
      </div>
      <div class="table-responsive">
        <table class="custom-table">
          <thead><tr><th>Time</th><th>Case ID</th><th>Action</th><th>Actor</th><th>Details</th></tr></thead>
          <tbody>${auditRows}</tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <div class="card-header"><div class="card-title">Registered Authorities (All Departments)</div></div>
      <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 1.5rem;">${authCards}</div>
    </div>
  `;
}

// ==========================================================================
// In-App Notifications
// ==========================================================================
async function fetchUnreadNotificationsCount() {
  if (!state.token) return;
  try {
    const res = await fetch(`${API_BASE}/notifications/unread-count`, {
      headers: { 'Authorization': `Bearer ${state.token}` }
    });
    if (res.ok) {
      const data = await res.json();
      const badge = document.getElementById('notif-counter-badge');
      if (badge) {
        badge.textContent = data.unread;
        badge.style.display = data.unread > 0 ? 'inline-block' : 'none';
      }
    }
  } catch (e) {}
}

async function loadNotifications() {
  if (!state.token) { showLoginPrompt('tab-notifications-content'); return; }
  try {
    const res = await fetch(`${API_BASE}/notifications`, {
      headers: { 'Authorization': `Bearer ${state.token}` }
    });
    if (res.ok) {
      renderNotifications(await res.json());
    }
  } catch (err) {
    showToast('Failed to load notifications', 'error');
  }
}

function renderNotifications(notifs) {
  const container = document.getElementById('tab-notifications-content');
  let items = notifs.map(n => `
    <div style="background: ${n.is_read ? 'rgba(15, 23, 42, 0.5)' : 'rgba(99, 102, 241, 0.15)'}; border: 1px solid ${n.is_read ? 'var(--border-color)' : 'rgba(99, 102, 241, 0.4)'}; padding: 1.25rem; border-radius: var(--radius-md); margin-bottom: 1rem; display: flex; justify-content: space-between; align-items: center;">
      <div>
        <div style="font-size: 0.78rem; color: var(--text-muted); margin-bottom: 0.25rem;">${new Date(n.created_at).toLocaleString()}</div>
        <div style="font-size: 0.92rem; font-weight: ${n.is_read ? '400' : '600'};">${n.message}</div>
      </div>
      <div style="display: flex; gap: 0.5rem;">
        ${n.complaint_case_id ? `<button class="btn-secondary" style="padding: 0.3rem 0.65rem; font-size: 0.78rem;" onclick="trackComplaint('${n.complaint_case_id}'); switchTab('track');">View</button>` : ''}
        ${!n.is_read ? `<button class="btn-primary" style="padding: 0.3rem 0.65rem; font-size: 0.78rem;" onclick="markNotificationRead(${n.id})">Mark Read</button>` : ''}
      </div>
    </div>
  `).join('');

  if (notifs.length === 0) items = '<p style="text-align: center; color: var(--text-muted); padding: 2rem;">No notifications yet.</p>';

  container.innerHTML = `
    <div class="card">
      <div class="card-header">
        <div class="card-title">In-App Notifications</div>
        <button class="btn-secondary" style="padding: 0.35rem 0.75rem; font-size: 0.8rem;" onclick="markAllNotificationsRead()">Mark All Read</button>
      </div>
      <div>${items}</div>
    </div>
  `;
}

async function markNotificationRead(id) {
  try {
    await fetch(`${API_BASE}/notifications/${id}/read`, { method: 'PUT', headers: { 'Authorization': `Bearer ${state.token}` } });
    loadNotifications();
    fetchUnreadNotificationsCount();
  } catch (e) {}
}

async function markAllNotificationsRead() {
  try {
    await fetch(`${API_BASE}/notifications/mark-all-read`, { method: 'PUT', headers: { 'Authorization': `Bearer ${state.token}` } });
    loadNotifications();
    fetchUnreadNotificationsCount();
  } catch (e) {}
}

// ==========================================================================
// Case Management Modal (All Departments)
// ==========================================================================
async function openCaseManageModal(caseId, deptType) {
  const endpoints = {
    police: `${API_BASE}/police/cases/${caseId}`,
    pwd: `${API_BASE}/pwd/complaints/${caseId}`,
    municipal: `${API_BASE}/municipal/complaints/${caseId}`,
    panchayat: `${API_BASE}/panchayat/complaints/${caseId}`
  };

  const allowedStatusMap = {
    police: ['Case Generated', 'Acknowledged', 'Investigation in Progress', 'Resolved', 'Closed'],
    pwd: ['PWD Assigned', 'Received', 'Site Inspection', 'Estimate Prepared', 'Approval Pending', 'Work Started', 'Work Completed', 'Resolved', 'Closed'],
    municipal: ['Municipal Assigned', 'Received', 'Inspection', 'Action Started', 'Work Completed', 'Resolved', 'Closed'],
    panchayat: ['Submitted', 'Acknowledged', 'In Progress', 'Resolved']
  };

  try {
    const res = await fetch(endpoints[deptType], { headers: { 'Authorization': `Bearer ${state.token}` } });
    if (!res.ok) return;
    const c = await res.json();

    const allowedStatuses = allowedStatusMap[deptType] || [];
    const statusOptions = allowedStatuses.map(s => `<option value="${s}" ${s === c.status ? 'selected' : ''}>${s}</option>`).join('');

    const sevColor = SEVERITY_COLORS[c.severity] || '#fbbf24';

    const modal = document.getElementById('manage-modal');
    const body = document.getElementById('manage-modal-body');

    let mediaHTML = '';
    if (c.media_urls) {
      try {
        const urls = JSON.parse(c.media_urls);
        if (urls && urls.length > 0) {
          mediaHTML = `<div style="margin-top: 0.75rem; padding-top: 0.75rem; border-top: 1px solid var(--border-color);">
            <small style="color: var(--accent-cyan);">📎 Evidence (${urls.length} files)</small>
            <div style="display: flex; gap: 0.5rem; flex-wrap: wrap; margin-top: 0.35rem;">
              ${urls.map(url => {
                const isVid = url.match(/\.(mp4|webm|mov)$/i);
                return isVid
                  ? `<video src="${url}" controls style="height: 80px; border-radius: 6px; background: #000;"></video>`
                  : `<a href="${url}" target="_blank"><img src="${url}" style="height: 80px; border-radius: 6px; object-fit: cover;"></a>`;
              }).join('')}
            </div>
          </div>`;
        }
      } catch (e) {}
    }
    if (!mediaHTML && c.media_url) {
      const isVid = c.media_type === 'video';
      mediaHTML = `<div style="margin-top: 0.75rem; padding-top: 0.75rem; border-top: 1px solid var(--border-color);">
        <small style="color: var(--accent-cyan);">Evidence (${isVid ? 'Video' : 'Photo'})</small><br/>
        ${isVid ? `<video src="${c.media_url}" controls style="width: 100%; max-height: 200px; border-radius: 6px; background: #000;"></video>`
          : `<a href="${c.media_url}" target="_blank"><img src="${c.media_url}" style="max-width: 100%; max-height: 180px; border-radius: 6px; object-fit: contain;"></a>`}
      </div>`;
    }

    body.innerHTML = `
      <div class="card-header" style="margin-top: 0; padding-top: 0;">
        <div>
          <div style="font-size: 0.78rem; color: var(--text-muted);">MANAGE — ${deptType.toUpperCase()}</div>
          <div class="card-title" style="color: var(--accent-cyan); font-family: monospace;">${c.complaint_id}${c.is_sos ? ' 🆘 SOS' : ''}</div>
        </div>
        <div style="display: flex; gap: 0.5rem; align-items: center;">
          ${c.severity ? `<span style="border: 1px solid ${sevColor}; color: ${sevColor}; padding: 0.2rem 0.6rem; border-radius: 999px; font-size: 0.72rem; font-weight: 700;">⚡ ${c.severity}</span>` : ''}
          <span class="badge badge-${c.status.toLowerCase().replace(/\s+/g, '-')}">${c.status}</span>
        </div>
      </div>

      <div style="background: rgba(15, 23, 42, 0.6); padding: 1rem; border-radius: var(--radius-md); margin-bottom: 1.25rem; border: 1px solid var(--border-color);">
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.6rem; margin-bottom: 0.6rem; font-size: 0.85rem;">
          <div><small style="color: var(--text-muted);">Category:</small> <strong>${c.category}</strong></div>
          <div><small style="color: var(--text-muted);">Location:</small> <strong>${c.location_name || '—'}</strong></div>
          <div><small style="color: var(--text-muted);">Identity:</small> <strong>${c.citizen_name || '[Protected]'}</strong></div>
          <div><small style="color: var(--text-muted);">Police Flag:</small> <strong>${c.police_involvement ? '🚨 Yes' : 'No'}</strong></div>
        </div>
        <div style="font-size: 0.85rem; margin-bottom: 0.5rem;">
          <small style="color: var(--text-muted);">Description:</small><br/>${c.description}
        </div>
        ${c.ai_summary ? `<div style="font-size: 0.78rem; color: var(--text-muted); padding-top: 0.5rem; border-top: 1px solid var(--border-color);">🤖 ${c.ai_summary}</div>` : ''}
        ${mediaHTML}
      </div>

      <form id="update-status-form" onsubmit="submitStatusUpdate(event, '${c.complaint_id}', '${deptType}')">
        <div class="form-group">
          <label class="form-label">Update Status</label>
          <select id="modal-status-select" class="form-control">${statusOptions}</select>
        </div>
        <div class="form-group">
          <label class="form-label">Official Remarks / Progress Notes</label>
          <textarea id="modal-remarks-input" class="form-control" placeholder="Enter investigation notes, progress details, or resolution summary..."></textarea>
        </div>
        <div style="display: flex; justify-content: flex-end; gap: 0.75rem;">
          <button type="button" class="btn-secondary" onclick="closeModal('manage-modal')">Cancel</button>
          <button type="submit" class="btn-primary">Save Update</button>
        </div>
      </form>
    `;
    modal.classList.add('active');
  } catch (err) {
    showToast('Failed to open case', 'error');
  }
}

async function submitStatusUpdate(e, caseId, deptType) {
  e.preventDefault();
  const newStatus = document.getElementById('modal-status-select').value;
  const remarks = document.getElementById('modal-remarks-input').value;

  const updateEndpoints = {
    police: `${API_BASE}/police/cases/${caseId}/status`,
    pwd: `${API_BASE}/pwd/complaints/${caseId}/status`,
    municipal: `${API_BASE}/municipal/complaints/${caseId}/status`,
    panchayat: `${API_BASE}/panchayat/complaints/${caseId}/status`
  };

  try {
    const res = await fetch(updateEndpoints[deptType], {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${state.token}` },
      body: JSON.stringify({ status: newStatus, remarks })
    });
    if (res.ok) {
      closeModal('manage-modal');
      showToast(`✅ Case ${caseId} updated to "${newStatus}"`, 'success');
      if (deptType === 'police') loadPoliceDashboard();
      else if (deptType === 'pwd') loadPWDDashboard();
      else if (deptType === 'municipal') loadMunicipalDashboard();
      else loadPanchayatDashboard();
      loadDepartmentStats();
    } else {
      const err = await res.json();
      showToast(err.detail || 'Update failed', 'error');
    }
  } catch (e) {
    showToast('Failed to update status', 'error');
  }
}

// ==========================================================================
// Modal Helpers & UI Toasts
// ==========================================================================
function closeModal(id) {
  const modal = document.getElementById(id);
  if (modal) modal.classList.remove('active');
}

function showLoginPrompt(containerId) {
  const c = document.getElementById(containerId);
  c.innerHTML = `
    <div class="card" style="text-align: center; padding: 3rem 1.5rem;">
      <div style="font-size: 2.5rem; margin-bottom: 1rem;">🔐</div>
      <h2>Authentication Required</h2>
      <p style="color: var(--text-secondary); margin: 0.5rem auto 1.5rem; max-width: 450px;">
        Please log in or create an account to access this section.
      </p>
      <button class="btn-primary" onclick="openAuthModal()">Login / Register</button>
    </div>
  `;
}

function showRoleForbiddenPrompt(containerId, requiredRole) {
  const c = document.getElementById(containerId);
  c.innerHTML = `
    <div class="card" style="text-align: center; padding: 3rem 1.5rem;">
      <div style="font-size: 2.5rem; margin-bottom: 1rem;">🚫</div>
      <h2>Role Access Restricted</h2>
      <p style="color: var(--text-secondary); margin: 0.5rem auto 1.5rem; max-width: 450px;">
        This portal is restricted to <strong>${requiredRole}</strong> accounts.<br>
        Use the Quick Demo Bar to switch roles, or log in with the correct account.
      </p>
      <button class="btn-primary" onclick="openAuthModal()">Login</button>
    </div>
  `;
}

function showToast(msg, type = 'info') {
  const toast = document.createElement('div');
  const colors = { error: '#f43f5e', success: '#10b981', warning: '#f59e0b', info: '#6366f1' };
  toast.style.cssText = `
    position: fixed; bottom: 24px; right: 24px; padding: 0.75rem 1.5rem;
    border-radius: var(--radius-md); background: ${colors[type] || colors.info};
    color: #fff; font-weight: 600; font-size: 0.88rem; z-index: 9999;
    box-shadow: 0 4px 20px rgba(0,0,0,0.3); max-width: 380px;
    animation: slideInRight 0.3s ease;
  `;
  toast.textContent = msg;
  document.body.appendChild(toast);
  setTimeout(() => toast.remove(), 3500);
}

// ==========================================================================
// In-App Live Camera & Video Recorder System (WebRTC & MediaRecorder)
// ==========================================================================
const camState = {
  stream: null,
  mode: 'photo', // 'photo' | 'video'
  mediaRecorder: null,
  recordedChunks: [],
  recordingInterval: null,
  recordingSeconds: 0,
  capturedBlob: null,
  selectedDeviceId: null
};

async function openInAppCamera(initialMode = 'photo') {
  const modal = document.getElementById('camera-modal');
  modal.classList.add('active');
  switchCameraMode(initialMode);
}

async function startCameraStream(preferredDeviceId = null) {
  stopAllCameraTracks();
  const statusMsg = document.getElementById('camera-status-msg');
  statusMsg.style.display = 'none';

  const isVideoMode = camState.mode === 'video';
  const videoConstraints = {
    facingMode: { ideal: 'environment' },
    width: { ideal: 1280 },
    height: { ideal: 720 }
  };

  if (preferredDeviceId) {
    videoConstraints.deviceId = { exact: preferredDeviceId };
    delete videoConstraints.facingMode;
  }

  const constraints = {
    video: videoConstraints,
    audio: isVideoMode // Only request microphone when in video mode
  };

  try {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      throw new Error('Camera access is not supported on this browser/insecure context.');
    }

    const stream = await navigator.mediaDevices.getUserMedia(constraints);
    camState.stream = stream;

    const videoEl = document.getElementById('camera-video-stream');
    videoEl.srcObject = stream;
    videoEl.style.display = 'block';

    // Populate camera devices dropdown if multiple available
    await populateCameraDevices();

    statusMsg.style.display = 'none';
  } catch (err) {
    console.error('Camera access error:', err);
    statusMsg.style.display = 'block';
    statusMsg.className = 'location-status-badge warning';
    statusMsg.innerHTML = `
      ⚠️ <strong>Camera Unavailable:</strong> ${err.message || 'Permission denied or no camera device found.'}<br>
      <button type="button" class="btn-secondary" style="margin-top: 0.5rem; font-size: 0.8rem; padding: 0.35rem 0.75rem;" onclick="document.getElementById('evidence-file-input').click(); closeCameraModal();">
        📁 Choose file from device instead
      </button>
    `;
  }
}

async function populateCameraDevices() {
  try {
    const devices = await navigator.mediaDevices.enumerateDevices();
    const videoDevices = devices.filter(d => d.kind === 'videoinput');
    const selectContainer = document.getElementById('camera-device-select-container');
    const select = document.getElementById('camera-device-select');

    if (videoDevices.length > 1) {
      select.innerHTML = videoDevices.map((d, idx) => `
        <option value="${d.deviceId}" ${d.deviceId === camState.selectedDeviceId ? 'selected' : ''}>
          ${d.label || `Camera ${idx + 1}`}
        </option>
      `).join('');
      selectContainer.style.display = 'block';
    } else {
      selectContainer.style.display = 'none';
    }
  } catch (e) {}
}

function switchCameraDevice(deviceId) {
  camState.selectedDeviceId = deviceId;
  startCameraStream(deviceId);
}

function switchCameraMode(mode) {
  camState.mode = mode;

  // Update tabs
  document.getElementById('cam-mode-photo-btn').classList.toggle('active', mode === 'photo');
  document.getElementById('cam-mode-video-btn').classList.toggle('active', mode === 'video');

  document.getElementById('camera-modal-icon').textContent = mode === 'photo' ? '📷' : '🎥';
  document.getElementById('camera-modal-title').textContent = mode === 'photo' ? 'In-App Camera (Snap Photo)' : 'In-App Video (Record Live)';

  // Controls visibility
  document.getElementById('cam-photo-controls').style.display = mode === 'photo' ? 'flex' : 'none';
  document.getElementById('cam-video-controls').style.display = mode === 'video' ? 'flex' : 'none';

  // Reset viewfinders
  resetCameraViews();
  startCameraStream(camState.selectedDeviceId);
}

function resetCameraViews() {
  document.getElementById('camera-video-stream').style.display = 'block';
  document.getElementById('camera-captured-image').style.display = 'none';
  document.getElementById('camera-recorded-video').style.display = 'none';
  document.getElementById('recording-live-indicator').style.display = 'none';

  // Photo buttons
  document.getElementById('btn-snap-photo').style.display = 'inline-block';
  document.getElementById('btn-retake-photo').style.display = 'none';
  document.getElementById('btn-use-photo').style.display = 'none';

  // Video buttons
  document.getElementById('btn-start-record').style.display = 'inline-block';
  document.getElementById('btn-stop-record').style.display = 'none';
  document.getElementById('btn-retake-video').style.display = 'none';
  document.getElementById('btn-use-video').style.display = 'none';

  if (camState.recordingInterval) {
    clearInterval(camState.recordingInterval);
    camState.recordingInterval = null;
  }
}

// ---------------- Photo Capture ----------------
function snapPhoto() {
  const videoEl = document.getElementById('camera-video-stream');
  const canvas = document.getElementById('camera-snapshot-canvas');
  const imgEl = document.getElementById('camera-captured-image');

  if (!videoEl || !canvas || !camState.stream) return;

  const width = videoEl.videoWidth || 1280;
  const height = videoEl.videoHeight || 720;
  canvas.width = width;
  canvas.height = height;

  const ctx = canvas.getContext('2d');
  ctx.drawImage(videoEl, 0, 0, width, height);

  canvas.toBlob((blob) => {
    if (!blob) {
      showToast('Failed to capture snapshot', 'error');
      return;
    }
    camState.capturedBlob = blob;
    const url = URL.createObjectURL(blob);
    imgEl.src = url;

    // Switch view to captured photo review
    videoEl.style.display = 'none';
    imgEl.style.display = 'block';

    // Buttons
    document.getElementById('btn-snap-photo').style.display = 'none';
    document.getElementById('btn-retake-photo').style.display = 'inline-block';
    document.getElementById('btn-use-photo').style.display = 'inline-block';
  }, 'image/jpeg', 0.92);
}

function retakePhoto() {
  camState.capturedBlob = null;
  resetCameraViews();
}

function attachCapturedPhoto() {
  if (!camState.capturedBlob) return;

  const filename = `snap_${new Date().toISOString().replace(/[-:T.]/g, '').slice(0, 14)}.jpg`;
  const file = new File([camState.capturedBlob], filename, { type: 'image/jpeg' });

  if (state.selectedMediaFiles.length >= 10) {
    showToast('Maximum 10 files allowed.', 'error');
    return;
  }

  state.selectedMediaFiles.push({
    file,
    url: URL.createObjectURL(camState.capturedBlob),
    media_type: 'image'
  });

  renderMultiMediaPreview();
  closeCameraModal();
  showToast('📸 Photo captured & attached as evidence!', 'success');
}

// ---------------- Video Recording ----------------
function startVideoRecording() {
  if (!camState.stream) {
    showToast('Camera stream is not active', 'error');
    return;
  }

  camState.recordedChunks = [];
  let mimeType = 'video/webm;codecs=vp8,opus';
  if (!MediaRecorder.isTypeSupported(mimeType)) {
    mimeType = 'video/webm';
    if (!MediaRecorder.isTypeSupported(mimeType)) {
      mimeType = 'video/mp4';
      if (!MediaRecorder.isTypeSupported(mimeType)) {
        mimeType = '';
      }
    }
  }

  try {
    camState.mediaRecorder = mimeType ? new MediaRecorder(camState.stream, { mimeType }) : new MediaRecorder(camState.stream);
  } catch (e) {
    camState.mediaRecorder = new MediaRecorder(camState.stream);
  }

  camState.mediaRecorder.ondataavailable = (event) => {
    if (event.data && event.data.size > 0) {
      camState.recordedChunks.push(event.data);
    }
  };

  camState.mediaRecorder.onstop = () => {
    const finalMime = camState.mediaRecorder.mimeType || 'video/webm';
    const blob = new Blob(camState.recordedChunks, { type: finalMime });
    camState.capturedBlob = blob;

    const videoPlayer = document.getElementById('camera-recorded-video');
    videoPlayer.src = URL.createObjectURL(blob);

    // Switch view to recorded video player review
    document.getElementById('camera-video-stream').style.display = 'none';
    videoPlayer.style.display = 'block';

    // Buttons
    document.getElementById('btn-stop-record').style.display = 'none';
    document.getElementById('btn-retake-video').style.display = 'inline-block';
    document.getElementById('btn-use-video').style.display = 'inline-block';
  };

  camState.mediaRecorder.start(1000); // 1-sec chunks
  camState.recordingSeconds = 0;

  // Show recording pill indicator
  const indicator = document.getElementById('recording-live-indicator');
  const timerText = document.getElementById('recording-timer-text');
  indicator.style.display = 'flex';
  timerText.textContent = '00:00';

  camState.recordingInterval = setInterval(() => {
    camState.recordingSeconds++;
    const mins = String(Math.floor(camState.recordingSeconds / 60)).padStart(2, '0');
    const secs = String(camState.recordingSeconds % 60).padStart(2, '0');
    timerText.textContent = `${mins}:${secs}`;

    // Auto-stop at 60 seconds
    if (camState.recordingSeconds >= 60) {
      stopVideoRecording();
      showToast('Maximum 60s video recording reached', 'warning');
    }
  }, 1000);

  document.getElementById('btn-start-record').style.display = 'none';
  document.getElementById('btn-stop-record').style.display = 'inline-block';
}

function stopVideoRecording() {
  if (camState.mediaRecorder && camState.mediaRecorder.state !== 'inactive') {
    camState.mediaRecorder.stop();
  }
  if (camState.recordingInterval) {
    clearInterval(camState.recordingInterval);
    camState.recordingInterval = null;
  }
  document.getElementById('recording-live-indicator').style.display = 'none';
}

function retakeVideo() {
  camState.capturedBlob = null;
  camState.recordedChunks = [];
  const videoPlayer = document.getElementById('camera-recorded-video');
  videoPlayer.pause();
  videoPlayer.src = '';
  resetCameraViews();
}

function attachCapturedVideo() {
  if (!camState.capturedBlob) return;

  const ext = camState.capturedBlob.type.includes('mp4') ? 'mp4' : 'webm';
  const filename = `rec_${new Date().toISOString().replace(/[-:T.]/g, '').slice(0, 14)}.${ext}`;
  const file = new File([camState.capturedBlob], filename, { type: camState.capturedBlob.type || 'video/webm' });

  if (state.selectedMediaFiles.length >= 10) {
    showToast('Maximum 10 files allowed.', 'error');
    return;
  }

  state.selectedMediaFiles.push({
    file,
    url: URL.createObjectURL(camState.capturedBlob),
    media_type: 'video'
  });

  renderMultiMediaPreview();
  closeCameraModal();
  showToast('🎥 Video recorded & attached as evidence!', 'success');
}

function stopAllCameraTracks() {
  if (camState.stream) {
    camState.stream.getTracks().forEach(track => {
      try { track.stop(); } catch (e) {}
    });
    camState.stream = null;
  }
}

function closeCameraModal() {
  stopVideoRecording();
  stopAllCameraTracks();
  closeModal('camera-modal');
}

