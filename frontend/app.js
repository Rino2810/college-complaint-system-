// --- State Management ---
const AppState = {
  token: localStorage.getItem("token") || null,
  currentUser: JSON.parse(localStorage.getItem("currentUser") || "null"),
  complaints: [],
  categories: [],
  staffMembers: [],
  activeTabFilter: "all",
  activeComplaint: null,
  selectedFile: null,
  searchDebounceTimer: null
};

// --- Demo Credentials ---
const DEMO_ACCOUNTS = {
  student: { email: "alex.student@campus.edu", password: "password123" },
  staff_it: { email: "dr.vance@campus.edu", password: "password123" },
  staff_infra: { email: "sarah.j@campus.edu", password: "password123" },
  admin: { email: "admin@campus.edu", password: "password123" }
};

// --- Lifecycle Steps Order ---
const LIFECYCLE_STEPS = ["Submitted", "Under Review", "Assigned", "In Progress", "Resolved", "Closed"];

// --- Initialization ---
document.addEventListener("DOMContentLoaded", async () => {
  await fetchCategories();
  
  if (AppState.token && AppState.currentUser) {
    // Validate session
    try {
      const user = await apiCall("/api/auth/me");
      AppState.currentUser = user;
      localStorage.setItem("currentUser", JSON.stringify(user));
      renderApp();
    } catch (err) {
      logout();
    }
  } else {
    // Auto-login as student demo by default for smooth initial experience
    await switchDemoUser("student");
  }
});

// --- API Helper ---
async function apiCall(endpoint, options = {}) {
  const headers = options.headers || {};
  if (AppState.token) {
    headers["Authorization"] = `Bearer ${AppState.token}`;
  }
  if (!options.isFormData && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  const response = await fetch(endpoint, {
    ...options,
    headers
  });

  if (!response.ok) {
    let errorDetail = "An unexpected error occurred.";
    try {
      const data = await response.json();
      errorDetail = data.detail || data.message || errorDetail;
    } catch (e) {}
    throw new Error(errorDetail);
  }

  try {
    return await response.json();
  } catch (e) {
    return null;
  }
}

// --- Data Fetchers ---
async function fetchCategories() {
  try {
    const data = await apiCall("/api/categories");
    AppState.categories = data;
    populateCategoryDropdowns();
  } catch (err) {
    console.error("Failed to load categories:", err);
  }
}

async function fetchStaffMembers() {
  if (AppState.currentUser && (AppState.currentUser.role === "admin" || AppState.currentUser.role === "staff")) {
    try {
      const staff = await apiCall("/api/admin/staff");
      AppState.staffMembers = staff;
    } catch (err) {
      console.error("Failed to load staff:", err);
    }
  }
}

async function fetchComplaints() {
  showLoading(true);
  try {
    let url = "/api/complaints/my";
    if (AppState.currentUser && AppState.currentUser.role === "admin") {
      url = "/api/admin/complaints";
    }
    const data = await apiCall(url);
    AppState.complaints = data;
    renderComplaints();
    await updateStats();
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    showLoading(false);
  }
}

async function updateStats() {
  if (!AppState.currentUser) return;

  if (AppState.currentUser.role === "admin" || AppState.currentUser.role === "staff") {
    try {
      const stats = await apiCall("/api/admin/stats");
      document.getElementById("stat-total").textContent = stats.total_complaints;
      document.getElementById("stat-pending").textContent = stats.submitted_count + stats.under_review_count;
      document.getElementById("stat-in-progress").textContent = stats.in_progress_count;
      document.getElementById("stat-resolved").textContent = stats.resolved_count + stats.closed_count;

      if (AppState.currentUser.role === "admin") {
        renderAdminAnalytics(stats);
      }
    } catch (err) {
      console.error("Failed to load stats:", err);
    }
  } else {
    // Compute client-side for student
    const total = AppState.complaints.length;
    const pending = AppState.complaints.filter(c => c.status === "Submitted" || c.status === "Under Review").length;
    const inProgress = AppState.complaints.filter(c => c.status === "In Progress" || c.status === "Assigned").length;
    const resolved = AppState.complaints.filter(c => c.status === "Resolved" || c.status === "Closed").length;

    document.getElementById("stat-total").textContent = total;
    document.getElementById("stat-pending").textContent = pending;
    document.getElementById("stat-in-progress").textContent = inProgress;
    document.getElementById("stat-resolved").textContent = resolved;
  }
}

function renderAdminAnalytics(stats) {
  const panel = document.getElementById("admin-analytics-panel");
  panel.classList.remove("hidden");

  // Render category bars
  const catContainer = document.getElementById("category-bars-container");
  catContainer.innerHTML = "";
  const maxCount = Math.max(...stats.categories_breakdown.map(c => c.count), 1);

  stats.categories_breakdown.forEach(cat => {
    const percent = Math.round((cat.count / maxCount) * 100);
    const item = document.createElement("div");
    item.className = "cat-bar-item";
    item.innerHTML = `
      <div class="cat-bar-header">
        <span>${cat.name}</span>
        <span class="text-muted">${cat.count} ticket${cat.count !== 1 ? 's' : ''}</span>
      </div>
      <div class="cat-bar-track">
        <div class="cat-bar-fill" style="width: ${percent}%;"></div>
      </div>
    `;
    catContainer.appendChild(item);
  });

  // Render recent activity
  const actContainer = document.getElementById("activity-stream-container");
  actContainer.innerHTML = "";
  if (!stats.recent_activity || stats.recent_activity.length === 0) {
    actContainer.innerHTML = `<p class="text-muted text-xs">No recent comments yet.</p>`;
    return;
  }

  stats.recent_activity.forEach(act => {
    const item = document.createElement("div");
    item.className = "activity-item";
    const initial = (act.user_name || "U").charAt(0).toUpperCase();
    item.innerHTML = `
      <div class="activity-avatar">${initial}</div>
      <div class="activity-body">
        <div class="activity-title">${escapeHtml(act.complaint_title || 'Ticket')}</div>
        <div class="activity-text"><b>${escapeHtml(act.user_name)}:</b> ${escapeHtml(act.comment_text)}</div>
        <div class="activity-time">${formatDate(act.created_at)}</div>
      </div>
    `;
    actContainer.appendChild(item);
  });
}

// --- Render Main View ---
function renderApp() {
  const guestView = document.getElementById("guest-hero-view");
  const dashView = document.getElementById("dashboard-view");
  const navUser = document.getElementById("nav-user-section");
  const adminPanel = document.getElementById("admin-analytics-panel");
  const btnCreate = document.getElementById("btn-create-complaint");

  if (!AppState.currentUser) {
    guestView.classList.remove("hidden");
    dashView.classList.add("hidden");
    adminPanel.classList.add("hidden");
    navUser.innerHTML = `
      <button class="btn btn-primary btn-sm" onclick="openAuthModal('login')">Sign In</button>
      <button class="btn btn-secondary btn-sm" onclick="openAuthModal('register')">Register</button>
    `;
    return;
  }

  guestView.classList.add("hidden");
  dashView.classList.remove("hidden");

  // User details
  const user = AppState.currentUser;
  document.getElementById("greeting-text").textContent = `Welcome, ${user.name.split(' ')[0]}`;
  const rolePill = document.getElementById("role-pill");
  rolePill.textContent = user.role === "staff" && user.department ? `${user.role} (${user.department})` : user.role;

  // Subtitle
  const subtitle = document.getElementById("portal-subtitle");
  if (user.role === "admin") {
    subtitle.textContent = "Administrative Control Center: Review, assign, and manage campus grievances.";
  } else if (user.role === "staff") {
    subtitle.textContent = `Department Queue (${user.department || 'General'}): Resolve and update student complaints.`;
  } else {
    subtitle.textContent = "Student Dashboard: File issues, track repairs, and communicate with campus staff.";
  }

  // Create complaint button visible for students & admins
  if (user.role === "staff") {
    btnCreate.classList.add("hidden");
  } else {
    btnCreate.classList.remove("hidden");
  }

  // Hide admin panel if not admin
  if (user.role !== "admin") {
    adminPanel.classList.add("hidden");
  }

  // Top Nav User badge
  const initial = user.name.charAt(0).toUpperCase();
  navUser.innerHTML = `
    <div class="user-profile-badge">
      <div class="user-avatar">${initial}</div>
      <div class="user-name-role">
        <span class="user-nav-name">${escapeHtml(user.name)}</span>
        <span class="user-nav-role">${user.role}</span>
      </div>
    </div>
    <button class="btn btn-secondary btn-sm" onclick="logout()" title="Logout">
      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>
      Sign Out
    </button>
  `;

  fetchStaffMembers();
  fetchComplaints();
}

// --- Render Complaints Grid ---
function renderComplaints() {
  const container = document.getElementById("complaints-list");
  const emptyState = document.getElementById("complaints-empty");

  const searchVal = (document.getElementById("filter-search").value || "").toLowerCase().trim();
  const categoryVal = document.getElementById("filter-category").value;
  const priorityVal = document.getElementById("filter-priority").value;
  const statusVal = document.getElementById("filter-status").value;

  const filtered = AppState.complaints.filter(c => {
    // Tab Filter
    if (AppState.activeTabFilter === "active" && (c.status === "Resolved" || c.status === "Closed")) return false;
    if (AppState.activeTabFilter === "pending" && (c.status !== "Submitted" && c.status !== "Under Review")) return false;
    if (AppState.activeTabFilter === "resolved" && (c.status !== "Resolved" && c.status !== "Closed")) return false;

    // Dropdown filters
    if (categoryVal && String(c.category_id) !== String(categoryVal)) return false;
    if (priorityVal && c.priority !== priorityVal) return false;
    if (statusVal && c.status !== statusVal) return false;

    // Search term
    if (searchVal) {
      const matchTitle = (c.title || "").toLowerCase().includes(searchVal);
      const matchDesc = (c.description || "").toLowerCase().includes(searchVal);
      const matchLoc = (c.location || "").toLowerCase().includes(searchVal);
      const matchStudent = (c.student_name || "").toLowerCase().includes(searchVal);
      if (!matchTitle && !matchDesc && !matchLoc && !matchStudent) return false;
    }

    return true;
  });

  container.innerHTML = "";

  if (filtered.length === 0) {
    emptyState.classList.remove("hidden");
    return;
  }
  emptyState.classList.add("hidden");

  filtered.forEach(c => {
    const card = document.createElement("div");
    card.className = "complaint-card";
    card.onclick = () => openDetailModal(c.complaint_id);

    const priorityBadgeClass = `badge-${c.priority.toLowerCase()}`;
    const statusClass = `status-${c.status.toLowerCase().replace(/\s+/g, '-')}`;

    card.innerHTML = `
      <div>
        <div class="card-top-strip">
          <div class="card-tags">
            <span class="badge ${priorityBadgeClass}">${c.priority}</span>
            <span class="badge badge-subtle">${escapeHtml(c.category_name)}</span>
          </div>
          <span class="status-pill ${statusClass}">
            <span class="status-dot"></span>
            ${c.status}
          </span>
        </div>

        <h3 class="card-complaint-title">${escapeHtml(c.title)}</h3>
        <p class="card-desc-snippet">${escapeHtml(c.description)}</p>
      </div>

      <div class="card-meta-row">
        <div class="card-location-tag" title="${escapeHtml(c.location)}">
          📍 ${escapeHtml(c.location)}
        </div>
        <div class="card-footer-info">
          <span class="comment-badge-count">
            💬 ${c.comment_count || 0}
          </span>
          <span>${formatDate(c.created_at)}</span>
        </div>
      </div>
    `;

    container.appendChild(card);
  });
}

// --- Detail Modal ---
async function openDetailModal(complaintId) {
  try {
    const complaint = await apiCall(`/api/complaints/${complaintId}`);
    AppState.activeComplaint = complaint;

    // Header info
    document.getElementById("detail-ticket-id").textContent = `#CMP-${String(complaint.complaint_id).padStart(3, '0')}`;
    
    const priBadge = document.getElementById("detail-priority-badge");
    priBadge.className = `badge badge-${complaint.priority.toLowerCase()}`;
    priBadge.textContent = complaint.priority;

    const catBadge = document.getElementById("detail-category-badge");
    catBadge.textContent = complaint.category_name;

    document.getElementById("detail-title").textContent = complaint.title;
    document.getElementById("detail-location").textContent = complaint.location;
    document.getElementById("detail-student").textContent = `${complaint.student_name} (${complaint.student_email})`;
    document.getElementById("detail-assigned").textContent = complaint.assigned_name ? `${complaint.assigned_name} (${complaint.assigned_department || 'Staff'})` : "Unassigned";
    document.getElementById("detail-date").textContent = formatDate(complaint.created_at);
    document.getElementById("detail-description").textContent = complaint.description;

    // Image Attachment
    const imgBox = document.getElementById("detail-image-box");
    if (complaint.image_url) {
      imgBox.classList.remove("hidden");
      document.getElementById("detail-image").src = complaint.image_url;
    } else {
      imgBox.classList.add("hidden");
    }

    // Resolution Box
    const resBox = document.getElementById("detail-resolution-box");
    if (complaint.status === "Resolved" || complaint.status === "Closed") {
      resBox.classList.remove("hidden");
      document.getElementById("detail-resolution-text").textContent = complaint.resolution_notes || "Fix verified and completed by department staff.";
    } else {
      resBox.classList.add("hidden");
    }

    // Stepper Track
    renderLifecycleStepper(complaint.status);

    // Comments Thread
    renderCommentsThread(complaint.comments || []);

    // Action Panel
    renderActionPanel(complaint);

    openModal("detail-modal");
  } catch (err) {
    showToast(err.message, "error");
  }
}

function renderLifecycleStepper(currentStatus) {
  const currentIndex = LIFECYCLE_STEPS.indexOf(currentStatus);

  LIFECYCLE_STEPS.forEach((step, idx) => {
    const stepId = `step-${step.replace(/\s+/g, '-')}`;
    const elem = document.getElementById(stepId);
    if (!elem) return;

    elem.classList.remove("active", "completed");

    if (idx < currentIndex) {
      elem.classList.add("completed");
    } else if (idx === currentIndex) {
      elem.classList.add("active");
    }

    // Connector lines
    if (idx < LIFECYCLE_STEPS.length - 1) {
      const lineElem = document.getElementById(`line-${idx + 1}`);
      if (lineElem) {
        if (idx < currentIndex) {
          lineElem.classList.add("completed");
        } else {
          lineElem.classList.remove("completed");
        }
      }
    }
  });
}

function renderCommentsThread(comments) {
  const thread = document.getElementById("comments-thread");
  document.getElementById("comment-counter").textContent = comments.length;
  thread.innerHTML = "";

  if (comments.length === 0) {
    thread.innerHTML = `<p class="text-muted text-xs">No comments or activity logged yet.</p>`;
    return;
  }

  comments.forEach(c => {
    const card = document.createElement("div");
    card.className = "comment-card";
    const roleBadgeClass = c.user_role === "admin" ? "text-rose" : (c.user_role === "staff" ? "text-amber" : "text-indigo");

    card.innerHTML = `
      <div class="comment-card-header">
        <div class="comment-user-info">
          <span class="user-name">${escapeHtml(c.user_name)}</span>
          <span class="badge badge-subtle ${roleBadgeClass}">${c.user_role}</span>
        </div>
        <span class="comment-date">${formatDate(c.created_at)}</span>
      </div>
      <div class="comment-body">${escapeHtml(c.comment_text)}</div>
    `;
    thread.appendChild(card);
  });

  thread.scrollTop = thread.scrollHeight;
}

function renderActionPanel(complaint) {
  const container = document.getElementById("action-controls-container");
  container.innerHTML = "";

  const user = AppState.currentUser;
  if (!user) return;

  // --- ADMIN ACTIONS ---
  if (user.role === "admin") {
    // 1. Staff Assignment Dropdown
    const assignGroup = document.createElement("div");
    assignGroup.className = "form-group";
    assignGroup.innerHTML = `
      <label>Assign to Department Staff</label>
      <select id="action-assign-select" class="select-filter" onchange="handleAdminAssign(${complaint.complaint_id}, this.value)">
        <option value="">-- Unassigned --</option>
        ${AppState.staffMembers.map(s => `
          <option value="${s.user_id}" ${complaint.assigned_to === s.user_id ? 'selected' : ''}>
            ${s.name} (${s.department || 'General'})
          </option>
        `).join('')}
      </select>
    `;
    container.appendChild(assignGroup);

    // 2. Status Change Dropdown
    const statusGroup = document.createElement("div");
    statusGroup.className = "form-group";
    statusGroup.innerHTML = `
      <label>Override Status</label>
      <select id="action-status-select" class="select-filter" onchange="handleStatusChange(${complaint.complaint_id}, this.value)">
        ${LIFECYCLE_STEPS.map(s => `
          <option value="${s}" ${complaint.status === s ? 'selected' : ''}>${s}</option>
        `).join('')}
      </select>
    `;
    container.appendChild(statusGroup);
  }

  // --- STAFF ACTIONS ---
  else if (user.role === "staff") {
    if (complaint.status === "Assigned" || complaint.status === "Under Review") {
      const btnProgress = document.createElement("button");
      btnProgress.className = "btn btn-primary btn-block";
      btnProgress.innerHTML = `🔧 Accept & Mark In Progress`;
      btnProgress.onclick = () => handleStatusChange(complaint.complaint_id, "In Progress");
      container.appendChild(btnProgress);
    }

    if (complaint.status === "In Progress") {
      const btnResolve = document.createElement("button");
      btnResolve.className = "btn btn-success btn-block";
      btnResolve.innerHTML = `✅ Post Resolution Fix`;
      btnResolve.onclick = () => openModal("resolve-modal");
      container.appendChild(btnResolve);
    }
  }

  // --- STUDENT ACTIONS ---
  else if (user.role === "student") {
    // If student filed it and it is Resolved, they can validate fix & close
    if (complaint.student_id === user.user_id && complaint.status === "Resolved") {
      const btnClose = document.createElement("button");
      btnClose.className = "btn btn-success btn-block";
      btnClose.innerHTML = `✨ Validate Fix & Close Ticket`;
      btnClose.onclick = () => handleStatusChange(complaint.complaint_id, "Closed");
      container.appendChild(btnClose);
    }

    // If still in 'Submitted', student can cancel/delete
    if (complaint.student_id === user.user_id && complaint.status === "Submitted") {
      const btnDelete = document.createElement("button");
      btnDelete.className = "btn btn-danger btn-block btn-sm";
      btnDelete.innerHTML = `🗑️ Withdraw / Delete Complaint`;
      btnDelete.onclick = () => handleDeleteComplaint(complaint.complaint_id);
      container.appendChild(btnDelete);
    }
  }
}

// --- Action Handlers ---
async function handleAdminAssign(complaintId, staffId) {
  try {
    const payload = { assigned_to: staffId ? parseInt(staffId) : null };
    const updated = await apiCall(`/api/admin/complaints/${complaintId}/assign`, {
      method: "PATCH",
      body: JSON.stringify(payload)
    });
    showToast("Staff assignment updated successfully!", "success");
    await refreshComplaintInView(complaintId);
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleStatusChange(complaintId, newStatus, resolutionNotes = null) {
  try {
    const payload = { status: newStatus, resolution_notes: resolutionNotes };
    const updated = await apiCall(`/api/admin/complaints/${complaintId}/status`, {
      method: "PATCH",
      body: JSON.stringify(payload)
    });
    showToast(`Ticket status transitioned to [${newStatus}]`, "success");
    await refreshComplaintInView(complaintId);
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleSubmitResolution(event) {
  event.preventDefault();
  const notes = document.getElementById("resolve-notes").value;
  if (!AppState.activeComplaint) return;

  closeModal("resolve-modal");
  await handleStatusChange(AppState.activeComplaint.complaint_id, "Resolved", notes);
}

async function handleDeleteComplaint(complaintId) {
  if (!confirm("Are you sure you want to withdraw this complaint? This action cannot be undone.")) return;
  try {
    await apiCall(`/api/complaints/${complaintId}`, { method: "DELETE" });
    showToast("Complaint successfully withdrawn.", "info");
    closeModal("detail-modal");
    await fetchComplaints();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleAddComment(event) {
  event.preventDefault();
  const input = document.getElementById("new-comment-text");
  const text = input.value.trim();
  if (!text || !AppState.activeComplaint) return;

  try {
    await apiCall(`/api/complaints/${AppState.activeComplaint.complaint_id}/comments`, {
      method: "POST",
      body: JSON.stringify({ comment_text: text })
    });
    input.value = "";
    await refreshComplaintInView(AppState.activeComplaint.complaint_id);
    showToast("Comment posted!", "success");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function refreshComplaintInView(complaintId) {
  await fetchComplaints();
  if (AppState.activeComplaint && AppState.activeComplaint.complaint_id === complaintId) {
    await openDetailModal(complaintId);
  }
}

// --- Create Complaint ---
function openCreateComplaintModal() {
  document.getElementById("create-complaint-form").reset();
  removeSelectedFile();
  openModal("create-modal");
}

function handleFileSelected(event) {
  const file = event.target.files[0];
  if (!file) return;

  AppState.selectedFile = file;
  const reader = new FileReader();
  reader.onload = (e) => {
    document.getElementById("preview-image-elem").src = e.target.result;
    document.getElementById("dropzone-prompt").classList.add("hidden");
    document.getElementById("dropzone-preview").classList.remove("hidden");
  };
  reader.readAsDataURL(file);
}

function removeSelectedFile(event) {
  if (event) event.stopPropagation();
  AppState.selectedFile = null;
  document.getElementById("comp-file-input").value = "";
  document.getElementById("dropzone-prompt").classList.remove("hidden");
  document.getElementById("dropzone-preview").classList.add("hidden");
}

async function handleCreateComplaint(event) {
  event.preventDefault();
  const btn = document.getElementById("btn-submit-complaint");
  btn.disabled = true;
  btn.textContent = "Submitting...";

  try {
    let imageUrl = null;

    // Upload image first if present
    if (AppState.selectedFile) {
      const formData = new FormData();
      formData.append("file", AppState.selectedFile);
      const uploadRes = await apiCall("/api/complaints/upload-image", {
        method: "POST",
        body: formData,
        isFormData: true
      });
      imageUrl = uploadRes.image_url;
    }

    const payload = {
      title: document.getElementById("comp-title").value.trim(),
      category_id: parseInt(document.getElementById("comp-category").value),
      priority: document.getElementById("comp-priority").value,
      location: document.getElementById("comp-location").value.trim(),
      description: document.getElementById("comp-description").value.trim(),
      image_url: imageUrl
    };

    const newComp = await apiCall("/api/complaints", {
      method: "POST",
      body: JSON.stringify(payload)
    });

    showToast("Complaint submitted successfully!", "success");
    closeModal("create-modal");
    await fetchComplaints();
    openDetailModal(newComp.complaint_id);
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    btn.disabled = false;
    btn.textContent = "Submit Complaint";
  }
}

// --- Auth & Demo Handlers ---
async function switchDemoUser(roleKey) {
  const creds = DEMO_ACCOUNTS[roleKey];
  if (!creds) return;

  try {
    const res = await apiCall("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(creds)
    });

    AppState.token = res.access_token;
    AppState.currentUser = res.user;
    localStorage.setItem("token", res.access_token);
    localStorage.setItem("currentUser", JSON.stringify(res.user));

    showToast(`Logged in as ${res.user.name} (${res.user.role})`, "info");
    renderApp();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleLoginSubmit(event) {
  event.preventDefault();
  const email = document.getElementById("login-email").value.trim();
  const password = document.getElementById("login-password").value;

  try {
    const res = await apiCall("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password })
    });

    AppState.token = res.access_token;
    AppState.currentUser = res.user;
    localStorage.setItem("token", res.access_token);
    localStorage.setItem("currentUser", JSON.stringify(res.user));

    closeModal("auth-modal");
    showToast(`Welcome back, ${res.user.name}!`, "success");
    renderApp();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleRegisterSubmit(event) {
  event.preventDefault();
  const name = document.getElementById("reg-name").value.trim();
  const email = document.getElementById("reg-email").value.trim();
  const role = document.getElementById("reg-role").value;
  const department = document.getElementById("reg-dept").value.trim() || null;
  const password = document.getElementById("reg-password").value;

  try {
    const res = await apiCall("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({ name, email, role, department, password })
    });

    AppState.token = res.access_token;
    AppState.currentUser = res.user;
    localStorage.setItem("token", res.access_token);
    localStorage.setItem("currentUser", JSON.stringify(res.user));

    closeModal("auth-modal");
    showToast(`Account registered for ${res.user.name}!`, "success");
    renderApp();
  } catch (err) {
    showToast(err.message, "error");
  }
}

function handleRoleChange(role) {
  const deptGroup = document.getElementById("reg-dept-group");
  if (role === "staff") {
    deptGroup.classList.remove("hidden");
  } else {
    deptGroup.classList.add("hidden");
  }
}

function logout() {
  AppState.token = null;
  AppState.currentUser = null;
  localStorage.removeItem("token");
  localStorage.removeItem("currentUser");
  renderApp();
  showToast("Signed out successfully.", "info");
}

// --- Filter Controls ---
function setTabFilter(tabName) {
  AppState.activeTabFilter = tabName;
  document.querySelectorAll(".tab-btn").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.filter === tabName);
  });
  renderComplaints();
}

function handleSearchInput() {
  clearTimeout(AppState.searchDebounceTimer);
  AppState.searchDebounceTimer = setTimeout(() => {
    renderComplaints();
  }, 200);
}

function applyFilters() {
  renderComplaints();
}

function clearFilters() {
  document.getElementById("filter-search").value = "";
  document.getElementById("filter-category").value = "";
  document.getElementById("filter-priority").value = "";
  document.getElementById("filter-status").value = "";
  setTabFilter("all");
}

function populateCategoryDropdowns() {
  const filterCat = document.getElementById("filter-category");
  const compCat = document.getElementById("comp-category");

  filterCat.innerHTML = `<option value="">All Categories</option>`;
  compCat.innerHTML = `<option value="">Select Category...</option>`;

  AppState.categories.forEach(c => {
    const optFilter = document.createElement("option");
    optFilter.value = c.category_id;
    optFilter.textContent = c.name;
    filterCat.appendChild(optFilter);

    const optComp = document.createElement("option");
    optComp.value = c.category_id;
    optComp.textContent = c.name;
    compCat.appendChild(optComp);
  });
}

// --- Modal Helpers ---
function openModal(modalId) {
  document.getElementById(modalId).classList.remove("hidden");
  document.body.style.overflow = "hidden";
}

function closeModal(modalId) {
  document.getElementById(modalId).classList.add("hidden");
  document.body.style.overflow = "";
}

function handleModalOverlayClick(event, modalId) {
  if (event.target.id === modalId) {
    closeModal(modalId);
  }
}

function openAuthModal(mode) {
  switchAuthTab(mode);
  openModal("auth-modal");
}

function switchAuthTab(mode) {
  const loginTab = document.getElementById("auth-tab-login");
  const regTab = document.getElementById("auth-tab-register");
  const loginForm = document.getElementById("login-form");
  const regForm = document.getElementById("register-form");

  if (mode === "login") {
    loginTab.classList.add("active");
    regTab.classList.remove("active");
    loginForm.classList.remove("hidden");
    regForm.classList.add("hidden");
    document.getElementById("auth-modal-title").textContent = "Sign In";
  } else {
    loginTab.classList.remove("active");
    regTab.classList.add("active");
    loginForm.classList.add("hidden");
    regForm.classList.remove("hidden");
    document.getElementById("auth-modal-title").textContent = "Register Account";
  }
}

// --- UI Utilities ---
function showLoading(show) {
  const loader = document.getElementById("complaints-loading");
  if (show) loader.classList.remove("hidden");
  else loader.classList.add("hidden");
}

function showToast(message, type = "info") {
  const container = document.getElementById("toast-container");
  const toast = document.createElement("div");
  toast.className = `toast toast-${type}`;
  
  const icon = type === "success" ? "✓" : (type === "error" ? "✕" : "ℹ");
  toast.innerHTML = `<span>${icon}</span> <span>${escapeHtml(message)}</span>`;
  
  container.appendChild(toast);
  setTimeout(() => {
    toast.style.opacity = "0";
    toast.style.transform = "translateY(8px)";
    setTimeout(() => toast.remove(), 250);
  }, 3500);
}

function formatDate(dateStr) {
  if (!dateStr) return "";
  try {
    const d = new Date(dateStr.replace(" ", "T"));
    return d.toLocaleDateString("en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
  } catch (e) {
    return dateStr;
  }
}

function escapeHtml(text) {
  if (!text) return "";
  return String(text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}
