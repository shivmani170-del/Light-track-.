/* ==========================================================================
   LightTrack – Complaint Tracking Page Interactions
   ========================================================================== */

(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", () => {
    const searchForm = document.getElementById("trackSearchForm");
    const codeInput = document.getElementById("trackCodeInput");
    if (searchForm && codeInput) {
      searchForm.addEventListener("submit", (e) => {
        e.preventDefault();
        const code = codeInput.value.trim().toUpperCase();
        if (!code) return;
        window.location.href = `/track/${encodeURIComponent(code)}`;
      });
    }

    const mapEl = document.getElementById("trackDetailMap");
    const complaint = window.LIGHTTRACK_TRACK_COMPLAINT;
    if (mapEl && complaint) {
      const lat = Number(complaint.latitude);
      const lng = Number(complaint.longitude);
      const map = L.map("trackDetailMap").setView([lat, lng], 16);
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "&copy; OpenStreetMap contributors",
        maxZoom: 19,
      }).addTo(map);

      const color = window.LightTrackUI.statusColor(complaint.status);
      const icon = L.divIcon({
        className: "lt-custom-pin",
        html: `<div style="width:20px;height:20px;border-radius:50%;background:${color};border:3px solid #fff;box-shadow:0 2px 10px rgba(0,0,0,0.45);"></div>`,
        iconSize: [20, 20],
        iconAnchor: [10, 10],
      });
      L.marker([lat, lng], { icon })
        .addTo(map)
        .bindPopup(`<strong>${window.LightTrackUI.escapeHtml(complaint.complaint_code)}</strong><br>${window.LightTrackUI.escapeHtml(complaint.area_name)}`)
        .openPopup();
    }
  });
})();
