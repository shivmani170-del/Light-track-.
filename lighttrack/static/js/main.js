/* ==========================================================================
   LightTrack – Shared UI Helpers (Dark Mode, Toasts, Modals, Notifications)
   ========================================================================== */

(function () {
  "use strict";

  const THEME_KEY = "lighttrack_theme";

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem(THEME_KEY, theme);
    document.querySelectorAll("[data-theme-toggle] i").forEach((icon) => {
      icon.className = theme === "dark" ? "bi bi-sun-fill text-warning" : "bi bi-moon-stars-fill";
    });
    window.dispatchEvent(new CustomEvent("lighttrack:themechange", { detail: { theme } }));
  }

  function initTheme() {
    const saved = localStorage.getItem(THEME_KEY) || "light";
    applyTheme(saved);
    document.querySelectorAll("[data-theme-toggle]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const current = document.documentElement.getAttribute("data-theme") || "light";
        applyTheme(current === "dark" ? "light" : "dark");
      });
    });
  }

  window.LightTrackUI = {
    showToast(title, message, type = "info") {
      const container = document.getElementById("ltToastContainer");
      if (!container) return;

      const palette = {
        success: { bg: "#14B8A6", icon: "bi-check-circle-fill" },
        danger: { bg: "#F04438", icon: "bi-exclamation-octagon-fill" },
        warning: { bg: "#F59E0B", icon: "bi-exclamation-triangle-fill" },
        info: { bg: "#2563EB", icon: "bi-info-circle-fill" },
      };
      const cfg = palette[type] || palette.info;

      const toastEl = document.createElement("div");
      toastEl.className = "toast align-items-center border-0 shadow-lg mb-2";
      toastEl.setAttribute("role", "alert");
      toastEl.style.borderRadius = "14px";
      toastEl.style.overflow = "hidden";
      toastEl.innerHTML = `
        <div class="d-flex align-items-start p-3" style="background: var(--lt-surface); color: var(--lt-text); border-left: 5px solid ${cfg.bg};">
          <i class="bi ${cfg.icon} fs-5 me-2 mt-1" style="color: ${cfg.bg};"></i>
          <div class="flex-grow-1">
            <div class="fw-semibold small">${escapeHtml(title)}</div>
            <div class="small text-muted-lt">${escapeHtml(message)}</div>
          </div>
          <button type="button" class="btn-close ms-2" data-bs-dismiss="toast" aria-label="Close"></button>
        </div>
      `;
      container.appendChild(toastEl);
      const toast = new bootstrap.Toast(toastEl, { delay: 4800 });
      toast.show();
      toastEl.addEventListener("hidden.bs.toast", () => toastEl.remove());
    },

    setLoading(show, text = "Processing request...") {
      const overlay = document.getElementById("ltLoadingOverlay");
      const label = document.getElementById("ltLoadingText");
      if (!overlay) return;
      if (label) label.textContent = text;
      overlay.classList.toggle("show", Boolean(show));
    },

    confirmAction({ title = "Confirm Action", message = "Are you sure?", confirmText = "Confirm", confirmClass = "btn-danger" }) {
      return new Promise((resolve) => {
        const modalEl = document.getElementById("ltConfirmModal");
        if (!modalEl) {
          resolve(window.confirm(message));
          return;
        }
        document.getElementById("ltConfirmTitle").textContent = title;
        document.getElementById("ltConfirmMessage").textContent = message;
        const okBtn = document.getElementById("ltConfirmOkBtn");
        okBtn.textContent = confirmText;
        okBtn.className = `btn ${confirmClass} px-4`;

        const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
        let resolved = false;

        const onOk = () => {
          resolved = true;
          cleanup();
          modal.hide();
          resolve(true);
        };
        const onHide = () => {
          cleanup();
          if (!resolved) resolve(false);
        };
        const cleanup = () => {
          okBtn.removeEventListener("click", onOk);
          modalEl.removeEventListener("hidden.bs.modal", onHide);
        };

        okBtn.addEventListener("click", onOk);
        modalEl.addEventListener("hidden.bs.modal", onHide);
        modal.show();
      });
    },

    statusBadge(status) {
      const map = {
        Submitted: { cls: "badge-submitted", icon: "bi-send-fill" },
        "Under Review": { cls: "badge-under-review", icon: "bi-eye-fill" },
        Assigned: { cls: "badge-assigned", icon: "bi-person-check-fill" },
        "In Progress": { cls: "badge-in-progress", icon: "bi-tools" },
        Resolved: { cls: "badge-resolved", icon: "bi-check-circle-fill" },
        Rejected: { cls: "badge-rejected", icon: "bi-x-circle-fill" },
      };
      const cfg = map[status] || { cls: "badge-submitted", icon: "bi-circle-fill" };
      return `<span class="lt-badge ${cfg.cls}"><i class="bi ${cfg.icon}"></i> ${escapeHtml(status)}</span>`;
    },

    statusColor(status) {
      const colors = {
        Submitted: "#2563EB",
        "Under Review": "#FFC928",
        Assigned: "#6366F1",
        "In Progress": "#F59E0B",
        Resolved: "#14B8A6",
        Rejected: "#F04438",
      };
      return colors[status] || "#2563EB";
    },

    escapeHtml,
  };

  function escapeHtml(value) {
    if (value === null || value === undefined) return "";
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  async function initNotificationDropdown() {
    const badge = document.getElementById("citizenNotifCount");
    const list = document.getElementById("citizenNotifList");
    if (!badge || !list) return;

    try {
      const res = await fetch("/api/notifications?limit=6");
      if (!res.ok) return;
      const data = await res.json();
      const items = data.notifications || [];
      const unread = data.unread_count || 0;
      badge.textContent = unread;
      badge.classList.toggle("d-none", unread === 0);

      if (items.length === 0) {
        list.innerHTML = `<div class="p-3 text-center small text-muted-lt">No recent notifications.</div>`;
        return;
      }

      list.innerHTML = items
        .map(
          (n) => `
          <a href="${n.complaint_code ? `/track/${encodeURIComponent(n.complaint_code)}` : "#"}" class="dropdown-item py-2 px-3 border-bottom text-wrap">
            <div class="d-flex justify-content-between align-items-center mb-1">
              <span class="fw-semibold small">${escapeHtml(n.title)}</span>
              <span class="badge bg-light text-dark border ms-2">${escapeHtml(n.complaint_code || "System")}</span>
            </div>
            <div class="small text-muted-lt">${escapeHtml(n.message)}</div>
            <div class="text-muted-lt mt-1" style="font-size: 0.72rem;">${escapeHtml(n.created_at)}</div>
          </a>`
        )
        .join("");
    } catch (_err) {
      // Non-critical UI enhancement
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    initTheme();
    initNotificationDropdown();

    // Render flashed Flask messages as interactive toasts
    document.querySelectorAll("[data-flash-message]").forEach((el) => {
      window.LightTrackUI.showToast(
        el.dataset.flashCategory === "danger" ? "Attention" : "LightTrack Notice",
        el.dataset.flashMessage,
        el.dataset.flashCategory || "info"
      );
    });
  });
})();
