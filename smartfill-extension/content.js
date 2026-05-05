// SmartFill Content Script — runs on every page

(function () {
  'use strict';

  // ──────────────────────────────────────────────
  // FIELD MAPPING: keywords → profile key
  // ──────────────────────────────────────────────
  const FIELD_MAP = [
    // Name
    { keys: ['fullname', 'full_name', 'full-name', 'yourname', 'applicantname', 'candidatename'], field: 'fullName' },
    { keys: ['firstname', 'first_name', 'fname', 'given_name', 'givenname'], field: 'firstName' },
    { keys: ['lastname', 'last_name', 'lname', 'surname', 'family_name'], field: 'lastName' },

    // Contact
    { keys: ['email', 'emailid', 'email_id', 'emailaddress', 'e-mail', 'mail'], field: 'email' },
    { keys: ['phone', 'mobile', 'mobileno', 'phoneno', 'phone_number', 'contact', 'contactno', 'cellphone', 'cell', 'tel', 'telephone'], field: 'phone' },
    { keys: ['whatsapp', 'whatsappno'], field: 'phone' },

    // Address
    { keys: ['address', 'addr', 'streetaddress', 'street', 'address1', 'address_line1'], field: 'address' },
    { keys: ['city', 'town', 'district'], field: 'city' },
    { keys: ['state', 'province', 'region'], field: 'state' },
    { keys: ['pincode', 'pin_code', 'postalcode', 'postal_code', 'zip', 'zipcode', 'postcode'], field: 'pincode' },
    { keys: ['country'], field: 'country' },

    // Education
    { keys: ['college', 'collegename', 'college_name', 'university', 'universityname', 'institution', 'institute', 'school', 'schoolname'], field: 'college' },
    { keys: ['course', 'degree', 'program', 'programme', 'branch', 'department'], field: 'course' },
    { keys: ['year', 'studyyear', 'study_year', 'currentyear', 'semester', 'sem', 'class', 'grade', 'yearofstudy'], field: 'studyYear' },
    { keys: ['rollno', 'roll_no', 'rollnumber', 'roll_number', 'enrollmentno', 'enrollment_no', 'regno', 'registrationno'], field: 'rollNo' },

    // Personal
    { keys: ['dob', 'date_of_birth', 'dateofbirth', 'birthdate', 'birth_date', 'birthday'], field: 'dob' },
    { keys: ['gender', 'sex'], field: 'gender' },
    { keys: ['fathername', 'father_name', 'fathers_name', 'parentname'], field: 'fatherName' },
    { keys: ['mothername', 'mother_name', 'mothers_name'], field: 'motherName' },
    { keys: ['aadhar', 'aadhaar', 'aadharno', 'uidai', 'aadhaarnumber'], field: 'aadhar' },
    { keys: ['nationality'], field: 'nationality' },
    { keys: ['occupation', 'profession', 'job'], field: 'occupation' },
  ];

  // ──────────────────────────────────────────────
  // NORMALIZE a string to lowercase alphanumeric
  // ──────────────────────────────────────────────
  function normalize(str) {
    return (str || '').toLowerCase().replace(/[^a-z0-9]/g, '');
  }

  // ──────────────────────────────────────────────
  // DETECT which profile field an input maps to
  // ──────────────────────────────────────────────
  function detectField(input) {
    const attrs = [
      input.name,
      input.id,
      input.placeholder,
      input.getAttribute('aria-label'),
      input.getAttribute('data-label'),
      input.getAttribute('autocomplete'),
    ].map(normalize).join(' ');

    // Also check associated <label>
    let labelText = '';
    if (input.id) {
      const label = document.querySelector(`label[for="${input.id}"]`);
      if (label) labelText = normalize(label.innerText || label.textContent);
    }
    const combined = attrs + ' ' + labelText;

    for (const mapping of FIELD_MAP) {
      for (const key of mapping.keys) {
        if (combined.includes(key)) return mapping.field;
      }
    }
    return null;
  }

  // ──────────────────────────────────────────────
  // FILL a single input with a value
  // ──────────────────────────────────────────────
  function fillInput(input, value) {
    if (!value) return false;

    const tag = input.tagName.toLowerCase();

    if (tag === 'select') {
      const options = Array.from(input.options);
      const match = options.find(o =>
        normalize(o.value).includes(normalize(value)) ||
        normalize(o.text).includes(normalize(value))
      );
      if (match) {
        input.value = match.value;
        input.dispatchEvent(new Event('change', { bubbles: true }));
        return true;
      }
      return false;
    }

    if (input.type === 'radio') return false; // skip radio
    if (input.type === 'checkbox') return false; // skip checkbox
    if (input.type === 'file') return false;
    if (input.type === 'submit' || input.type === 'button' || input.type === 'reset') return false;

    // Native value setter for React-controlled inputs
    const nativeInputValueSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')?.set;
    const nativeTextareaSetter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value')?.set;

    if (tag === 'textarea') {
      if (nativeTextareaSetter) nativeTextareaSetter.call(input, value);
      else input.value = value;
    } else {
      if (nativeInputValueSetter) nativeInputValueSetter.call(input, value);
      else input.value = value;
    }

    input.dispatchEvent(new Event('input', { bubbles: true }));
    input.dispatchEvent(new Event('change', { bubbles: true }));
    input.dispatchEvent(new KeyboardEvent('keyup', { bubbles: true }));
    return true;
  }

  // ──────────────────────────────────────────────
  // RESOLVE profile value for a field key
  // ──────────────────────────────────────────────
  function resolveValue(profile, fieldKey) {
    switch (fieldKey) {
      case 'firstName': return profile.fullName ? profile.fullName.split(' ')[0] : profile.firstName || '';
      case 'lastName': return profile.fullName ? profile.fullName.split(' ').slice(1).join(' ') : profile.lastName || '';
      default: return profile[fieldKey] || '';
    }
  }

  // ──────────────────────────────────────────────
  // MAIN FILL FUNCTION
  // ──────────────────────────────────────────────
  function fillAllForms(profile) {
    if (!profile) return 0;

    const inputs = document.querySelectorAll('input, textarea, select');
    let filled = 0;

    inputs.forEach(input => {
      if (input.disabled || input.readOnly) return;
      if (['hidden', 'password', 'submit', 'button', 'reset', 'file'].includes(input.type)) return;

      const fieldKey = detectField(input);
      if (!fieldKey) return;

      const value = resolveValue(profile, fieldKey);
      if (fillInput(input, value)) filled++;
    });

    return filled;
  }

  // ──────────────────────────────────────────────
  // SHOW TOAST NOTIFICATION
  // ──────────────────────────────────────────────
  function showToast(message, type = 'success') {
    // Remove existing toast
    const existing = document.getElementById('smartfill-toast');
    if (existing) existing.remove();

    const toast = document.createElement('div');
    toast.id = 'smartfill-toast';
    toast.style.cssText = `
      position: fixed;
      bottom: 24px;
      right: 24px;
      z-index: 2147483647;
      background: ${type === 'success' ? '#1a1a2e' : '#2e1a1a'};
      color: #fff;
      padding: 14px 20px;
      border-radius: 12px;
      font-family: 'Segoe UI', sans-serif;
      font-size: 14px;
      font-weight: 500;
      box-shadow: 0 8px 32px rgba(0,0,0,0.35);
      border-left: 4px solid ${type === 'success' ? '#00d4aa' : '#ff6b6b'};
      display: flex;
      align-items: center;
      gap: 10px;
      animation: smartfill-slide-in 0.4s cubic-bezier(0.16,1,0.3,1);
      max-width: 320px;
    `;

    const icon = type === 'success' ? '✦' : '⚠';
    toast.innerHTML = `
      <style>
        @keyframes smartfill-slide-in {
          from { transform: translateX(120%); opacity: 0; }
          to   { transform: translateX(0);   opacity: 1; }
        }
        @keyframes smartfill-slide-out {
          from { transform: translateX(0);   opacity: 1; }
          to   { transform: translateX(120%); opacity: 0; }
        }
      </style>
      <span style="font-size:18px;color:${type === 'success' ? '#00d4aa' : '#ff6b6b'}">${icon}</span>
      <span>${message}</span>
    `;

    document.body.appendChild(toast);

    setTimeout(() => {
      toast.style.animation = 'smartfill-slide-out 0.4s cubic-bezier(0.16,1,0.3,1) forwards';
      setTimeout(() => toast.remove(), 400);
    }, 3500);
  }

  // ──────────────────────────────────────────────
  // AUTO-FILL on page load
  // ──────────────────────────────────────────────
  chrome.storage.local.get('smartfill_profile', (result) => {
    const profile = result.smartfill_profile;
    if (!profile || !profile.autoFill) return;

    // Wait for forms to render
    setTimeout(() => {
      const count = fillAllForms(profile);
      if (count > 0) {
        showToast(`SmartFill filled ${count} field${count > 1 ? 's' : ''} automatically ✦`);
      }
    }, 800);
  });

  // ──────────────────────────────────────────────
  // LISTEN for manual trigger from popup
  // ──────────────────────────────────────────────
  window.addEventListener('message', (event) => {
    if (event.data && event.data.type === 'SMARTFILL_TRIGGER') {
      const count = fillAllForms(event.data.profile);
      if (count > 0) {
        showToast(`SmartFill filled ${count} field${count > 1 ? 's' : ''} ✦`);
      } else {
        showToast('No fillable fields found on this page.', 'warn');
      }
    }
  });

})();
