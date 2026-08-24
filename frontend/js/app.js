/**
 * Secure City — Frontend Application Engine
 * Handles State, i18n Localization, AI live classification, Routing preview,
 * Role portals (Citizen, Police, Panchayat, Admin), and In-App Notifications.
 */

const API_BASE = '/api';

const state = {
  currentLang: 'en',
  locales: {},
  currentUser: null,
  token: localStorage.getItem('securecity_token') || null,
  activeTab: 'home',
  selectedCase: null
};

// Preset Geolocation coordinates in Bengaluru for quick selection
const LOCATION_PRESETS = {
  "indiranagar": { name: "Indiranagar 100ft Road", lat: 12.9784, lon: 77.6408 },
  "koramangala": { name: "Koramangala 80ft Road", lat: 12.9352, lon: 77.6245 },
  "whitefield": { name: "Whitefield Main Road", lat: 12.9698, lon: 77.7499 },
  "jayanagar": { name: "Jayanagar 4th Block", lat: 12.9250, lon: 77.5838 },
  "mg_road": { name: "MG Road Metro Station", lat: 12.9756, lon: 77.6066 }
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
  
  // Check URL query parameters for tracking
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
      if (langSelect) {
        langSelect.value = lang;
      }
      const langBtn = document.getElementById('lang-toggle-btn');
      if (langBtn) {
        langBtn.textContent = lang === 'en' ? 'ಕನ್ನಡ' : 'English';
      }
    }
  } catch (err) {
    console.warn('Localization fallback to static text:', err);
  }
}

function changeLanguage(lang) {
  loadLanguage(lang);
}

function toggleLanguage() {
  const supported = ['en', 'kn', 'hi', 'te', 'ta', 'ml'];
  const currentIndex = supported.indexOf(state.currentLang);
  const nextLang = supported[(currentIndex + 1) % supported.length];
  loadLanguage(nextLang);
}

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

function t(key, fallback = '') {
  return state.locales[key] || fallback;
}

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

  // Role specific tab loaders
  if (tabName === 'citizen') loadCitizenDashboard();
  if (tabName === 'police') loadPoliceDashboard();
  if (tabName === 'panchayat') loadPanchayatDashboard();
  if (tabName === 'admin') loadAdminDashboard();
  if (tabName === 'notifications') loadNotifications();
}

// ==========================================================================
// Authentication & Demo Accounts
// ==========================================================================
async function quickDemoLogin(username, password, role) {
  try {
    const res = await fetch(`${API_BASE}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password })
    });
    const data = await res.json();
    if (res.ok) {
      setAuth(data.access_token, data.user);
      showToast(`Logged in as ${role} (${username})`);
      if (role === 'Citizen') switchTab('citizen');
      else if (role === 'Police') switchTab('police');
      else if (role === 'Panchayat') switchTab('panchayat');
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
  const userRoleDisplay = document.getElementById('user-role-badge');
  if (state.currentUser) {
    authContainer.innerHTML = `
      <span style="font-size: 0.85rem; font-weight: 600; color: var(--text-secondary);">
        👤 ${state.currentUser.username} (${state.currentUser.role})
      </span>
      <button class="btn-secondary" style="padding: 0.4rem 0.8rem; font-size: 0.8rem;" onclick="logout()">Logout</button>
    `;
    if (userRoleDisplay) userRoleDisplay.textContent = state.currentUser.role;
  } else {
    authContainer.innerHTML = `
      <button class="btn-auth" onclick="openAuthModal()">Login / Register</button>
    `;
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
          badge.innerHTML = `✨ AI Detected: <strong>${data.category}</strong> (${data.complaint_type} → ${data.assigned_authority_type})`;
          badge.className = 'ai-badge active';
          
          // Pre-select category dropdown if available
          const catSelect = document.getElementById('complaint-category');
          if (catSelect) catSelect.value = data.category;
          
          // Trigger routing update if location exists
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
      const statusBadge = document.getElementById('location-detection-badge');
      if (statusBadge) {
        statusBadge.style.display = 'none';
      }
      updateRoutePreview();
    }
  });
}

function triggerLiveRoutingPreview() {
  updateRoutePreview();
}

// ==========================================================================
// Automatic GPS Location Tracing & Reverse Geocoding
// ==========================================================================
async function detectCurrentLocation() {
  const btn = document.getElementById('btn-auto-locate');
  const btnText = document.getElementById('locate-btn-text');
  const statusBadge = document.getElementById('location-detection-badge');

  if (!navigator.geolocation) {
    showToast('Geolocation is not supported by your browser', 'error');
    return;
  }

  if (btnText) btnText.textContent = 'Tracing GPS Location...';
  if (btn) btn.classList.add('loading');
  if (statusBadge) {
    statusBadge.style.display = 'block';
    statusBadge.className = 'location-status-badge info';
    statusBadge.innerHTML = '📡 Connecting to GPS & network geolocation service...';
  }

  navigator.geolocation.getCurrentPosition(
    async (position) => {
      const lat = parseFloat(position.coords.latitude.toFixed(6));
      const lon = parseFloat(position.coords.longitude.toFixed(6));
      const accuracy = Math.round(position.coords.accuracy || 10);

      document.getElementById('complaint-lat').value = lat;
      document.getElementById('complaint-lon').value = lon;

      let detectedName = `Location (${lat}, ${lon})`;

      // Reverse geocoding lookup via OpenStreetMap or closest known landmark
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
        let minD = 999999;
        let closestPreset = null;
        for (const [k, p] of Object.entries(LOCATION_PRESETS)) {
          const d = Math.hypot(p.lat - lat, p.lon - lon);
          if (d < minD) {
            minD = d;
            closestPreset = p.name;
          }
        }
        if (closestPreset && minD < 0.15) {
          detectedName = `Near ${closestPreset}`;
        }
      }

      document.getElementById('complaint-location').value = detectedName;

      if (statusBadge) {
        statusBadge.className = 'location-status-badge success';
        statusBadge.innerHTML = `📍 <strong>Auto-Detected:</strong> ${detectedName} <span style="opacity: 0.85;">(±${accuracy}m GPS accuracy)</span>`;
      }

      if (btnText) btnText.textContent = '✓ Location Traced';
      if (btn) btn.classList.remove('loading');

      triggerLiveRoutingPreview();
      showToast('Live location traced successfully!', 'success');
    },
    (error) => {
      if (btnText) btnText.textContent = 'Auto-Detect My Current Location';
      if (btn) btn.classList.remove('loading');
      if (statusBadge) {
        statusBadge.className = 'location-status-badge warning';
        statusBadge.innerHTML = '⚠️ GPS permission timed out or unavailable. Defaulted to Bengaluru Central.';
      }
      showToast('Could not access GPS. Please type your location landmark.', 'warning');
    },
    { enableHighAccuracy: true, timeout: 8000, maximumAge: 0 }
  );
}

// ==========================================================================
// Photo & Video Evidence Upload
// ==========================================================================
let selectedMediaFile = null;

function initDragAndDrop() {
  const dropzone = document.getElementById('file-dropzone');
  if (!dropzone) return;

  ['dragenter', 'dragover'].forEach(eventName => {
    dropzone.addEventListener(eventName, (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropzone.classList.add('dragover');
    }, false);
  });

  ['dragleave', 'drop'].forEach(eventName => {
    dropzone.addEventListener(eventName, (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropzone.classList.remove('dragover');
    }, false);
  });

  dropzone.addEventListener('drop', (e) => {
    const dt = e.dataTransfer;
    const files = dt.files;
    if (files && files.length > 0) {
      handleEvidenceFileSelect({ target: { files } });
    }
  }, false);
}

function handleEvidenceFileSelect(event) {
  const file = event.target.files && event.target.files[0] ? event.target.files[0] : null;
  if (!file) return;

  const isImage = file.type.startsWith('image/');
  const isVideo = file.type.startsWith('video/');

  if (!isImage && !isVideo) {
    showToast('Please select an image (JPG, PNG, WebP) or video (MP4, WebM) file.', 'error');
    return;
  }

  // 50MB limit
  if (file.size > 50 * 1024 * 1024) {
    showToast('File size exceeds 50MB limit. Please upload a smaller file.', 'error');
    return;
  }

  selectedMediaFile = file;
  renderMediaPreview(file, isImage);
}

function renderMediaPreview(file, isImage) {
  const previewContainer = document.getElementById('media-preview-container');
  if (!previewContainer) return;

  const fileUrl = URL.createObjectURL(file);
  const sizeMB = (file.size / (1024 * 1024)).toFixed(2);

  previewContainer.style.display = 'block';
  previewContainer.innerHTML = `
    <div class="media-preview-card">
      <div class="media-preview-header">
        <div style="display: flex; align-items: center; gap: 0.5rem;">
          <span style="font-size: 1.25rem;">${isImage ? '🖼️' : '🎬'}</span>
          <div>
            <div style="font-weight: 600; font-size: 0.9rem; word-break: break-all;">${file.name}</div>
            <div style="font-size: 0.75rem; color: var(--text-muted);">${isImage ? 'Photo Evidence' : 'Video Evidence'} • ${sizeMB} MB</div>
          </div>
        </div>
        <button type="button" class="btn-remove-media" onclick="removeSelectedMedia()">❌ Remove</button>
      </div>
      <div class="media-preview-content">
        ${isImage 
          ? `<img src="${fileUrl}" alt="Evidence Preview" class="evidence-preview-img" />` 
          : `<video src="${fileUrl}" controls class="evidence-preview-video"></video>`}
      </div>
    </div>
  `;
}

function removeSelectedMedia() {
  selectedMediaFile = null;
  const fileInput = document.getElementById('evidence-file-input');
  if (fileInput) fileInput.value = '';
  const previewContainer = document.getElementById('media-preview-container');
  if (previewContainer) {
    previewContainer.style.display = 'none';
    previewContainer.innerHTML = '';
  }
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

    // Upload media file if user selected one
    if (selectedMediaFile) {
      try {
        const formData = new FormData();
        formData.append('file', selectedMediaFile);
        const uploadRes = await fetch(`${API_BASE}/complaints/upload`, {
          method: 'POST',
          body: formData
        });
        if (uploadRes.ok) {
          const uploadData = await uploadRes.json();
          mediaUrl = uploadData.url;
          mediaType = uploadData.media_type;
        } else {
          showToast('Failed to upload evidence file', 'error');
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
      media_type: mediaType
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
      } else {
        showToast(data.detail || 'Submission failed', 'error');
      }
    } catch (err) {
      showToast('Error submitting complaint', 'error');
    }
  });
}

function showSubmissionSuccessModal(caseData) {
  const modal = document.getElementById('success-modal');
  const body = document.getElementById('success-modal-body');
  body.innerHTML = `
    <div style="text-align: center; padding: 1rem 0;">
      <div style="font-size: 3rem; margin-bottom: 1rem;">✅</div>
      <h2 style="font-weight: 800; margin-bottom: 0.5rem;">Complaint Successfully Filed!</h2>
      <p style="color: var(--text-secondary); margin-bottom: 1.5rem;">
        Your grievance has been automatically categorized and routed.
      </p>
      
      <div style="background: rgba(15, 23, 42, 0.8); border: 1px solid var(--border-glow); padding: 1.5rem; border-radius: var(--radius-md); margin-bottom: 1.5rem;">
        <div style="font-size: 0.85rem; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.05em;">Unique Case ID</div>
        <div style="font-size: 2rem; font-weight: 800; color: var(--accent-cyan); font-family: monospace; margin: 0.35rem 0;">
          ${caseData.complaint_id}
        </div>
        <div style="display: flex; justify-content: center; gap: 0.5rem; margin-top: 0.75rem;">
          <span class="badge badge-${caseData.authority_type.toLowerCase()}">${caseData.authority_type} Department</span>
          <span class="badge badge-submitted">${caseData.category}</span>
        </div>
      </div>

      <p style="font-size: 0.88rem; color: var(--text-secondary); margin-bottom: 1.5rem;">
        🔒 <strong>Identity Protection:</strong> ${caseData.identity_disclosed ? 'Disclosed with consent' : '100% Protected Anonymous'}
      </p>

      <button class="btn-primary" onclick="trackComplaint('${caseData.complaint_id}'); closeModal('success-modal'); switchTab('track');">
        Track Case Timeline Now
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
          <h3>No Case Found with ID: "${caseIdentifier}"</h3>
          <p style="color: var(--text-secondary); margin-top: 0.5rem;">Please check the format (e.g. POL-2026-00001 or CIV-2026-00001) and try again.</p>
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
  
  let historyHTML = '';
  if (c.status_history && c.status_history.length > 0) {
    historyHTML = c.status_history.map(h => `
      <div class="timeline-item">
        <div class="timeline-date">${new Date(h.changed_at).toLocaleString()}</div>
        <div class="timeline-content">
          <div class="timeline-title">${h.new_status} (by ${h.changed_by_name})</div>
          <div class="timeline-desc">${h.remarks || 'Status update logged in system.'}</div>
        </div>
      </div>
    `).join('');
  } else {
    historyHTML = '<p style="color: var(--text-muted);">No timeline updates recorded yet.</p>';
  }

  container.innerHTML = `
    <div class="card">
      <div class="card-header">
        <div>
          <div style="font-size: 0.85rem; color: var(--text-muted);">CASE RECORD</div>
          <div class="card-title" style="color: var(--accent-cyan); font-family: monospace;">${c.complaint_id}</div>
        </div>
        <div>
          <span class="badge ${statusBadgeClass}">${c.status}</span>
        </div>
      </div>

      <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 1.5rem; margin-bottom: 2rem;">
        <div>
          <label class="form-label" style="font-size: 0.8rem; color: var(--text-muted);">CATEGORY</label>
          <div style="font-weight: 600;">${c.category} (${c.complaint_type})</div>
        </div>
        <div>
          <label class="form-label" style="font-size: 0.8rem; color: var(--text-muted);">ASSIGNED AUTHORITY</label>
          <div style="font-weight: 600;">${c.assigned_authority ? c.assigned_authority.name : 'Central Unit'}</div>
          <small style="color: var(--text-secondary);">${c.assigned_authority ? c.assigned_authority.location : ''}</small>
        </div>
        <div>
          <label class="form-label" style="font-size: 0.8rem; color: var(--text-muted);">INCIDENT LOCATION</label>
          <div style="font-weight: 600;">${c.location}</div>
        </div>
        <div>
          <label class="form-label" style="font-size: 0.8rem; color: var(--text-muted);">SUBMITTED DATE</label>
          <div style="font-weight: 600;">${new Date(c.created_at).toLocaleString()}</div>
        </div>
      </div>

      <div style="background: rgba(15, 23, 42, 0.6); padding: 1.25rem; border-radius: var(--radius-md); margin-bottom: 2rem; border: 1px solid var(--border-color);">
        <label class="form-label" style="font-size: 0.8rem; color: var(--text-muted);">INCIDENT DESCRIPTION</label>
        <p style="color: var(--text-primary); font-size: 0.95rem;">${c.description}</p>
      </div>

      ${c.media_url ? `
        <div style="background: rgba(15, 23, 42, 0.6); padding: 1.25rem; border-radius: var(--radius-md); margin-bottom: 2rem; border: 1px solid rgba(6, 182, 212, 0.3);">
          <label class="form-label" style="font-size: 0.8rem; color: var(--accent-cyan); display: flex; align-items: center; gap: 0.4rem; margin-bottom: 0.75rem;">
            <span>${c.media_type === 'video' ? '🎬' : '📸'}</span>
            <span>ATTACHED EVIDENCE (${c.media_type === 'video' ? 'VIDEO FOOTAGE' : 'PHOTOGRAPH'})</span>
          </label>
          ${c.media_type === 'video'
            ? `<video src="${c.media_url}" controls style="width: 100%; max-height: 400px; border-radius: var(--radius-sm); background: #000; outline: none;"></video>`
            : `<a href="${c.media_url}" target="_blank" title="Click to view full size">
                <img src="${c.media_url}" alt="Case Evidence" style="max-width: 100%; max-height: 380px; border-radius: var(--radius-sm); border: 1px solid var(--border-color); object-fit: contain; cursor: zoom-in;" />
               </a>`}
        </div>
      ` : ''}

      <h3 style="font-weight: 700; margin-bottom: 1rem; display: flex; align-items: center; gap: 0.5rem;">
        ⏱️ Investigation & Status Timeline
      </h3>
      <div class="timeline">
        ${historyHTML}
      </div>
    </div>
  `;
}

// ==========================================================================
// Citizen Dashboard
// ==========================================================================
async function loadCitizenDashboard() {
  if (!state.token) {
    showLoginPrompt('tab-citizen-content');
    return;
  }
  try {
    const statsRes = await fetch(`${API_BASE}/citizen/statistics`, { headers: { 'Authorization': `Bearer ${state.token}` } });
    const complaintsRes = await fetch(`${API_BASE}/citizen/complaints`, { headers: { 'Authorization': `Bearer ${state.token}` } });
    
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
  
  let rows = complaints.map(c => `
    <tr>
      <td style="font-family: monospace; font-weight: 700; color: var(--accent-cyan);">${c.complaint_id}</td>
      <td><span class="badge badge-${c.authority_type.toLowerCase()}">${c.category}</span></td>
      <td>${c.location}</td>
      <td><span class="badge badge-${c.status.toLowerCase().replace(/\s+/g, '-')}">${c.status}</span></td>
      <td>${new Date(c.created_at).toLocaleDateString()}</td>
      <td>
        <button class="btn-secondary" style="padding: 0.35rem 0.75rem; font-size: 0.8rem;" onclick="trackComplaint('${c.complaint_id}'); switchTab('track');">Track</button>
      </td>
    </tr>
  `).join('');

  if (complaints.length === 0) {
    rows = `<tr><td colspan="6" style="text-align: center; color: var(--text-muted); padding: 2rem;">No complaints filed yet.</td></tr>`;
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
        <div class="stat-info"><div class="stat-value">${stats.resolved_complaints}</div><div class="stat-label">Resolved Issues</div></div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div class="card-title">My Filed Complaints</div>
        <button class="btn-primary" style="padding: 0.5rem 1rem; font-size: 0.85rem;" onclick="switchTab('submit')">+ File New Complaint</button>
      </div>
      <div class="table-responsive">
        <table class="custom-table">
          <thead>
            <tr>
              <th>Case ID</th><th>Category</th><th>Location</th><th>Status</th><th>Submitted</th><th>Action</th>
            </tr>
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
  if (!state.token || !state.currentUser || (state.currentUser.role !== 'Police' && state.currentUser.role !== 'Admin')) {
    showRoleForbiddenPrompt('tab-police-content', 'Police Official');
    return;
  }
  try {
    const statsRes = await fetch(`${API_BASE}/police/statistics`, { headers: { 'Authorization': `Bearer ${state.token}` } });
    const casesRes = await fetch(`${API_BASE}/police/cases`, { headers: { 'Authorization': `Bearer ${state.token}` } });

    if (statsRes.ok && casesRes.ok) {
      const stats = await statsRes.json();
      const cases = await casesRes.json();
      renderPolicePortal(stats, cases);
    }
  } catch (err) {
    showToast('Failed to load police dashboard', 'error');
  }
}

function renderPolicePortal(stats, cases) {
  const container = document.getElementById('tab-police-content');
  let rows = cases.map(c => `
    <tr>
      <td style="font-family: monospace; font-weight: 700; color: #60a5fa;">${c.complaint_id}</td>
      <td><strong>${c.category}</strong></td>
      <td>${c.location}</td>
      <td><span class="badge badge-${c.status.toLowerCase().replace(/\s+/g, '-')}">${c.status}</span></td>
      <td>${c.identity_disclosed ? '🔓 Disclosed' : '🔒 Protected Anonymous'}</td>
      <td>
        <button class="btn-primary" style="padding: 0.35rem 0.75rem; font-size: 0.8rem;" onclick="openCaseManageModal('${c.complaint_id}', 'police')">Manage Case</button>
      </td>
    </tr>
  `).join('');

  if (cases.length === 0) {
    rows = `<tr><td colspan="6" style="text-align: center; color: var(--text-muted); padding: 2rem;">No police cases assigned.</td></tr>`;
  }

  container.innerHTML = `
    <div class="stats-grid">
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(59, 130, 246, 0.2); color: var(--accent-blue);">🚨</div>
        <div class="stat-info"><div class="stat-value">${stats.total_cases}</div><div class="stat-label">Total Assigned</div></div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(244, 63, 94, 0.2); color: var(--accent-rose);">⚡</div>
        <div class="stat-info"><div class="stat-value">${stats.new_cases}</div><div class="stat-label">New Cases</div></div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(245, 158, 11, 0.2); color: var(--accent-amber);">🔍</div>
        <div class="stat-info"><div class="stat-value">${stats.under_investigation}</div><div class="stat-label">Under Investigation</div></div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(16, 185, 129, 0.2); color: var(--accent-emerald);">🎯</div>
        <div class="stat-info"><div class="stat-value">${stats.resolved_cases}</div><div class="stat-label">Resolved</div></div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div class="card-title">Assigned Law & Order Cases</div>
        <span style="font-size: 0.85rem; color: var(--text-muted);">🔒 Citizen Identity Protected by Zero-Knowledge Encryption</span>
      </div>
      <div class="table-responsive">
        <table class="custom-table">
          <thead>
            <tr>
              <th>Case ID</th><th>Category</th><th>Location</th><th>Status</th><th>Identity Privacy</th><th>Action</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
    </div>
  `;
}

// ==========================================================================
// Panchayat Dashboard
// ==========================================================================
async function loadPanchayatDashboard() {
  if (!state.token || !state.currentUser || (state.currentUser.role !== 'Panchayat' && state.currentUser.role !== 'Admin')) {
    showRoleForbiddenPrompt('tab-panchayat-content', 'Panchayat Official');
    return;
  }
  try {
    const statsRes = await fetch(`${API_BASE}/panchayat/statistics`, { headers: { 'Authorization': `Bearer ${state.token}` } });
    const complaintsRes = await fetch(`${API_BASE}/panchayat/complaints`, { headers: { 'Authorization': `Bearer ${state.token}` } });

    if (statsRes.ok && complaintsRes.ok) {
      const stats = await statsRes.json();
      const complaints = await complaintsRes.json();
      renderPanchayatPortal(stats, complaints);
    }
  } catch (err) {
    showToast('Failed to load panchayat dashboard', 'error');
  }
}

function renderPanchayatPortal(stats, complaints) {
  const container = document.getElementById('tab-panchayat-content');
  let rows = complaints.map(c => `
    <tr>
      <td style="font-family: monospace; font-weight: 700; color: #34d399;">${c.complaint_id}</td>
      <td><strong>${c.category}</strong></td>
      <td>${c.location}</td>
      <td><span class="badge badge-${c.status.toLowerCase().replace(/\s+/g, '-')}">${c.status}</span></td>
      <td>${c.identity_disclosed ? '🔓 Disclosed' : '🔒 Protected Anonymous'}</td>
      <td>
        <button class="btn-primary" style="padding: 0.35rem 0.75rem; font-size: 0.8rem;" onclick="openCaseManageModal('${c.complaint_id}', 'panchayat')">Resolve Issue</button>
      </td>
    </tr>
  `).join('');

  if (complaints.length === 0) {
    rows = `<tr><td colspan="6" style="text-align: center; color: var(--text-muted); padding: 2rem;">No civic complaints assigned.</td></tr>`;
  }

  container.innerHTML = `
    <div class="stats-grid">
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(16, 185, 129, 0.2); color: var(--accent-emerald);">🏙️</div>
        <div class="stat-info"><div class="stat-value">${stats.total_complaints}</div><div class="stat-label">Total Grievances</div></div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(59, 130, 246, 0.2); color: var(--accent-blue);">📥</div>
        <div class="stat-info"><div class="stat-value">${stats.submitted}</div><div class="stat-label">Submitted</div></div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(6, 182, 212, 0.2); color: var(--accent-cyan);">⚙️</div>
        <div class="stat-info"><div class="stat-value">${stats.in_progress}</div><div class="stat-label">In Progress</div></div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(16, 185, 129, 0.2); color: var(--accent-emerald);">🎉</div>
        <div class="stat-info"><div class="stat-value">${stats.resolved}</div><div class="stat-label">Resolved</div></div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div class="card-title">Grama Panchayat Civic Issues</div>
        <span style="font-size: 0.85rem; color: var(--text-muted);">Street Light • Garbage • Water Supply • Road • Drainage</span>
      </div>
      <div class="table-responsive">
        <table class="custom-table">
          <thead>
            <tr>
              <th>Case ID</th><th>Category</th><th>Location</th><th>Status</th><th>Identity</th><th>Action</th>
            </tr>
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
    const statsRes = await fetch(`${API_BASE}/audit/stats`, { headers: { 'Authorization': `Bearer ${state.token}` } });
    const logsRes = await fetch(`${API_BASE}/audit?limit=25`, { headers: { 'Authorization': `Bearer ${state.token}` } });
    const authRes = await fetch(`${API_BASE}/ai/authorities`);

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
      <td style="font-size: 0.8rem; color: var(--text-muted);">${new Date(l.timestamp).toLocaleTimeString()}</td>
      <td style="font-family: monospace; font-weight: 700; color: var(--accent-cyan);">${l.complaint_case_id || 'System'}</td>
      <td><strong>${l.action}</strong></td>
      <td>${l.user_role} (${l.performed_by_name})</td>
      <td style="font-size: 0.85rem; color: var(--text-secondary);">${l.details || ''}</td>
    </tr>
  `).join('');

  let authCards = authorities.map(a => `
    <div style="background: rgba(15, 23, 42, 0.6); border: 1px solid var(--border-color); padding: 1rem; border-radius: var(--radius-md);">
      <div style="display: flex; justify-content: space-between; margin-bottom: 0.25rem;">
        <strong>${a.name}</strong>
        <span class="badge badge-${a.authority_type.toLowerCase()}">${a.authority_type}</span>
      </div>
      <div style="font-size: 0.82rem; color: var(--text-muted);">${a.location}</div>
      <div style="font-size: 0.82rem; color: var(--accent-cyan); margin-top: 0.35rem;">📞 ${a.contact}</div>
    </div>
  `).join('');

  container.innerHTML = `
    <div class="stats-grid">
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(168, 85, 247, 0.2); color: var(--accent-purple);">📜</div>
        <div class="stat-info"><div class="stat-value">${stats.total_events}</div><div class="stat-label">Audit Logs Recorded</div></div>
      </div>
      <div class="stat-card">
        <div class="stat-icon" style="background: rgba(6, 182, 212, 0.2); color: var(--accent-cyan);">🏢</div>
        <div class="stat-info"><div class="stat-value">${authorities.length}</div><div class="stat-label">Active Authorities</div></div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div class="card-title">Immutable Audit Trail (System Log)</div>
        <span style="font-size: 0.85rem; color: var(--text-muted);">Real-time Activity Stream</span>
      </div>
      <div class="table-responsive">
        <table class="custom-table">
          <thead>
            <tr>
              <th>Time</th><th>Case ID</th><th>Action</th><th>Actor</th><th>Details</th>
            </tr>
          </thead>
          <tbody>${auditRows}</tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <div class="card-title">Registered Public Authorities</div>
      </div>
      <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 1rem;">
        ${authCards}
      </div>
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
  } catch (e) {
    console.warn('Notification count check failed:', e);
  }
}

async function loadNotifications() {
  if (!state.token) {
    showLoginPrompt('tab-notifications-content');
    return;
  }
  try {
    const res = await fetch(`${API_BASE}/notifications`, {
      headers: { 'Authorization': `Bearer ${state.token}` }
    });
    if (res.ok) {
      const notifs = await res.json();
      renderNotifications(notifs);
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
        <div style="font-size: 0.8rem; color: var(--text-muted); margin-bottom: 0.25rem;">${new Date(n.created_at).toLocaleString()}</div>
        <div style="font-size: 0.95rem; font-weight: ${n.is_read ? '400' : '600'};">${n.message}</div>
      </div>
      <div style="display: flex; gap: 0.5rem;">
        ${n.complaint_case_id ? `<button class="btn-secondary" style="padding: 0.35rem 0.75rem; font-size: 0.8rem;" onclick="trackComplaint('${n.complaint_case_id}'); switchTab('track');">View</button>` : ''}
        ${!n.is_read ? `<button class="btn-primary" style="padding: 0.35rem 0.75rem; font-size: 0.8rem;" onclick="markNotificationRead(${n.id})">Mark Read</button>` : ''}
      </div>
    </div>
  `).join('');

  if (notifs.length === 0) {
    items = '<p style="text-align: center; color: var(--text-muted); padding: 2rem;">No notifications yet.</p>';
  }

  container.innerHTML = `
    <div class="card">
      <div class="card-header">
        <div class="card-title">In-App Notification Alerts</div>
        <button class="btn-secondary" style="padding: 0.4rem 0.85rem; font-size: 0.8rem;" onclick="markAllNotificationsRead()">Mark All Read</button>
      </div>
      <div>${items}</div>
    </div>
  `;
}

async function markNotificationRead(id) {
  try {
    await fetch(`${API_BASE}/notifications/${id}/read`, {
      method: 'PUT',
      headers: { 'Authorization': `Bearer ${state.token}` }
    });
    loadNotifications();
    fetchUnreadNotificationsCount();
  } catch (e) {}
}

async function markAllNotificationsRead() {
  try {
    await fetch(`${API_BASE}/notifications/mark-all-read`, {
      method: 'PUT',
      headers: { 'Authorization': `Bearer ${state.token}` }
    });
    loadNotifications();
    fetchUnreadNotificationsCount();
  } catch (e) {}
}

// ==========================================================================
// Case Management Modal (Police & Panchayat)
// ==========================================================================
async function openCaseManageModal(caseId, type) {
  const endpoint = type === 'police' ? `${API_BASE}/police/cases/${caseId}` : `${API_BASE}/panchayat/complaints/${caseId}`;
  try {
    const res = await fetch(endpoint, {
      headers: { 'Authorization': `Bearer ${state.token}` }
    });
    if (!res.ok) return;
    const c = await res.json();

    const allowedStatuses = type === 'police' 
      ? ['Case Generated', 'Acknowledged', 'Investigation in Progress', 'Resolved', 'Closed']
      : ['Submitted', 'Acknowledged', 'In Progress', 'Resolved'];

    const statusOptions = allowedStatuses.map(s => `
      <option value="${s}" ${s === c.status ? 'selected' : ''}>${s}</option>
    `).join('');

    const modal = document.getElementById('manage-modal');
    const body = document.getElementById('manage-modal-body');

    body.innerHTML = `
      <div class="card-header" style="margin-top: 0; padding-top: 0;">
        <div>
          <div style="font-size: 0.8rem; color: var(--text-muted);">MANAGE CASE</div>
          <div class="card-title" style="color: var(--accent-cyan); font-family: monospace;">${c.complaint_id}</div>
        </div>
        <span class="badge badge-${c.status.toLowerCase().replace(/\s+/g, '-')}">${c.status}</span>
      </div>

      <div style="background: rgba(15, 23, 42, 0.6); padding: 1rem; border-radius: var(--radius-md); margin-bottom: 1.5rem; border: 1px solid var(--border-color);">
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem; margin-bottom: 0.75rem;">
          <div><small style="color: var(--text-muted);">Category:</small> <strong>${c.category}</strong></div>
          <div><small style="color: var(--text-muted);">Location:</small> <strong>${c.location_name || c.location}</strong></div>
        </div>
        <div style="margin-bottom: 0.75rem;"><small style="color: var(--text-muted);">Citizen Identity:</small> <strong>${c.citizen_name}</strong></div>
        <div style="margin-bottom: 0.75rem;"><small style="color: var(--text-muted);">Incident Description:</small><br/>${c.description}</div>
        ${c.media_url ? `
          <div style="margin-top: 0.75rem; padding-top: 0.75rem; border-top: 1px solid var(--border-color);">
            <small style="color: var(--accent-cyan); font-weight: 600;">Attached Evidence (${c.media_type === 'video' ? 'Video' : 'Photo'}):</small><br/>
            ${c.media_type === 'video'
              ? `<video src="${c.media_url}" controls style="width: 100%; max-height: 220px; border-radius: 6px; margin-top: 0.35rem; background: #000;"></video>`
              : `<a href="${c.media_url}" target="_blank" title="Click to view full photo"><img src="${c.media_url}" style="max-width: 100%; max-height: 200px; border-radius: 6px; margin-top: 0.35rem; border: 1px solid var(--border-color); object-fit: contain;" /></a>`}
          </div>
        ` : ''}
      </div>

      <form id="update-status-form" onsubmit="submitStatusUpdate(event, '${c.complaint_id}', '${type}')">
        <div class="form-group">
          <label class="form-label">Update Case Status</label>
          <select id="modal-status-select" class="form-control">
            ${statusOptions}
          </select>
        </div>
        <div class="form-group">
          <label class="form-label">Official Investigation / Resolution Remarks</label>
          <textarea id="modal-remarks-input" class="form-control" placeholder="Enter progress notes or resolution details..."></textarea>
        </div>
        <div style="display: flex; justify-content: flex-end; gap: 0.75rem;">
          <button type="button" class="btn-secondary" onclick="closeModal('manage-modal')">Cancel</button>
          <button type="submit" class="btn-primary">Save Updates</button>
        </div>
      </form>
    `;
    modal.classList.add('active');
  } catch (err) {
    showToast('Failed to open case', 'error');
  }
}

async function submitStatusUpdate(e, caseId, type) {
  e.preventDefault();
  const status = document.getElementById('modal-status-select').value;
  const remarks = document.getElementById('modal-remarks-input').value;
  const endpoint = type === 'police' 
    ? `${API_BASE}/police/cases/${caseId}/status` 
    : `${API_BASE}/panchayat/complaints/${caseId}/status`;

  try {
    const res = await fetch(endpoint, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${state.token}`
      },
      body: JSON.stringify({ status, remarks })
    });
    if (res.ok) {
      closeModal('manage-modal');
      showToast(`Case ${caseId} updated to ${status}`);
      if (type === 'police') loadPoliceDashboard();
      else loadPanchayatDashboard();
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

function openAuthModal() {
  document.getElementById('auth-modal').classList.add('active');
}

function showLoginPrompt(containerId) {
  const c = document.getElementById(containerId);
  c.innerHTML = `
    <div class="card" style="text-align: center; padding: 3rem 1.5rem;">
      <div style="font-size: 2.5rem; margin-bottom: 1rem;">🔐</div>
      <h2>Authentication Required</h2>
      <p style="color: var(--text-secondary); margin: 0.5rem auto 1.5rem; max-width: 450px;">
        Please log in to your account or click one of the quick demo accounts above.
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
        This portal is restricted to <strong>${requiredRole}</strong> accounts.
        Use the Quick Demo Bar above to switch roles.
      </p>
    </div>
  `;
}

function showToast(msg, type = 'info') {
  const toast = document.createElement('div');
  toast.style.position = 'fixed';
  toast.style.bottom = '24px';
  toast.style.right = '24px';
  toast.style.padding = '0.75rem 1.5rem';
  toast.style.borderRadius = 'var(--radius-md)';
  toast.style.background = type === 'error' ? 'var(--accent-rose)' : 'var(--accent-indigo)';
  toast.style.color = '#fff';
  toast.style.fontWeight = '600';
  toast.style.fontSize = '0.9rem';
  toast.style.zIndex = '9999';
  toast.style.boxShadow = 'var(--shadow-md)';
  toast.textContent = msg;
  document.body.appendChild(toast);
  setTimeout(() => toast.remove(), 3500);
}
