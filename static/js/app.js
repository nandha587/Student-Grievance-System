// App State
let currentUser = null;
let currentView = 'student-dash';
let authRole = 'student';
let loadedComplaints = [];
let selectedComplaintId = null;

// Initialize on page load
document.addEventListener('DOMContentLoaded', () => {
    checkCurrentUser();
});

// Toast notification helper
function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast glass ${type}`;
    
    // Set appropriate icon based on toast type
    let icon = '';
    if (type === 'success') {
        icon = `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="20 6 9 17 4 12"/></svg>`;
    } else if (type === 'error') {
        icon = `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>`;
    } else if (type === 'warning') {
        icon = `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>`;
    } else {
        icon = `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>`;
    }
    
    toast.innerHTML = `
        ${icon}
        <div style="font-size: 0.9rem; font-weight: 500;">${message}</div>
    `;
    
    container.appendChild(toast);
    
    // Animate slide-in
    setTimeout(() => {
        toast.classList.add('show');
    }, 50);
    
    // Auto remove
    setTimeout(() => {
        toast.classList.remove('show');
        setTimeout(() => {
            toast.remove();
        }, 300);
    }, 4000);
}

// Check if user is already logged in
async function checkCurrentUser() {
    try {
        const response = await fetch('/api/me');
        const data = await response.json();
        
        if (data.role && data.role !== 'guest') {
            currentUser = { role: data.role, ...data.user };
            setupUserSessionUI();
        } else {
            showAuthScreen();
        }
    } catch (err) {
        console.error("Auth check failed:", err);
        showAuthScreen();
    }
}

// Setup Dashboard interface depending on role
function setupUserSessionUI() {
    document.getElementById('auth-screen').style.display = 'none';
    document.getElementById('app-screen').style.display = 'flex';
    
    // Profile section
    const initials = currentUser.role === 'student' ? currentUser.name.charAt(0) : 'A';
    document.getElementById('user-avatar-initials').textContent = initials.toUpperCase();
    document.getElementById('user-display-name').textContent = currentUser.role === 'student' ? currentUser.name : currentUser.username;
    document.getElementById('user-display-role').textContent = currentUser.role === 'student' ? 'Student' : 'Administrator';
    
    // Setup Sidebar Menu links based on Role
    const studentDashLink = document.getElementById('menu-student-dash');
    const adminDashLink = document.getElementById('menu-admin-dash');
    const submitGrievanceLink = document.getElementById('menu-submit-complaint');
    const grievanceLogsLink = document.getElementById('menu-complaint-history');
    
    if (currentUser.role === 'admin') {
        studentDashLink.style.display = 'none';
        submitGrievanceLink.style.display = 'none';
        grievanceLogsLink.style.display = 'none';
        
        adminDashLink.style.display = 'flex';
        showView('admin-dash');
    } else {
        adminDashLink.style.display = 'none';
        
        studentDashLink.style.display = 'flex';
        submitGrievanceLink.style.display = 'flex';
        grievanceLogsLink.style.display = 'flex';
        
        showView('student-dash');
    }
    
    // Fetch dynamic categories on setup
    loadCategories();
}

function showAuthScreen() {
    document.getElementById('app-screen').style.display = 'none';
    document.getElementById('auth-screen').style.display = 'flex';
    toggleAuthView('login');
}

// Switch Auth Roles (Student vs Admin)
function switchAuthRole(role) {
    authRole = role;
    const studentBtn = document.getElementById('role-btn-student');
    const adminBtn = document.getElementById('role-btn-admin');
    const studentLoginForm = document.getElementById('student-login-form');
    const adminLoginForm = document.getElementById('admin-login-form');
    const registerForm = document.getElementById('student-register-form');
    
    if (role === 'student') {
        studentBtn.classList.add('active');
        adminBtn.classList.remove('active');
        studentLoginForm.style.display = 'block';
        adminLoginForm.style.display = 'none';
        registerForm.style.display = 'none';
    } else {
        adminBtn.classList.add('active');
        studentBtn.classList.remove('active');
        adminLoginForm.style.display = 'block';
        studentLoginForm.style.display = 'none';
        registerForm.style.display = 'none';
    }
}

// Toggle Auth Views (Login vs Register)
function toggleAuthView(view) {
    const studentLoginForm = document.getElementById('student-login-form');
    const registerForm = document.getElementById('student-register-form');
    const adminLoginForm = document.getElementById('admin-login-form');
    
    if (view === 'register') {
        studentLoginForm.style.display = 'none';
        adminLoginForm.style.display = 'none';
        registerForm.style.display = 'block';
        document.querySelector('#auth-screen .auth-title').textContent = 'Create Student Account';
    } else {
        document.querySelector('#auth-screen .auth-title').textContent = 'Welcome back';
        if (authRole === 'student') {
            studentLoginForm.style.display = 'block';
            registerForm.style.display = 'none';
        } else {
            adminLoginForm.style.display = 'block';
            registerForm.style.display = 'none';
        }
    }
}

// Form Handlers
async function handleStudentRegister(e) {
    e.preventDefault();
    const name = document.getElementById('reg-name').value;
    const email = document.getElementById('reg-email').value;
    const department = document.getElementById('reg-dept').value;
    const password = document.getElementById('reg-password').value;
    
    try {
        const response = await fetch('/api/auth/register', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name, email, department, password })
        });
        
        const data = await response.json();
        if (response.ok) {
            showToast(data.message, 'success');
            toggleAuthView('login');
        } else {
            showToast(data.error || 'Registration failed', 'error');
        }
    } catch (err) {
        showToast('Server connection failed', 'error');
    }
}

async function handleStudentLogin(e) {
    e.preventDefault();
    const email = document.getElementById('login-email').value;
    const password = document.getElementById('login-password').value;
    
    try {
        const response = await fetch('/api/auth/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email, password })
        });
        
        const data = await response.json();
        if (response.ok) {
            currentUser = { role: 'student', ...data.user };
            showToast(data.message, 'success');
            setupUserSessionUI();
        } else {
            showToast(data.error || 'Login failed', 'error');
        }
    } catch (err) {
        showToast('Server connection failed', 'error');
    }
}

async function handleAdminLogin(e) {
    e.preventDefault();
    const username = document.getElementById('admin-username').value;
    const password = document.getElementById('admin-password').value;
    
    try {
        const response = await fetch('/api/auth/admin/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, password })
        });
        
        const data = await response.json();
        if (response.ok) {
            currentUser = { role: 'admin', ...data.user };
            showToast(data.message, 'success');
            setupUserSessionUI();
        } else {
            showToast(data.error || 'Admin login failed', 'error');
        }
    } catch (err) {
        showToast('Server connection failed', 'error');
    }
}

async function handleLogout() {
    try {
        const response = await fetch('/api/auth/logout', { method: 'POST' });
        if (response.ok) {
            currentUser = null;
            showToast('Logged out successfully', 'success');
            showAuthScreen();
        }
    } catch (err) {
        showToast('Failed to log out', 'error');
    }
}

// SPA Routing
function showView(viewName) {
    currentView = viewName;
    
    // Hide all views
    document.querySelectorAll('.view-section').forEach(view => {
        view.style.display = 'none';
    });
    
    // Show selected view
    const targetView = document.getElementById(`view-${viewName}`);
    if (targetView) targetView.style.display = 'block';
    
    // Update active sidebar state
    document.querySelectorAll('.sidebar-link').forEach(link => {
        link.classList.remove('active');
    });
    
    let activeLink = null;
    if (viewName === 'student-dash') activeLink = document.getElementById('menu-student-dash');
    else if (viewName === 'admin-dash') activeLink = document.getElementById('menu-admin-dash');
    else if (viewName === 'submit-complaint') activeLink = document.getElementById('menu-submit-complaint');
    else if (viewName === 'complaint-history') activeLink = document.getElementById('menu-complaint-history');
    else if (viewName === 'notifications') activeLink = document.getElementById('menu-notifications');
    
    if (activeLink) activeLink.classList.add('active');
    
    // Trigger view-specific data loading
    if (viewName === 'student-dash') {
        loadStudentDashboard();
    } else if (viewName === 'complaint-history') {
        loadStudentHistory();
    } else if (viewName === 'admin-dash') {
        loadAdminDashboard();
    } else if (viewName === 'notifications') {
        loadNotifications();
    }
}

// Student Action: File Name Display
function updateFileNameDisplay(input) {
    const display = document.getElementById('file-name-display');
    if (input.files.length > 0) {
        display.innerHTML = `Selected: <strong>${input.files[0].name}</strong> (${(input.files[0].size/1024).toFixed(1)} KB)`;
    } else {
        display.innerHTML = '';
    }
}

// Student Action: Submit Complaint
async function handleComplaintSubmit(e) {
    e.preventDefault();
    const title = document.getElementById('comp-title').value;
    const category = document.getElementById('comp-category').value;
    const description = document.getElementById('comp-desc').value;
    const fileInput = document.getElementById('comp-evidence');
    
    const formData = new FormData();
    formData.append('title', title);
    formData.append('category', category);
    formData.append('description', description);
    if (fileInput.files.length > 0) {
        formData.append('evidence', fileInput.files[0]);
    }
    
    try {
        const response = await fetch('/api/complaints', {
            method: 'POST',
            body: formData
        });
        
        const data = await response.json();
        if (response.ok) {
            showToast(data.message, 'success');
            // Reset form
            document.getElementById('complaint-submission-form').reset();
            document.getElementById('file-name-display').innerHTML = '';
            showView('student-dash');
        } else {
            showToast(data.error || 'Submission failed', 'error');
        }
    } catch (err) {
        showToast('Server connection failed', 'error');
    }
}

// Student Action: Load Student Dashboard
async function loadStudentDashboard() {
    try {
        const response = await fetch('/api/complaints');
        if (!response.ok) throw new Error("Fetch failed");
        
        const complaints = await response.json();
        loadedComplaints = complaints;
        
        // Calculate status counts
        const total = complaints.length;
        const pending = complaints.filter(c => c.status === 'Pending').length;
        const progress = complaints.filter(c => c.status === 'In Progress').length;
        const resolved = complaints.filter(c => c.status === 'Resolved').length;
        
        document.getElementById('student-stat-total').textContent = total;
        document.getElementById('student-stat-pending').textContent = pending;
        document.getElementById('student-stat-progress').textContent = progress;
        document.getElementById('student-stat-resolved').textContent = resolved;
        
        // Set student heading
        document.getElementById('welcome-student-heading').textContent = `Hello, ${currentUser.name}`;
        
        // Render recent complaints (max 5)
        const recent = complaints.slice(0, 5);
        renderComplaintsTable(recent, 'student-recent-complaints-tbody');
    } catch (err) {
        console.error(err);
        showToast('Failed to load dashboard statistics', 'error');
    }
}

// Student Action: Load History
async function loadStudentHistory() {
    try {
        const response = await fetch('/api/complaints');
        if (!response.ok) throw new Error();
        
        const complaints = await response.json();
        loadedComplaints = complaints;
        
        document.getElementById('filter-status-select').value = 'All';
        renderComplaintsTable(complaints, 'student-history-tbody');
    } catch (err) {
        showToast('Failed to load complaints history', 'error');
    }
}

// Filter Complaints Tables
function filterComplaintsTable() {
    const filter = document.getElementById('filter-status-select').value;
    const filtered = filter === 'All' ? loadedComplaints : loadedComplaints.filter(c => c.status === filter);
    renderComplaintsTable(filtered, 'student-history-tbody');
}

function filterAdminTable() {
    const filter = document.getElementById('admin-filter-status-select').value;
    const filtered = filter === 'All' ? loadedComplaints : loadedComplaints.filter(c => c.status === filter);
    renderAdminTableRows(filtered);
}

// Render Generic Complaints Table Rows
function renderComplaintsTable(list, tbodyId) {
    const tbody = document.getElementById(tbodyId);
    tbody.innerHTML = '';
    
    if (list.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="6" class="empty-state">
                    <div class="empty-icon">📂</div>
                    <div>No complaints found</div>
                </td>
            </tr>
        `;
        return;
    }
    
    list.forEach(c => {
        const tr = document.createElement('tr');
        const formattedDate = new Date(c.date_submitted).toLocaleDateString(undefined, {
            year: 'numeric', month: 'short', day: 'numeric'
        });
        
        let statusClass = c.status.toLowerCase().replace(' ', '-');
        
        tr.innerHTML = `
            <td>#${c.complaint_id}</td>
            <td style="font-weight: 600;">${escapeHtml(c.title)}</td>
            <td><span class="category-badge">${escapeHtml(c.category)}</span></td>
            <td>${formattedDate}</td>
            <td><span class="status-badge ${statusClass}">${escapeHtml(c.status)}</span></td>
            <td>
                <button class="btn btn-outline" style="padding: 6px 12px; font-size: 0.8rem;" onclick="viewComplaintDetails(${c.complaint_id})">
                    Details
                </button>
            </td>
        `;
        tbody.appendChild(tr);
    });
}

// Escape HTML utility
function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.innerText = text;
    return div.innerHTML;
}

// Shared View Details Action
async function viewComplaintDetails(id) {
    selectedComplaintId = id;
    try {
        const response = await fetch(`/api/complaints/${id}`);
        if (!response.ok) throw new Error();
        
        const c = await response.json();
        
        // Show view
        showViewSectionDetails();
        
        // Set details
        document.getElementById('detail-category').textContent = c.category;
        document.getElementById('detail-title').textContent = c.title;
        document.getElementById('detail-student-info').textContent = `${c.student_name} (${c.student_department})`;
        
        const formattedDate = new Date(c.date_submitted).toLocaleDateString(undefined, {
            year: 'numeric', month: 'long', day: 'numeric'
        });
        document.getElementById('detail-date').textContent = `Filed on: ${formattedDate}`;
        
        const statusEl = document.getElementById('detail-status');
        statusEl.textContent = c.status;
        statusEl.className = `status-badge ${c.status.toLowerCase().replace(' ', '-')}`;
        
        document.getElementById('detail-description').textContent = c.description;
        
        // Evidence File
        const evidenceContainer = document.getElementById('detail-evidence-container');
        const evidenceFileDiv = document.getElementById('detail-evidence-file');
        
        if (c.evidence_path) {
            evidenceContainer.style.display = 'block';
            const fileExt = c.evidence_path.split('.').pop().toLowerCase();
            const isImg = ['png', 'jpg', 'jpeg', 'gif'].includes(fileExt);
            
            if (isImg) {
                evidenceFileDiv.innerHTML = `
                    <div class="evidence-preview-card image">
                        <img src="${c.evidence_path}" class="evidence-img" alt="Grievance Evidence">
                        <a href="${c.evidence_path}" target="_blank" class="btn btn-outline" style="font-size: 0.8rem; padding: 6px 12px;">
                            View Fullscreen
                        </a>
                    </div>
                `;
            } else {
                evidenceFileDiv.innerHTML = `
                    <div class="evidence-preview-card">
                        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>
                        <div style="flex-grow: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">
                            <strong>${c.evidence_path.split('/').pop()}</strong>
                        </div>
                        <a href="${c.evidence_path}" download class="btn btn-outline" style="font-size: 0.8rem; padding: 6px 12px;">
                            Download
                        </a>
                    </div>
                `;
            }
        } else {
            evidenceContainer.style.display = 'none';
            evidenceFileDiv.innerHTML = '';
        }
        
        // Render Feedback Logic
        const feedbackFormSection = document.getElementById('student-feedback-section');
        const feedbackReadSection = document.getElementById('feedback-readonly-display');
        
        feedbackFormSection.style.display = 'none';
        feedbackReadSection.style.display = 'none';
        
        if (c.rating) {
            // Already submitted feedback
            feedbackReadSection.style.display = 'block';
            document.getElementById('feedback-stars').textContent = '★'.repeat(c.rating) + '☆'.repeat(5 - c.rating);
            document.getElementById('feedback-comments-text').textContent = c.feedback_comments ? `"${escapeHtml(c.feedback_comments)}"` : 'No written comments provided.';
        } else if (currentUser.role === 'student' && c.status === 'Resolved') {
            // Can submit feedback
            feedbackFormSection.style.display = 'block';
            document.getElementById('feedback-form').reset();
        }
        
        // Admin Update Action panel visibility
        const adminPanel = document.getElementById('admin-actions-sidebar');
        if (currentUser.role === 'admin') {
            adminPanel.style.display = 'flex';
            document.getElementById('admin-contact-email').textContent = c.student_email;
            document.getElementById('admin-contact-dept').textContent = c.student_department;
        } else {
            adminPanel.style.display = 'none';
        }
        
        // Escalation badge/actions logic
        const escalatedContainer = document.getElementById('detail-escalated-container');
        if (c.is_escalated === 1) {
            if (escalatedContainer) escalatedContainer.style.display = 'flex';
        } else {
            if (escalatedContainer) escalatedContainer.style.display = 'none';
        }
        
        const studentActions = document.getElementById('student-actions-container');
        if (studentActions) {
            if (currentUser.role === 'student' && c.status !== 'Resolved' && c.status !== 'Rejected' && c.is_escalated !== 1) {
                studentActions.style.display = 'block';
            } else {
                studentActions.style.display = 'none';
            }
        }
        
        // Load Conversation Thread
        loadComments(id);
        
    } catch (err) {
        showToast('Failed to load complaint details', 'error');
    }
}

function showViewSectionDetails() {
    // Hide all views
    document.querySelectorAll('.view-section').forEach(view => {
        view.style.display = 'none';
    });
    // Show detail view
    document.getElementById('view-complaint-details').style.display = 'block';
}

function goBackFromDetails() {
    if (currentUser.role === 'admin') {
        showView('admin-dash');
    } else {
        showView('complaint-history');
    }
}

// Student Action: Feedback Submission
async function handleFeedbackSubmit(e) {
    e.preventDefault();
    const ratingInput = document.querySelector('input[name="rating"]:checked');
    if (!ratingInput) {
        showToast('Please select a star rating', 'warning');
        return;
    }
    const rating = ratingInput.value;
    const comments = document.getElementById('feedback-comments').value;
    
    try {
        const response = await fetch(`/api/complaints/${selectedComplaintId}/feedback`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ rating, comments })
        });
        
        const data = await response.json();
        if (response.ok) {
            showToast(data.message, 'success');
            // Refetch details
            viewComplaintDetails(selectedComplaintId);
        } else {
            showToast(data.error || 'Feedback submission failed', 'error');
        }
    } catch (err) {
        showToast('Server connection failed', 'error');
    }
}

// Admin Action: Update Complaint Status
async function updateComplaintStatus(status) {
    try {
        const response = await fetch(`/api/complaints/${selectedComplaintId}/status`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ status })
        });
        
        const data = await response.json();
        if (response.ok) {
            showToast(data.message, 'success');
            viewComplaintDetails(selectedComplaintId);
        } else {
            showToast(data.error || 'Failed to update status', 'error');
        }
    } catch (err) {
        showToast('Server connection failed', 'error');
    }
}

// Admin Action: Load Admin Dashboard
async function loadAdminDashboard() {
    try {
        // Fetch complaints list
        const complaintsResponse = await fetch('/api/complaints');
        if (!complaintsResponse.ok) throw new Error();
        const complaints = await complaintsResponse.json();
        loadedComplaints = complaints;
        
        // Fetch statistics & charts data
        const statsResponse = await fetch('/api/stats');
        if (!statsResponse.ok) throw new Error();
        const stats = await statsResponse.json();
        
        // Render stats counters
        document.getElementById('admin-stat-total').textContent = stats.total;
        document.getElementById('admin-stat-pending').textContent = stats.pending;
        document.getElementById('admin-stat-progress').textContent = stats.in_progress;
        document.getElementById('admin-stat-resolved').textContent = stats.resolved;
        
        // Populate category charts using CSS Heights
        updateCategoryChart(stats.categories);
        
        // Populate recent feedback
        renderRecentFeedbacks(stats.recent_feedbacks);
        
        // Render complaints queue rows
        document.getElementById('admin-filter-status-select').value = 'All';
        renderAdminTableRows(complaints);
        
    } catch (err) {
        console.error(err);
        showToast('Failed to load admin console data', 'error');
    }
}

// Dynamic CSS bar height calculation
function updateCategoryChart(categoriesObj = {}) {
    const keys = ['Academic', 'Administrative', 'Hostel', 'Transport', 'Faculty'];
    const ids = {
        'Academic': 'academic',
        'Administrative': 'admin',
        'Hostel': 'hostel',
        'Transport': 'transport',
        'Faculty': 'faculty'
    };
    
    // Calculate max value for scaling
    let maxCount = 0;
    keys.forEach(k => {
        const val = categoriesObj[k] || 0;
        if (val > maxCount) maxCount = val;
        
        const countTextEl = document.getElementById(`val-${ids[k]}`);
        if (countTextEl) countTextEl.textContent = val;
    });
    
    // Scale heights
    const scaleMax = maxCount > 0 ? maxCount : 1;
    keys.forEach(k => {
        const val = categoriesObj[k] || 0;
        const percent = (val / scaleMax) * 80 + 10; // offset slightly for visual appearance (10% min to 90% max)
        const bar = document.getElementById(`bar-${ids[k]}`);
        if (bar) {
            bar.style.height = val > 0 ? `${percent}%` : '4px';
        }
    });
}

// Render Recent Feedback list in sidebar
function renderRecentFeedbacks(feedbacks = []) {
    const container = document.getElementById('admin-recent-feedback-list');
    container.innerHTML = '';
    
    if (feedbacks.length === 0) {
        container.innerHTML = '<div style="font-size:0.85rem; color:var(--text-secondary); text-align:center; padding:10px;">No reviews received yet.</div>';
        return;
    }
    
    feedbacks.forEach(f => {
        const item = document.createElement('div');
        item.style.padding = '12px';
        item.style.background = 'rgba(255,255,255,0.02)';
        item.style.border = '1px solid var(--border-color)';
        item.style.borderRadius = '8px';
        
        const starsText = '★'.repeat(f.rating) + '☆'.repeat(5 - f.rating);
        const comment = f.comments ? `"${escapeHtml(f.comments)}"` : 'Rating only';
        
        item.innerHTML = `
            <div class="flex justify-between align-center" style="margin-bottom:6px; font-size:0.8rem;">
                <strong style="color:var(--text-primary);">${escapeHtml(f.student_name)}</strong>
                <span style="color:var(--warning); font-weight:bold;">${starsText}</span>
            </div>
            <div style="font-size:0.75rem; color:var(--text-secondary); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; margin-bottom: 4px;">
                Topic: ${escapeHtml(f.complaint_title)}
            </div>
            <div style="font-size:0.8rem; font-style:italic; color:var(--text-muted);">${comment}</div>
        `;
        container.appendChild(item);
    });
}

// Render Admin Queue Table
function renderAdminTableRows(list = []) {
    const tbody = document.getElementById('admin-complaints-tbody');
    tbody.innerHTML = '';
    
    if (list.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="6" class="empty-state">
                    <div class="empty-icon">📂</div>
                    <div>No complaints in queue</div>
                </td>
            </tr>
        `;
        return;
    }
    
    list.forEach(c => {
        const tr = document.createElement('tr');
        const formattedDate = new Date(c.date_submitted).toLocaleDateString(undefined, {
            month: 'short', day: 'numeric'
        });
        
        let statusClass = c.status.toLowerCase().replace(' ', '-');
        
        tr.innerHTML = `
            <td>
                <div style="font-weight:600; color:var(--text-primary);">${escapeHtml(c.student_name)}</div>
                <div style="font-size:0.75rem; color:var(--text-secondary);">${escapeHtml(c.student_department)}</div>
            </td>
            <td style="font-weight: 500;">
                <div style="max-width: 180px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">
                    ${escapeHtml(c.title)}
                </div>
            </td>
            <td><span class="category-badge">${escapeHtml(c.category)}</span></td>
            <td style="font-size: 0.85rem; color: var(--text-secondary);">${formattedDate}</td>
            <td><span class="status-badge ${statusClass}">${escapeHtml(c.status)}</span></td>
            <td>
                <button class="btn btn-outline" style="padding: 6px 12px; font-size: 0.8rem;" onclick="viewComplaintDetails(${c.complaint_id})">
                    Review
                </button>
            </td>
        `;
        tbody.appendChild(tr);
    });
}

// Download CSV report
function exportAdminReport() {
    window.location.href = '/api/reports/download';
}

// Escape JS String for inline attributes
function escapeJsString(str) {
    return str.replace(/\\/g, '\\\\').replace(/'/g, "\\'").replace(/"/g, '\\"');
}

// Category Manager Actions
async function loadCategories() {
    try {
        const response = await fetch('/api/categories');
        if (!response.ok) throw new Error("Failed to load categories");
        const categories = await response.json();
        
        // Populate submission dropdown
        const selectEl = document.getElementById('comp-category');
        if (selectEl) {
            selectEl.innerHTML = '<option value="" disabled selected>Select Category</option>';
            categories.forEach(cat => {
                const opt = document.createElement('option');
                opt.value = cat;
                opt.textContent = cat;
                selectEl.appendChild(opt);
            });
        }
        
        // Populate Admin category manager list
        const listEl = document.getElementById('admin-category-list');
        if (listEl) {
            listEl.innerHTML = '';
            if (categories.length === 0) {
                listEl.innerHTML = '<div style="font-size:0.8rem; color:var(--text-secondary); text-align:center; padding: 10px 0;">No categories found.</div>';
            } else {
                categories.forEach(cat => {
                    const div = document.createElement('div');
                    div.className = 'flex justify-between align-center';
                    div.style.padding = '8px 12px';
                    div.style.background = 'rgba(255, 255, 255, 0.02)';
                    div.style.border = '1px solid var(--border-color)';
                    div.style.borderRadius = '8px';
                    div.style.fontSize = '0.85rem';
                    
                    div.innerHTML = `
                        <span style="font-weight: 500;">${escapeHtml(cat)}</span>
                        <button type="button" class="btn btn-outline" style="padding: 4px 8px; font-size: 0.75rem; border-color: rgba(239, 68, 68, 0.3); color: #ef4444;" onclick="handleDeleteCategory('${escapeJsString(cat)}')">
                            Delete
                        </button>
                    `;
                    listEl.appendChild(div);
                });
            }
        }
    } catch (err) {
        console.error("loadCategories error:", err);
    }
}

async function handleAddCategory(e) {
    e.preventDefault();
    const inputEl = document.getElementById('new-category-input');
    if (!inputEl) return;
    const name = inputEl.value.trim();
    if (!name) return;
    
    try {
        const response = await fetch('/api/admin/categories', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name })
        });
        const data = await response.json();
        if (response.ok) {
            showToast(data.message, 'success');
            inputEl.value = '';
            await loadCategories();
        } else {
            showToast(data.error || 'Failed to add category', 'error');
        }
    } catch (err) {
        showToast('Server connection failed', 'error');
    }
}

async function handleDeleteCategory(name) {
    if (!confirm(`Are you sure you want to delete category "${name}"?`)) return;
    
    try {
        const response = await fetch(`/api/admin/categories/${encodeURIComponent(name)}`, {
            method: 'DELETE'
        });
        const data = await response.json();
        if (response.ok) {
            showToast(data.message, 'success');
            await loadCategories();
        } else {
            showToast(data.error || 'Failed to delete category', 'error');
        }
    } catch (err) {
        showToast('Server connection failed', 'error');
    }
}

// Conversation Thread Actions
async function loadComments(complaintId) {
    try {
        const response = await fetch(`/api/complaints/${complaintId}/comments`);
        if (!response.ok) throw new Error("Failed to load comments");
        const comments = await response.json();
        
        const listEl = document.getElementById('comments-list');
        if (!listEl) return;
        listEl.innerHTML = '';
        
        if (comments.length === 0) {
            listEl.innerHTML = '<div style="font-size:0.85rem; color:var(--text-secondary); text-align:center; padding: 15px 0;">No comments in this thread.</div>';
            return;
        }
        
        comments.forEach(comment => {
            const div = document.createElement('div');
            div.style.padding = '12px 16px';
            div.style.borderRadius = '12px';
            div.style.border = '1px solid var(--border-color)';
            div.style.maxWidth = '85%';
            
            const formattedDate = new Date(comment.date_submitted).toLocaleString(undefined, {
                month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'
            });
            
            if (comment.author_role === 'admin') {
                div.style.background = 'rgba(6, 182, 212, 0.05)';
                div.style.borderLeft = '4px solid var(--secondary)';
                div.style.alignSelf = 'flex-start';
            } else {
                div.style.background = 'rgba(139, 92, 246, 0.05)';
                div.style.borderLeft = '4px solid var(--primary)';
                div.style.alignSelf = 'flex-end';
            }
            
            div.innerHTML = `
                <div class="flex justify-between align-center" style="margin-bottom: 6px; font-size: 0.8rem; gap: 10px;">
                    <span style="font-weight: 700; color: ${comment.author_role === 'admin' ? 'var(--secondary)' : 'var(--primary)'};">
                        ${escapeHtml(comment.author_name)} (${comment.author_role === 'admin' ? 'Staff' : 'Student'})
                    </span>
                    <span style="color: var(--text-muted); font-size: 0.75rem;">${formattedDate}</span>
                </div>
                <div style="font-size: 0.9rem; line-height: 1.5; color: var(--text-primary); white-space: pre-wrap;">${escapeHtml(comment.text)}</div>
            `;
            listEl.appendChild(div);
        });
        
        listEl.scrollTop = listEl.scrollHeight;
    } catch (err) {
        console.error("loadComments error:", err);
    }
}

async function handleCommentSubmit(e) {
    e.preventDefault();
    const inputEl = document.getElementById('comment-input');
    if (!inputEl) return;
    const text = inputEl.value.trim();
    if (!text || !selectedComplaintId) return;
    
    try {
        const response = await fetch(`/api/complaints/${selectedComplaintId}/comments`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text })
        });
        
        const data = await response.json();
        if (response.ok) {
            inputEl.value = '';
            showToast('Comment posted', 'success');
            await loadComments(selectedComplaintId);
        } else {
            showToast(data.error || 'Failed to post comment', 'error');
        }
    } catch (err) {
        showToast('Server connection failed', 'error');
    }
}

// Escalation Action
async function escalateComplaint() {
    if (!selectedComplaintId) return;
    if (!confirm("Are you sure you want to escalate this complaint to senior management? This action cannot be undone.")) return;
    
    try {
        const response = await fetch(`/api/complaints/${selectedComplaintId}/escalate`, {
            method: 'POST'
        });
        
        const data = await response.json();
        if (response.ok) {
            showToast(data.message, 'success');
            viewComplaintDetails(selectedComplaintId);
        } else {
            showToast(data.error || 'Escalation failed', 'error');
        }
    } catch (err) {
        showToast('Server connection failed', 'error');
    }
}

// Notifications Actions
async function loadNotifications() {
    try {
        const response = await fetch('/api/notifications');
        if (!response.ok) throw new Error("Failed to load notifications");
        const notifications = await response.json();
        
        const tbody = document.getElementById('notifications-tbody');
        if (!tbody) return;
        tbody.innerHTML = '';
        
        if (notifications.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="4" class="empty-state">
                        <div class="empty-icon">✉️</div>
                        <div>No notification logs found</div>
                    </td>
                </tr>
            `;
            return;
        }
        
        notifications.forEach(log => {
            const tr = document.createElement('tr');
            const formattedDate = new Date(log.sent_at).toLocaleString(undefined, {
                year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'
            });
            
            tr.innerHTML = `
                <td style="font-size: 0.85rem; color: var(--text-secondary);">${formattedDate}</td>
                <td><span style="font-weight: 500; font-size: 0.9rem; color: var(--text-primary);">${escapeHtml(log.recipient_email)}</span></td>
                <td style="font-weight: 600; color: var(--text-primary);">${escapeHtml(log.subject)}</td>
                <td style="font-size: 0.85rem; color: var(--text-secondary); white-space: pre-wrap; line-height: 1.4;">${escapeHtml(log.body)}</td>
            `;
            tbody.appendChild(tr);
        });
    } catch (err) {
        console.error("loadNotifications error:", err);
        showToast('Failed to load notification logs', 'error');
    }
}
