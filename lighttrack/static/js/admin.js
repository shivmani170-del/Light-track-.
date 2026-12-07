/* ==========================================================================
   LightTrack – Admin Dashboard Controller
   ========================================================================== */

(function () {
  "use strict";

  const state = {
    complaints: [],
    staff: [],
    analytics: null,
    notifications: [],
    unreadCount: 0,
    charts: {},
    faultMap: null,
    faultLayer: null,
    modalMiniMap: null,
  };

  function createColoredPin(color) {
    return L.divIcon({
      className: "lt-custom-pin",
      html: `<div style="width:18px;height:18px;border-radius:50%;background:${color};border:3px solid #fff;box-shadow:0 2px 8px rgba(0,0,0,0.45);"></div>`,
      iconSize: [18, 18],
      iconAnchor: [9, 9],
    });
  }

  function showSection(sectionId) {
    document.querySelectorAll(".admin-section").forEach((sec) => {
      sec.classList.toggle("d-none", sec.id !== sectionId);
    });
    document.querySelectorAll(".lt-sidebar-link").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.section === sectionId);
    });
    document.getElementById("adminSidebar")?.classList.remove("open");

    if (sectionId === "mapSection") {
      setTimeout(() => {
        renderFaultMap();
        state.faultMap?.invalidateSize();
      }, 120);
    } else if (sectionId === "analyticsSection") {
      renderAnalyticsCharts();
    }
  }

  async function fetchDashboardData() {
    try {
      const [compRes, staffRes, notifRes, analyticsRes] = await Promise.all([
        fetch("/api/admin/complaints"),
        fetch("/api/admin/staff"),
        fetch("/api/admin/notifications"),
        fetch("/api/admin/analytics"),
      ]);

      if ([compRes, staffRes, notifRes, analyticsRes].some((r) => r.status === 401)) {
        window.location.href = "/admin/login";
        return;
      }

      const compData = await compRes.json();
      const staffData = await staffRes.json();
      const notifData = await notifRes.json();
      const analyticsData = await analyticsRes.json();

      state.complaints = compData.complaints || [];
      state.staff = staffData.staff || [];
      state.notifications = notifData.notifications || [];
      state.unreadCount = notifData.unread_count || 0;
      state.analytics = analyticsData;

      populateAreaFilter();
      populateStaffDropdown();
      renderStats();
      renderOverviewRecent();
      renderComplaintsTable();
      renderStaffCards();
      renderNotifications();
      renderHotspots();
      renderOverviewCharts();
      renderAnalyticsCharts();
      if (!document.getElementById("mapSection").classList.contains("d-none")) {
        renderFaultMap();
      }
    } catch (_err) {
      window.LightTrackUI.showToast("Sync Error", "Unable to load admin dashboard data.", "danger");
    }
  }

  function renderStats() {
    const counts = state.analytics?.summary || {
      total: 0,
      pending: 0,
      in_progress: 0,
      resolved: 0,
      rejected: 0,
    };
    document.getElementById("statTotal").textContent = counts.total;
    document.getElementById("statPending").textContent = counts.pending;
    document.getElementById("statInProgress").textContent = counts.in_progress;
    document.getElementById("statResolved").textContent = counts.resolved;
    document.getElementById("statRejected").textContent = counts.rejected;
  }

  function populateAreaFilter() {
    const select = document.getElementById("filterArea");
    if (!select) return;
    const prev = select.value;
    const areas = [...new Set(state.complaints.map((c) => c.area_name))].sort();
    select.innerHTML = `<option value="">All Areas</option>` + areas.map((a) => `<option value="${window.LightTrackUI.escapeHtml(a)}">${window.LightTrackUI.escapeHtml(a)}</option>`).join("");
    select.value = prev;
  }

  function populateStaffDropdown() {
    const select = document.getElementById("editStaffId");
    if (!select) return;
    select.innerHTML = `<option value="">Unassigned</option>` + state.staff.map(
      (s) => `<option value="${s.id}">${window.LightTrackUI.escapeHtml(s.full_name)} (${window.LightTrackUI.escapeHtml(s.assigned_zone)})</option>`
    ).join("");
  }

  function getFilteredComplaints() {
    const search = (document.getElementById("filterSearch")?.value || "").trim().toLowerCase();
    const status = document.getElementById("filterStatus")?.value || "";
    const area = document.getElementById("filterArea")?.value || "";
    const dateFrom = document.getElementById("filterDateFrom")?.value || "";
    const dateTo = document.getElementById("filterDateTo")?.value || "";

    return state.complaints.filter((c) => {
      if (search) {
        const hay = `${c.complaint_code} ${c.reporter_name} ${c.area_name} ${c.category}`.toLowerCase();
        if (!hay.includes(search)) return false;
      }
      if (status && c.status !== status) return false;
      if (area && c.area_name !== area) return false;
      const createdDate = (c.created_at || "").slice(0, 10);
      if (dateFrom && createdDate < dateFrom) return false;
      if (dateTo && createdDate > dateTo) return false;
      return true;
    });
  }

  function renderOverviewRecent() {
    const tbody = document.getElementById("overviewRecentTable");
    if (!tbody) return;
    const rows = state.complaints.slice(0, 6);
    if (rows.length === 0) {
      tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted-lt py-4">No complaints logged yet.</td></tr>`;
      return;
    }
    tbody.innerHTML = rows
      .map(
        (c) => `
        <tr>
          <td class="fw-bold text-primary">${window.LightTrackUI.escapeHtml(c.complaint_code)}</td>
          <td>${window.LightTrackUI.escapeHtml(c.category)}</td>
          <td class="small">${window.LightTrackUI.escapeHtml(c.area_name)}</td>
          <td>${window.LightTrackUI.statusBadge(c.status)}</td>
          <td class="small">${c.staff_name ? window.LightTrackUI.escapeHtml(c.staff_name) : '<span class="text-muted-lt">Unassigned</span>'}</td>
          <td>
            <button class="btn btn-sm btn-outline-primary rounded-3" data-manage-id="${c.id}">
              <i class="bi bi-sliders"></i> Manage
            </button>
          </td>
        </tr>`
      )
      .join("");
  }

  function renderComplaintsTable() {
    const tbody = document.getElementById("complaintsTableBody");
    const emptyEl = document.getElementById("complaintsEmptyState");
    if (!tbody) return;

    const list = getFilteredComplaints();
    if (list.length === 0) {
      tbody.innerHTML = "";
      emptyEl.classList.remove("d-none");
      return;
    }

    emptyEl.classList.add("d-none");
    tbody.innerHTML = list
      .map((c) => {
        const photoUrl = c.photo_path ? `/media/${encodeURIComponent(c.photo_path.split("/").pop())}` : "";
        return `
        <tr>
          <td>
            <div class="fw-bold text-primary">${window.LightTrackUI.escapeHtml(c.complaint_code)}</div>
            <span class="badge bg-secondary-subtle text-secondary">${window.LightTrackUI.escapeHtml(c.priority)}</span>
          </td>
          <td>
            ${
              photoUrl
                ? `<img src="${photoUrl}" alt="Photo" class="rounded-3 border" style="width:58px;height:44px;object-fit:cover;cursor:pointer;" data-lightbox-src="${photoUrl}" data-lightbox-title="${window.LightTrackUI.escapeHtml(c.complaint_code)}">`
                : `<span class="small text-muted-lt">None</span>`
            }
          </td>
          <td>
            <div class="fw-semibold small">${window.LightTrackUI.escapeHtml(c.category)}</div>
            <div class="small text-muted-lt">${window.LightTrackUI.escapeHtml(c.reporter_name)} &bull; ${window.LightTrackUI.escapeHtml(c.mobile_number)}</div>
          </td>
          <td>
            <div class="small fw-medium">${window.LightTrackUI.escapeHtml(c.area_name)}</div>
            <div class="text-muted-lt font-monospace" style="font-size:0.74rem;">${Number(c.latitude).toFixed(4)}, ${Number(c.longitude).toFixed(4)}</div>
          </td>
          <td>${window.LightTrackUI.statusBadge(c.status)}</td>
          <td class="small">${c.staff_name ? window.LightTrackUI.escapeHtml(c.staff_name) : '<span class="text-muted-lt">Unassigned</span>'}</td>
          <td class="small text-muted-lt">${window.LightTrackUI.escapeHtml((c.created_at || "").slice(0, 16))}</td>
          <td>
            <div class="btn-group btn-group-sm">
              <button class="btn btn-outline-primary" data-manage-id="${c.id}" title="Edit / Assign">
                <i class="bi bi-pencil-square"></i>
              </button>
              <button class="btn btn-outline-danger" data-delete-id="${c.id}" data-delete-code="${window.LightTrackUI.escapeHtml(c.complaint_code)}" title="Delete">
                <i class="bi bi-trash"></i>
              </button>
            </div>
          </td>
        </tr>`;
      })
      .join("");
  }

  function openManageModal(complaintId) {
    const c = state.complaints.find((item) => Number(item.id) === Number(complaintId));
    if (!c) return;

    document.getElementById("editComplaintId").value = c.id;
    document.getElementById("modalComplaintCode").textContent = c.complaint_code;
    document.getElementById("modalComplaintSub").textContent = `${c.category} • ${c.area_name} • Reported by ${c.reporter_name} (${c.mobile_number})`;
    document.getElementById("modalComplaintDesc").textContent = c.description;
    document.getElementById("modalComplaintPhoto").src = c.photo_path ? `/media/${encodeURIComponent(c.photo_path.split("/").pop())}` : "";
    document.getElementById("editStatus").value = c.status;
    document.getElementById("editStaffId").value = c.assigned_staff_id || "";
    document.getElementById("editEtaDate").value = c.expected_resolution_date || "";
    document.getElementById("editRemarks").value = c.admin_remarks || "";

    const modalEl = document.getElementById("manageComplaintModal");
    const modal = bootstrap.Modal.getOrCreateInstance(modalEl);

    const onShown = () => {
      modalEl.removeEventListener("shown.bs.modal", onShown);
      const container = document.getElementById("modalComplaintMiniMap");
      if (state.modalMiniMap) {
        state.modalMiniMap.remove();
        state.modalMiniMap = null;
      }
      state.modalMiniMap = L.map(container).setView([c.latitude, c.longitude], 16);
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "&copy; OpenStreetMap",
      }).addTo(state.modalMiniMap);
      L.marker([c.latitude, c.longitude], {
        icon: createColoredPin(window.LightTrackUI.statusColor(c.status)),
      }).addTo(state.modalMiniMap);
      state.modalMiniMap.invalidateSize();
    };
    modalEl.addEventListener("shown.bs.modal", onShown);
    modal.show();
  }

  async function deleteComplaint(complaintId, complaintCode) {
    const confirmed = await window.LightTrackUI.confirmAction({
      title: "Delete Complaint",
      message: `Are you sure you want to permanently delete complaint ${complaintCode}? This removes its history and uploaded record.`,
      confirmText: "Delete Complaint",
      confirmClass: "btn-danger",
    });
    if (!confirmed) return;

    window.LightTrackUI.setLoading(true, "Deleting complaint...");
    try {
      const res = await fetch(`/api/admin/complaints/${complaintId}`, { method: "DELETE" });
      const data = await res.json();
      window.LightTrackUI.setLoading(false);
      if (!res.ok) {
        window.LightTrackUI.showToast("Delete Failed", data.error || "Could not delete complaint.", "danger");
        return;
      }
      bootstrap.Modal.getInstance(document.getElementById("manageComplaintModal"))?.hide();
      window.LightTrackUI.showToast("Deleted", `${complaintCode} removed.`, "success");
      await fetchDashboardData();
    } catch (_err) {
      window.LightTrackUI.setLoading(false);
      window.LightTrackUI.showToast("Error", "Network error while deleting complaint.", "danger");
    }
  }

  function renderFaultMap() {
    const mapEl = document.getElementById("adminFaultMap");
    if (!mapEl) return;
    const center = window.LIGHTTRACK_DEFAULT_CENTER || { lat: 19.076, lng: 72.8777 };

    if (!state.faultMap) {
      state.faultMap = L.map("adminFaultMap").setView([center.lat, center.lng], 13);
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "&copy; OpenStreetMap contributors",
        maxZoom: 19,
      }).addTo(state.faultMap);
      state.faultLayer = L.layerGroup().addTo(state.faultMap);
    }

    state.faultLayer.clearLayers();
    if (state.complaints.length === 0) return;

    const bounds = [];
    state.complaints.forEach((c) => {
      const marker = L.marker([c.latitude, c.longitude], {
        icon: createColoredPin(window.LightTrackUI.statusColor(c.status)),
      });
      marker.bindPopup(`
        <div style="min-width:225px;">
          <div class="d-flex justify-content-between align-items-center mb-1">
            <strong class="text-primary">${window.LightTrackUI.escapeHtml(c.complaint_code)}</strong>
            ${window.LightTrackUI.statusBadge(c.status)}
          </div>
          <div class="fw-semibold small">${window.LightTrackUI.escapeHtml(c.category)}</div>
          <div class="small text-muted mb-1">${window.LightTrackUI.escapeHtml(c.area_name)}</div>
          <div class="small mb-2">Staff: <strong>${c.staff_name ? window.LightTrackUI.escapeHtml(c.staff_name) : "Unassigned"}</strong></div>
          <button class="btn btn-sm btn-primary w-100 rounded-3" onclick="window.LightTrackAdminOpenManage(${c.id})">Manage Complaint</button>
        </div>
      `);
      state.faultLayer.addLayer(marker);
      bounds.push([c.latitude, c.longitude]);
    });
    state.faultMap.fitBounds(bounds, { padding: [32, 32], maxZoom: 14 });
  }

  window.LightTrackAdminOpenManage = openManageModal;

  function renderHotspots() {
    const container = document.getElementById("hotspotList");
    if (!container) return;
    const areas = state.analytics?.area_hotspots || [];
    if (areas.length === 0) {
      container.innerHTML = `<div class="small text-muted-lt">No area data available.</div>`;
      return;
    }
    container.innerHTML = areas
      .map(
        (a) => `
        <div class="p-3 rounded-3 border" style="background: var(--lt-surface-alt);">
          <div class="d-flex justify-content-between align-items-center mb-1">
            <span class="fw-semibold small">${window.LightTrackUI.escapeHtml(a.area_name)}</span>
            <span class="badge ${a.active_count >= 2 ? "bg-danger" : "bg-primary"} rounded-pill">${a.total_count} reports</span>
          </div>
          <div class="small text-muted-lt">${a.active_count} active &bull; ${a.resolved_count} resolved</div>
        </div>`
      )
      .join("");
  }

  function destroyChart(key) {
    if (state.charts[key]) {
      state.charts[key].destroy();
      delete state.charts[key];
    }
  }

  function chartTextColor() {
    return document.documentElement.getAttribute("data-theme") === "dark" ? "#CBD5E1" : "#475569";
  }

  function renderOverviewCharts() {
    if (!state.analytics) return;
    const textColor = chartTextColor();

    const trendCtx = document.getElementById("overviewTrendChart");
    if (trendCtx) {
      destroyChart("overviewTrend");
      state.charts.overviewTrend = new Chart(trendCtx, {
        type: "line",
        data: {
          labels: state.analytics.over_time.labels,
          datasets: [{
            label: "Complaints",
            data: state.analytics.over_time.values,
            borderColor: "#2563EB",
            backgroundColor: "rgba(37, 99, 235, 0.16)",
            fill: true,
            tension: 0.35,
            pointRadius: 4,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: {
            x: { ticks: { color: textColor } },
            y: { beginAtZero: true, ticks: { precision: 0, color: textColor } },
          },
        },
      });
    }

    const statusCtx = document.getElementById("overviewStatusChart");
    if (statusCtx) {
      destroyChart("overviewStatus");
      const s = state.analytics.summary;
      state.charts.overviewStatus = new Chart(statusCtx, {
        type: "doughnut",
        data: {
          labels: ["Resolved", "In Progress", "Pending", "Rejected"],
          datasets: [{
            data: [s.resolved, s.in_progress, s.pending, s.rejected],
            backgroundColor: ["#14B8A6", "#2563EB", "#FFC928", "#F04438"],
            borderWidth: 0,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          cutout: "65%",
          plugins: { legend: { position: "bottom", labels: { color: textColor } } },
        },
      });
    }
  }

  function renderAnalyticsCharts() {
    if (!state.analytics) return;
    const textColor = chartTextColor();

    const timeCtx = document.getElementById("analyticsTimeChart");
    if (timeCtx) {
      destroyChart("analyticsTime");
      state.charts.analyticsTime = new Chart(timeCtx, {
        type: "line",
        data: {
          labels: state.analytics.over_time.labels,
          datasets: [{
            label: "Complaints Received",
            data: state.analytics.over_time.values,
            borderColor: "#2563EB",
            backgroundColor: "rgba(37, 99, 235, 0.18)",
            fill: true,
            tension: 0.35,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { labels: { color: textColor } } },
          scales: {
            x: { ticks: { color: textColor } },
            y: { beginAtZero: true, ticks: { precision: 0, color: textColor } },
          },
        },
      });
    }

    const resCtx = document.getElementById("analyticsResolvedChart");
    if (resCtx) {
      destroyChart("analyticsResolved");
      const s = state.analytics.summary;
      state.charts.analyticsResolved = new Chart(resCtx, {
        type: "pie",
        data: {
          labels: ["Resolved", "Pending / Active", "Rejected"],
          datasets: [{
            data: [s.resolved, s.pending + s.in_progress, s.rejected],
            backgroundColor: ["#14B8A6", "#FFC928", "#F04438"],
            borderWidth: 0,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { position: "bottom", labels: { color: textColor } } },
        },
      });
    }

    const areaCtx = document.getElementById("analyticsAreaChart");
    if (areaCtx) {
      destroyChart("analyticsArea");
      state.charts.analyticsArea = new Chart(areaCtx, {
        type: "bar",
        data: {
          labels: state.analytics.by_area.labels,
          datasets: [{
            label: "Complaints",
            data: state.analytics.by_area.values,
            backgroundColor: "#2563EB",
            borderRadius: 8,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: {
            x: { ticks: { color: textColor } },
            y: { beginAtZero: true, ticks: { precision: 0, color: textColor } },
          },
        },
      });
    }

    const catCtx = document.getElementById("analyticsCategoryChart");
    if (catCtx) {
      destroyChart("analyticsCategory");
      state.charts.analyticsCategory = new Chart(catCtx, {
        type: "bar",
        data: {
          labels: state.analytics.by_category.labels,
          datasets: [{
            label: "Reports",
            data: state.analytics.by_category.values,
            backgroundColor: ["#14213D", "#FFC928", "#F04438", "#2563EB", "#14B8A6"],
            borderRadius: 8,
          }],
        },
        options: {
          indexAxis: "y",
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: {
            x: { beginAtZero: true, ticks: { precision: 0, color: textColor } },
            y: { ticks: { color: textColor } },
          },
        },
      });
    }
  }

  function renderStaffCards() {
    const grid = document.getElementById("staffCardsGrid");
    if (!grid) return;

    if (state.staff.length === 0) {
      grid.innerHTML = `<div class="col-12"><div class="lt-empty-state">No maintenance staff registered yet.</div></div>`;
      return;
    }

    grid.innerHTML = state.staff
      .map((s) => {
        const assignedTasks = state.complaints.filter((c) => Number(c.assigned_staff_id) === Number(s.id) && c.status !== "Resolved" && c.status !== "Rejected");
        const completedCount = state.complaints.filter((c) => Number(c.assigned_staff_id) === Number(s.id) && c.status === "Resolved").length;

        return `
        <div class="col-md-6 col-xl-4">
          <div class="lt-card p-4 h-100 d-flex flex-column">
            <div class="d-flex justify-content-between align-items-start mb-3">
              <div>
                <span class="badge bg-primary-subtle text-primary mb-1">${window.LightTrackUI.escapeHtml(s.staff_code)}</span>
                <h3 class="h6 fw-bold mb-0">${window.LightTrackUI.escapeHtml(s.full_name)}</h3>
                <div class="small text-muted-lt">${window.LightTrackUI.escapeHtml(s.specialty)}</div>
              </div>
              <select class="form-select form-select-sm w-auto" data-staff-status-id="${s.id}">
                <option value="Available" ${s.status === "Available" ? "selected" : ""}>Available</option>
                <option value="On Duty" ${s.status === "On Duty" ? "selected" : ""}>On Duty</option>
                <option value="Off Duty" ${s.status === "Off Duty" ? "selected" : ""}>Off Duty</option>
              </select>
            </div>

            <div class="small text-muted-lt mb-3">
              <div><i class="bi bi-geo-alt me-1"></i> ${window.LightTrackUI.escapeHtml(s.assigned_zone)}</div>
              <div><i class="bi bi-telephone me-1"></i> ${window.LightTrackUI.escapeHtml(s.phone)} &bull; ${window.LightTrackUI.escapeHtml(s.email)}</div>
            </div>

            <div class="row g-2 text-center mb-3">
              <div class="col-6">
                <div class="p-2 rounded-3" style="background: var(--lt-surface-alt);">
                  <div class="fw-bold fs-5 text-primary">${assignedTasks.length}</div>
                  <div class="text-muted-lt" style="font-size:0.75rem;">Active Tasks</div>
                </div>
              </div>
              <div class="col-6">
                <div class="p-2 rounded-3" style="background: var(--lt-surface-alt);">
                  <div class="fw-bold fs-5 text-success">${completedCount}</div>
                  <div class="text-muted-lt" style="font-size:0.75rem;">Completed</div>
                </div>
              </div>
            </div>

            <div class="mt-auto border-top pt-3">
              <div class="small fw-semibold mb-2">Assigned Active Work</div>
              ${
                assignedTasks.length > 0
                  ? assignedTasks.map((t) => `
                    <div class="d-flex justify-content-between align-items-center mb-2 small">
                      <span><strong>${window.LightTrackUI.escapeHtml(t.complaint_code)}</strong> (${window.LightTrackUI.escapeHtml(t.status)})</span>
                      <button class="btn btn-xs btn-outline-primary py-0 px-2 rounded-3" data-manage-id="${t.id}">Update</button>
                    </div>`).join("")
                  : `<div class="small text-muted-lt">No active tasks assigned.</div>`
              }
            </div>
          </div>
        </div>`;
      })
      .join("");
  }

  function renderNotifications() {
    const badge = document.getElementById("adminNotifBadge");
    const sideBadge = document.getElementById("sidebarNotifBadge");
    const dropList = document.getElementById("adminNotifDropdownList");
    const pageList = document.getElementById("adminNotificationsList");

    [badge, sideBadge].forEach((b) => {
      if (!b) return;
      b.textContent = state.unreadCount;
      b.classList.toggle("d-none", state.unreadCount === 0);
    });

    const items = state.notifications;
    if (dropList) {
      dropList.innerHTML = items.length === 0
        ? `<div class="p-3 text-center small text-muted-lt">No notifications.</div>`
        : items.slice(0, 6).map((n) => `
          <div class="p-3 border-bottom ${n.is_read ? "opacity-75" : ""}">
            <div class="d-flex justify-content-between align-items-center mb-1">
              <span class="fw-semibold small">${window.LightTrackUI.escapeHtml(n.title)}</span>
              ${!n.is_read ? `<span class="badge bg-primary">New</span>` : ""}
            </div>
            <div class="small text-muted-lt">${window.LightTrackUI.escapeHtml(n.message)}</div>
            <div class="text-muted-lt mt-1" style="font-size:0.72rem;">${window.LightTrackUI.escapeHtml(n.created_at)}</div>
          </div>`).join("");
    }

    if (pageList) {
      if (items.length === 0) {
        pageList.innerHTML = `<div class="lt-empty-state">No notifications yet.</div>`;
        return;
      }
      pageList.innerHTML = items.map((n) => `
        <div class="p-3 rounded-3 border d-flex flex-wrap justify-content-between align-items-center gap-2 ${n.is_read ? "" : "border-primary"}" style="background: var(--lt-surface-alt);">
          <div>
            <div class="d-flex align-items-center gap-2 mb-1">
              <span class="fw-bold small">${window.LightTrackUI.escapeHtml(n.title)}</span>
              ${n.complaint_code ? `<span class="badge bg-primary-subtle text-primary">${window.LightTrackUI.escapeHtml(n.complaint_code)}</span>` : ""}
              ${!n.is_read ? `<span class="badge bg-danger">Unread</span>` : ""}
            </div>
            <div class="small text-muted-lt">${window.LightTrackUI.escapeHtml(n.message)}</div>
            <div class="text-muted-lt mt-1" style="font-size:0.74rem;">${window.LightTrackUI.escapeHtml(n.created_at)}</div>
          </div>
          <div class="d-flex gap-2">
            ${!n.is_read ? `<button class="btn btn-sm btn-outline-primary rounded-3" data-mark-read-id="${n.id}">Mark Read</button>` : ""}
          </div>
        </div>`).join("");
    }
  }

  async function markNotificationsRead(notifId = null) {
    const url = notifId ? `/api/admin/notifications/${notifId}/read` : "/api/admin/notifications/read-all";
    await fetch(url, { method: "POST" });
    await fetchDashboardData();
  }

  function bindEvents() {
    document.querySelectorAll(".lt-sidebar-link").forEach((btn) => {
      btn.addEventListener("click", () => showSection(btn.dataset.section));
    });
    document.querySelectorAll("[data-jump-section]").forEach((btn) => {
      btn.addEventListener("click", () => showSection(btn.dataset.jumpSection));
    });

    document.getElementById("openSidebarBtn")?.addEventListener("click", () => {
      document.getElementById("adminSidebar")?.classList.add("open");
    });
    document.getElementById("closeSidebarBtn")?.addEventListener("click", () => {
      document.getElementById("adminSidebar")?.classList.remove("open");
    });

    ["filterSearch", "filterStatus", "filterArea", "filterDateFrom", "filterDateTo"].forEach((id) => {
      document.getElementById(id)?.addEventListener("input", renderComplaintsTable);
      document.getElementById(id)?.addEventListener("change", renderComplaintsTable);
    });

    document.getElementById("resetFiltersBtn")?.addEventListener("click", () => {
      ["filterSearch", "filterStatus", "filterArea", "filterDateFrom", "filterDateTo"].forEach((id) => {
        const el = document.getElementById(id);
        if (el) el.value = "";
      });
      renderComplaintsTable();
    });

    document.getElementById("exportFilteredCsvBtn")?.addEventListener("click", () => {
      const params = new URLSearchParams({
        search: document.getElementById("filterSearch")?.value || "",
        status: document.getElementById("filterStatus")?.value || "",
        area: document.getElementById("filterArea")?.value || "",
        date_from: document.getElementById("filterDateFrom")?.value || "",
        date_to: document.getElementById("filterDateTo")?.value || "",
      });
      window.location.href = `/admin/export-csv?${params.toString()}`;
    });

    // Delegated table & card actions
    document.addEventListener("click", (e) => {
      const manageBtn = e.target.closest("[data-manage-id]");
      if (manageBtn) {
        openManageModal(manageBtn.dataset.manageId);
        return;
      }

      const delBtn = e.target.closest("[data-delete-id]");
      if (delBtn) {
        deleteComplaint(delBtn.dataset.deleteId, delBtn.dataset.deleteCode);
        return;
      }

      const img = e.target.closest("[data-lightbox-src]");
      if (img) {
        document.getElementById("lightboxTitle").textContent = img.dataset.lightboxTitle || "Streetlight Photo";
        document.getElementById("lightboxImage").src = img.dataset.lightboxSrc;
        bootstrap.Modal.getOrCreateInstance(document.getElementById("photoLightboxModal")).show();
        return;
      }

      const readBtn = e.target.closest("[data-mark-read-id]");
      if (readBtn) {
        markNotificationsRead(readBtn.dataset.markReadId);
      }
    });

    // Save complaint updates
    document.getElementById("updateComplaintForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = document.getElementById("editComplaintId").value;
      const payload = {
        status: document.getElementById("editStatus").value,
        assigned_staff_id: document.getElementById("editStaffId").value || null,
        expected_resolution_date: document.getElementById("editEtaDate").value || null,
        admin_remarks: document.getElementById("editRemarks").value.trim(),
      };

      window.LightTrackUI.setLoading(true, "Saving complaint update...");
      try {
        const res = await fetch(`/api/admin/complaints/${id}`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        window.LightTrackUI.setLoading(false);
        if (!res.ok) {
          window.LightTrackUI.showToast("Update Failed", data.error || "Could not update complaint.", "danger");
          return;
        }
        bootstrap.Modal.getInstance(document.getElementById("manageComplaintModal"))?.hide();
        window.LightTrackUI.showToast("Complaint Updated", `${data.complaint.complaint_code} is now ${data.complaint.status}.`, "success");
        await fetchDashboardData();
      } catch (_err) {
        window.LightTrackUI.setLoading(false);
        window.LightTrackUI.showToast("Error", "Network error updating complaint.", "danger");
      }
    });

    document.getElementById("modalDeleteComplaintBtn")?.addEventListener("click", () => {
      const id = document.getElementById("editComplaintId").value;
      const code = document.getElementById("modalComplaintCode").textContent;
      deleteComplaint(id, code);
    });

    // Add Staff Form
    document.getElementById("addStaffForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const form = e.target;
      const payload = Object.fromEntries(new FormData(form).entries());
      window.LightTrackUI.setLoading(true, "Adding staff member...");
      try {
        const res = await fetch("/api/admin/staff", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        window.LightTrackUI.setLoading(false);
        if (!res.ok) {
          window.LightTrackUI.showToast("Error", data.error || "Could not add staff.", "danger");
          return;
        }
        form.reset();
        bootstrap.Modal.getInstance(document.getElementById("addStaffModal"))?.hide();
        window.LightTrackUI.showToast("Staff Added", `${data.staff.full_name} added to maintenance roster.`, "success");
        await fetchDashboardData();
      } catch (_err) {
        window.LightTrackUI.setLoading(false);
      }
    });

    // Staff availability change
    document.addEventListener("change", async (e) => {
      const select = e.target.closest("[data-staff-status-id]");
      if (!select) return;
      const staffId = select.dataset.staffStatusId;
      await fetch(`/api/admin/staff/${staffId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: select.value }),
      });
      window.LightTrackUI.showToast("Staff Status Updated", `Technician marked as ${select.value}.`, "info");
      await fetchDashboardData();
    });

    document.getElementById("markAllReadDropdownBtn")?.addEventListener("click", () => markNotificationsRead(null));
    document.getElementById("markAllReadPageBtn")?.addEventListener("click", () => markNotificationsRead(null));

    // Admin password update
    document.getElementById("adminPasswordForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const form = e.target;
      const payload = Object.fromEntries(new FormData(form).entries());
      const res = await fetch("/api/admin/change-password", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) {
        window.LightTrackUI.showToast("Password Error", data.error || "Unable to update password.", "danger");
        return;
      }
      form.reset();
      window.LightTrackUI.showToast("Password Updated", "Administrator password updated securely.", "success");
    });

    window.addEventListener("lighttrack:themechange", () => {
      renderOverviewCharts();
      renderAnalyticsCharts();
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    bindEvents();
    fetchDashboardData();
  });
})();
