// SmartFill Popup Script

const FIELDS = [
  'fullName','dob','gender','fatherName','motherName',
  'nationality','aadhar','email','phone','address','city',
  'state','pincode','country','college','course','studyYear',
  'rollNo','occupation'
];

// ── Helpers ──────────────────────────────────────
function $(id) { return document.getElementById(id); }

function showToast(msg) {
  const t = $('popup-toast');
  t.textContent = msg;
  t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), 2200);
}

function getFormValues() {
  const profile = {};
  FIELDS.forEach(f => {
    const el = $(f);
    if (el) profile[f] = el.value.trim();
  });
  profile.autoFill = $('toggle-autofill')?.checked || false;
  return profile;
}

function setFormValues(profile) {
  if (!profile) return;
  FIELDS.forEach(f => {
    const el = $(f);
    if (el && profile[f] !== undefined) el.value = profile[f];
  });
  const toggle = $('toggle-autofill');
  if (toggle) toggle.checked = !!profile.autoFill;
}

function updateSummary(profile) {
  function set(id, val) {
    const el = $(id);
    if (!el) return;
    if (val) {
      el.textContent = val;
      el.classList.remove('empty');
    } else {
      el.textContent = '—';
      el.classList.add('empty');
    }
  }
  set('s-name',    profile?.fullName);
  set('s-email',   profile?.email);
  set('s-phone',   profile?.phone);
  set('s-city',    profile?.city);
  set('s-college', profile?.college);
  set('s-year',    profile?.studyYear);
}

// ── Load saved profile on open ────────────────────
chrome.storage.local.get('smartfill_profile', (result) => {
  const profile = result.smartfill_profile;
  if (profile) {
    setFormValues(profile);
    updateSummary(profile);
  }
});

// ── TABS ──────────────────────────────────────────
document.querySelectorAll('.tab').forEach(tab => {
  tab.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
    tab.classList.add('active');
    $('panel-' + tab.dataset.tab).classList.add('active');

    // Refresh summary when switching to dashboard
    if (tab.dataset.tab === 'status') {
      chrome.storage.local.get('smartfill_profile', (r) => updateSummary(r.smartfill_profile));
    }
  });
});

// ── SAVE ──────────────────────────────────────────
$('btn-save')?.addEventListener('click', () => {
  const profile = getFormValues();
  chrome.storage.local.set({ smartfill_profile: profile }, () => {
    showToast('✦ Profile saved!');
    updateSummary(profile);
  });
});

// ── CLEAR ─────────────────────────────────────────
$('btn-clear')?.addEventListener('click', () => {
  FIELDS.forEach(f => {
    const el = $(f);
    if (el) el.value = '';
  });
  showToast('Fields cleared');
});

// ── FILL NOW ──────────────────────────────────────
$('btn-fill-now')?.addEventListener('click', () => {
  chrome.storage.local.get('smartfill_profile', (result) => {
    const profile = result.smartfill_profile;
    if (!profile || !profile.fullName) {
      showToast('⚠ Save your profile first!');
      return;
    }
    chrome.runtime.sendMessage({ type: 'FILL_FORMS', profile }, () => {
      showToast('⚡ Filling form…');
    });
  });
});

// ── AUTOFILL TOGGLE ───────────────────────────────
$('toggle-autofill')?.addEventListener('change', () => {
  chrome.storage.local.get('smartfill_profile', (result) => {
    const profile = result.smartfill_profile || {};
    profile.autoFill = $('toggle-autofill').checked;
    chrome.storage.local.set({ smartfill_profile: profile }, () => {
      showToast(profile.autoFill ? 'Auto-fill ON' : 'Auto-fill OFF');
    });
  });
});

// ── EXPORT JSON ───────────────────────────────────
$('btn-export')?.addEventListener('click', () => {
  chrome.storage.local.get('smartfill_profile', (result) => {
    const data = JSON.stringify(result.smartfill_profile || {}, null, 2);
    const blob = new Blob([data], { type: 'application/json' });
    const url  = URL.createObjectURL(blob);
    const a    = document.createElement('a');
    a.href     = url;
    a.download = 'smartfill-profile.json';
    a.click();
    URL.revokeObjectURL(url);
    showToast('Profile exported!');
  });
});

// ── DELETE ALL ────────────────────────────────────
$('btn-delete')?.addEventListener('click', () => {
  if (!confirm('Delete all saved profile data?')) return;
  chrome.storage.local.remove('smartfill_profile', () => {
    FIELDS.forEach(f => { const el = $(f); if (el) el.value = ''; });
    $('toggle-autofill').checked = false;
    updateSummary(null);
    showToast('Data deleted');
  });
});
