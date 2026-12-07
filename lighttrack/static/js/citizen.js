/* ==========================================================================
   LightTrack – Citizen Homepage Map & Report Fault Page Interactions
   ========================================================================== */

(function () {
  "use strict";

  function createColoredMarkerIcon(color) {
    return L.divIcon({
      className: "lt-custom-pin",
      html: `<div style="width:18px;height:18px;border-radius:50%;background:${color};border:3px solid #fff;box-shadow:0 2px 8px rgba(0,0,0,0.45);"></div>`,
      iconSize: [18, 18],
      iconAnchor: [9, 9],
    });
  }

  function initCitizenHomeMap() {
    const mapEl = document.getElementById("citizenMap");
    if (!mapEl) return;

    const center = window.LIGHTTRACK_DEFAULT_CENTER || { lat: 19.076, lng: 72.8777 };
    const complaints = window.LIGHTTRACK_MAP_COMPLAINTS || [];

    const map = L.map("citizenMap").setView([center.lat, center.lng], 13);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 19,
    }).addTo(map);

    if (complaints.length > 0) {
      const bounds = [];
      complaints.forEach((c) => {
        const color = window.LightTrackUI.statusColor(c.status);
        const marker = L.marker([c.latitude, c.longitude], {
          icon: createColoredMarkerIcon(color),
        }).addTo(map);

        marker.bindPopup(`
          <div style="min-width: 210px;">
            <div class="fw-bold text-primary mb-1">${window.LightTrackUI.escapeHtml(c.complaint_code)}</div>
            <div class="fw-semibold small mb-1">${window.LightTrackUI.escapeHtml(c.category)}</div>
            <div class="small text-muted mb-2">${window.LightTrackUI.escapeHtml(c.area_name)}</div>
            <div class="d-flex justify-content-between align-items-center">
              ${window.LightTrackUI.statusBadge(c.status)}
              <a href="/track/${encodeURIComponent(c.complaint_code)}" class="small fw-semibold ms-2">Track &rarr;</a>
            </div>
          </div>
        `);
        bounds.push([c.latitude, c.longitude]);
      });
      map.fitBounds(bounds, { padding: [35, 35], maxZoom: 14 });
    }
  }

  function initReportFaultPage() {
    const form = document.getElementById("reportFaultForm");
    if (!form) return;

    const defaultCenter = window.LIGHTTRACK_DEFAULT_CENTER || { lat: 19.076, lng: 72.8777 };
    const latInput = document.getElementById("latitudeInput");
    const lngInput = document.getElementById("longitudeInput");
    const gpsBanner = document.getElementById("gpsStatusBanner");
    const detectBtn = document.getElementById("detectGpsBtn");

    // Initialize interactive picker map
    const map = L.map("reportPickerMap").setView([defaultCenter.lat, defaultCenter.lng], 14);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 19,
    }).addTo(map);

    const marker = L.marker([defaultCenter.lat, defaultCenter.lng], {
      draggable: true,
    }).addTo(map);

    function setCoordinates(lat, lng, panMap = true) {
      const cleanLat = Number(lat).toFixed(6);
      const cleanLng = Number(lng).toFixed(6);
      latInput.value = cleanLat;
      lngInput.value = cleanLng;
      marker.setLatLng([Number(cleanLat), Number(cleanLng)]);
      if (panMap) {
        map.setView([Number(cleanLat), Number(cleanLng)], 16);
      }
    }

    setCoordinates(defaultCenter.lat, defaultCenter.lng, false);

    marker.on("dragend", () => {
      const pos = marker.getLatLng();
      setCoordinates(pos.lat, pos.lng, false);
      gpsBanner.className = "alert alert-success py-2 px-3 small rounded-3 mb-3 d-flex align-items-center gap-2";
      gpsBanner.innerHTML = `<i class="bi bi-pin-map-fill"></i><span>Pin adjusted manually to ${pos.lat.toFixed(6)}, ${pos.lng.toFixed(6)}.</span>`;
    });

    map.on("click", (e) => {
      setCoordinates(e.latlng.lat, e.latlng.lng, false);
      gpsBanner.className = "alert alert-success py-2 px-3 small rounded-3 mb-3 d-flex align-items-center gap-2";
      gpsBanner.innerHTML = `<i class="bi bi-pin-map-fill"></i><span>Location pinned at ${e.latlng.lat.toFixed(6)}, ${e.latlng.lng.toFixed(6)}.</span>`;
    });

    [latInput, lngInput].forEach((inp) => {
      inp.addEventListener("change", () => {
        const lat = parseFloat(latInput.value);
        const lng = parseFloat(lngInput.value);
        if (!Number.isNaN(lat) && !Number.isNaN(lng) && lat >= -90 && lat <= 90 && lng >= -180 && lng <= 180) {
          setCoordinates(lat, lng, true);
        }
      });
    });

    function runGeolocation(userTriggered = false) {
      if (!navigator.geolocation) {
        gpsBanner.className = "alert alert-warning py-2 px-3 small rounded-3 mb-3 d-flex align-items-center gap-2";
        gpsBanner.innerHTML = `<i class="bi bi-exclamation-triangle-fill"></i><span>Browser geolocation unavailable. Please click or drag the map pin manually.</span>`;
        return;
      }
      if (userTriggered) {
        detectBtn.disabled = true;
        detectBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-1"></span> Locating...`;
      }
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          setCoordinates(pos.coords.latitude, pos.coords.longitude, true);
          gpsBanner.className = "alert alert-success py-2 px-3 small rounded-3 mb-3 d-flex align-items-center gap-2";
          gpsBanner.innerHTML = `<i class="bi bi-check-circle-fill"></i><span>GPS detected (&plusmn;${Math.round(pos.coords.accuracy)}m). Drag the marker if you need to fine-tune the pole location.</span>`;
          if (userTriggered) {
            detectBtn.disabled = false;
            detectBtn.innerHTML = `<i class="bi bi-geo-fill me-1"></i> Detect My GPS`;
            window.LightTrackUI.showToast("GPS Updated", "Coordinates captured from your device.", "success");
          }
        },
        () => {
          gpsBanner.className = "alert alert-warning py-2 px-3 small rounded-3 mb-3 d-flex align-items-center gap-2";
          gpsBanner.innerHTML = `<i class="bi bi-info-circle-fill"></i><span>GPS permission declined or unavailable. Click anywhere on the map or drag the marker to set coordinates.</span>`;
          if (userTriggered) {
            detectBtn.disabled = false;
            detectBtn.innerHTML = `<i class="bi bi-geo-fill me-1"></i> Detect My GPS`;
          }
        },
        { enableHighAccuracy: true, timeout: 8000, maximumAge: 30000 }
      );
    }

    detectBtn.addEventListener("click", () => runGeolocation(true));
    runGeolocation(false);

    // Drag & Drop Image Upload + Validation + Preview
    const dropzone = document.getElementById("uploadDropzone");
    const fileInput = document.getElementById("faultPhoto");
    const placeholder = document.getElementById("dropzonePlaceholder");
    const previewWrap = document.getElementById("photoPreviewWrap");
    const previewImg = document.getElementById("photoPreviewImg");
    const fileNameLabel = document.getElementById("photoFileName");
    const removePhotoBtn = document.getElementById("removePhotoBtn");
    const photoError = document.getElementById("photoError");
    const allowedTypes = ["image/png", "image/jpeg", "image/webp"];
    const maxBytes = 5 * 1024 * 1024;

    function handleFileSelection(file) {
      photoError.classList.add("d-none");
      if (!file) return;

      if (!allowedTypes.includes(file.type)) {
        photoError.textContent = "Unsupported format. Please choose a PNG, JPG, JPEG, or WEBP image.";
        photoError.classList.remove("d-none");
        fileInput.value = "";
        return;
      }
      if (file.size > maxBytes) {
        photoError.textContent = "Image exceeds the 5 MB file size limit.";
        photoError.classList.remove("d-none");
        fileInput.value = "";
        return;
      }

      const reader = new FileReader();
      reader.onload = (ev) => {
        previewImg.src = ev.target.result;
        fileNameLabel.textContent = `${file.name} (${(file.size / 1024).toFixed(0)} KB)`;
        placeholder.classList.add("d-none");
        previewWrap.classList.remove("d-none");
      };
      reader.readAsDataURL(file);
    }

    dropzone.addEventListener("click", (e) => {
      if (e.target.closest("#removePhotoBtn")) return;
      fileInput.click();
    });

    dropzone.addEventListener("dragover", (e) => {
      e.preventDefault();
      dropzone.classList.add("dragover");
    });
    dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
    dropzone.addEventListener("drop", (e) => {
      e.preventDefault();
      dropzone.classList.remove("dragover");
      if (e.dataTransfer.files && e.dataTransfer.files[0]) {
        fileInput.files = e.dataTransfer.files;
        handleFileSelection(e.dataTransfer.files[0]);
      }
    });

    fileInput.addEventListener("change", () => {
      if (fileInput.files && fileInput.files[0]) {
        handleFileSelection(fileInput.files[0]);
      }
    });

    removePhotoBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      fileInput.value = "";
      previewImg.src = "";
      previewWrap.classList.add("d-none");
      placeholder.classList.remove("d-none");
    });

    // Form submission
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      photoError.classList.add("d-none");

      if (!form.checkValidity()) {
        form.classList.add("was-validated");
        if (!fileInput.files || !fileInput.files[0]) {
          photoError.classList.remove("d-none");
        }
        window.LightTrackUI.showToast("Check Form Fields", "Please complete all required fields and upload a photo.", "warning");
        return;
      }

      if (!fileInput.files || !fileInput.files[0]) {
        photoError.classList.remove("d-none");
        return;
      }

      const formData = new FormData(form);
      window.LightTrackUI.setLoading(true, "Uploading photo & registering complaint...");

      try {
        const res = await fetch("/api/complaints", {
          method: "POST",
          body: formData,
        });
        const data = await res.json();
        window.LightTrackUI.setLoading(false);

        if (!res.ok) {
          window.LightTrackUI.showToast("Submission Failed", data.error || "Unable to register complaint.", "danger");
          return;
        }

        const c = data.complaint;
        window.LightTrackUI.showToast("Report Submitted!", `Complaint ${c.complaint_code} registered successfully.`, "success");

        document.getElementById("receiptComplaintCode").textContent = c.complaint_code;
        document.getElementById("receiptTrackLink").href = `/track/${encodeURIComponent(c.complaint_code)}`;
        document.getElementById("receiptDetailsGrid").innerHTML = `
          <div class="col-md-6"><strong>Citizen:</strong> ${window.LightTrackUI.escapeHtml(c.reporter_name)}</div>
          <div class="col-md-6"><strong>Mobile:</strong> ${window.LightTrackUI.escapeHtml(c.mobile_number)}</div>
          <div class="col-md-6"><strong>Category:</strong> ${window.LightTrackUI.escapeHtml(c.category)}</div>
          <div class="col-md-6"><strong>Area:</strong> ${window.LightTrackUI.escapeHtml(c.area_name)}</div>
          <div class="col-md-6"><strong>GPS:</strong> ${Number(c.latitude).toFixed(6)}, ${Number(c.longitude).toFixed(6)}</div>
          <div class="col-md-6"><strong>Status:</strong> ${window.LightTrackUI.statusBadge(c.status)}</div>
          <div class="col-12"><strong>Description:</strong> ${window.LightTrackUI.escapeHtml(c.description)}</div>
        `;

        const modal = new bootstrap.Modal(document.getElementById("reportSuccessModal"));
        modal.show();
        form.reset();
        form.classList.remove("was-validated");
        previewWrap.classList.add("d-none");
        placeholder.classList.remove("d-none");
        setCoordinates(defaultCenter.lat, defaultCenter.lng, false);
      } catch (_err) {
        window.LightTrackUI.setLoading(false);
        window.LightTrackUI.showToast("Network Error", "Could not reach the server. Please try again.", "danger");
      }
    });

    const copyBtn = document.getElementById("copyComplaintIdBtn");
    if (copyBtn) {
      copyBtn.addEventListener("click", async () => {
        const code = document.getElementById("receiptComplaintCode").textContent.trim();
        try {
          await navigator.clipboard.writeText(code);
          window.LightTrackUI.showToast("Copied", `${code} copied to clipboard.`, "success");
        } catch (_err) {
          window.LightTrackUI.showToast("Complaint ID", code, "info");
        }
      });
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    initCitizenHomeMap();
    initReportFaultPage();
  });
})();
