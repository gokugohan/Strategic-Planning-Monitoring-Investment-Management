"use client";

import { useEffect, useState, useRef } from "react";
import { apiFetch, apiUpload } from "@/lib/api";
import { useSettings, type SystemSettings } from "@/lib/settings";
import { useI18n } from "@/lib/i18n";

export default function PortalSettingsPage() {
  const { t } = useI18n();
  const { settings, reloadSettings } = useSettings();
  const [name, setName] = useState(settings.portal_name);
  const [shortName, setShortName] = useState(settings.portal_short_name);
  const [tagline, setTagline] = useState(settings.portal_tagline);
  const [institution, setInstitution] = useState(settings.institution);
  const [supportEmail, setSupportEmail] = useState(settings.support_email || "");
  const [maintenanceMode, setMaintenanceMode] = useState(settings.maintenance_mode);
  const [logoFile, setLogoFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(settings.logo);
  const [faviconFile, setFaviconFile] = useState<File | null>(null);
  const [faviconPreview, setFaviconPreview] = useState<string | null>(settings.favicon);
  const [busy, setBusy] = useState(false);
  const [success, setSuccess] = useState(false);
  const [error, setError] = useState("");
  const fileInputRef = useRef<HTMLInputElement>(null);
  const faviconInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setName(settings.portal_name);
    setShortName(settings.portal_short_name);
    setTagline(settings.portal_tagline);
    setInstitution(settings.institution);
    setSupportEmail(settings.support_email || "");
    setMaintenanceMode(settings.maintenance_mode);
    setPreview(settings.logo);
    setFaviconPreview(settings.favicon);
  }, [settings]);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      const file = e.target.files[0];
      setLogoFile(file);
      setPreview(URL.createObjectURL(file));
    }
  };

  const handleRemoveLogo = () => {
    setLogoFile(null);
    setPreview(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const handleFaviconChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      const file = e.target.files[0];
      setFaviconFile(file);
      setFaviconPreview(URL.createObjectURL(file));
    }
  };

  const handleRemoveFavicon = () => {
    setFaviconFile(null);
    setFaviconPreview(null);
    if (faviconInputRef.current) faviconInputRef.current.value = "";
  };

  async function onSave(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setSuccess(false);

    try {
      const formData = new FormData();
      formData.append("portal_name", name);
      formData.append("portal_short_name", shortName);
      formData.append("portal_tagline", tagline);
      formData.append("institution", institution);
      formData.append("support_email", supportEmail);
      formData.append("maintenance_mode", maintenanceMode ? "True" : "False");
      
      if (logoFile) {
        formData.append("logo", logoFile);
      } else if (preview === null) {
        formData.append("logo", ""); 
      }

      if (faviconFile) {
        formData.append("favicon", faviconFile);
      } else if (faviconPreview === null) {
        formData.append("favicon", ""); 
      }

      await apiUpload("/api/portal/settings/", formData, "PUT");

      await reloadSettings();
      setSuccess(true);
      setTimeout(() => setSuccess(false), 3000);
    } catch (err) {
      console.error(err);
      setError("Failed to save settings. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="container-fluid p-0">
      <div className="d-flex justify-content-between align-items-end mb-4">
        <div>
          <h1 className="h3 fw-bold text-dark mb-1">Portal Settings</h1>
          <p className="text-muted mb-0">Configure the global appearance and identity of your SPIMIS instance.</p>
        </div>
      </div>
      
      <div className="row g-4 justify-content-center">
        <div className="col-lg-9">
          <div className="card shadow-sm border-0 rounded-4">
            <div className="card-header bg-white border-bottom-0 pt-4 pb-0 px-4">
              <h5 className="fw-semibold mb-0">General Information</h5>
            </div>
            <div className="card-body p-4">
              <form onSubmit={onSave}>
                <div className="mb-4">
                  <label className="form-label fw-medium text-secondary small text-uppercase">Portal Short Name</label>
                  <input 
                    type="text" 
                    className="form-control form-control-lg bg-light" 
                    value={shortName} 
                    onChange={e => setShortName(e.target.value)} 
                    placeholder="e.g., SPIMIS"
                    required 
                  />
                  <div className="form-text mt-2"><i className="bi bi-info-circle me-1" />Appears as the <strong>main title in the sidebar</strong> and in the <strong>page footer</strong>.</div>
                </div>

                <div className="mb-4">
                  <label className="form-label fw-medium text-secondary small text-uppercase">Portal Full Name</label>
                  <input 
                    type="text" 
                    className="form-control form-control-lg bg-light" 
                    value={name} 
                    onChange={e => setName(e.target.value)} 
                    placeholder="e.g., Strategic Planning and Investment Management Information System"
                    required 
                  />
                  <div className="form-text mt-2"><i className="bi bi-info-circle me-1" />Appears as the <strong>large title on the login page</strong>. Not shown in the sidebar (short name is used there instead).</div>
                </div>

                <div className="mb-4">
                  <label className="form-label fw-medium text-secondary small text-uppercase">Portal Tagline</label>
                  <input 
                    type="text" 
                    className="form-control form-control-lg bg-light" 
                    value={tagline} 
                    onChange={e => setTagline(e.target.value)}
                    placeholder="e.g., Strategic Planning..."
                    required 
                  />
                  <div className="form-text mt-2"><i className="bi bi-info-circle me-1" />Appears on the <strong>login page below the full name</strong>, and in the <strong>page footer</strong> next to the short name.</div>
                </div>

                <div className="mb-4">
                  <label className="form-label fw-medium text-secondary small text-uppercase">Institution / Ministry</label>
                  <input 
                    type="text" 
                    className="form-control form-control-lg bg-light" 
                    value={institution} 
                    onChange={e => setInstitution(e.target.value)}
                    placeholder="e.g., Ministério do Planeamento..."
                  />
                  <div className="form-text mt-2"><i className="bi bi-info-circle me-1" />Appears in <strong>small text below the short name in the sidebar</strong>, and on the <strong>login page</strong> below the tagline.</div>
                </div>

                <div className="mb-4">
                  <label className="form-label fw-medium text-secondary small text-uppercase mb-3">Brand Logo</label>
                  <div className="d-flex align-items-center gap-4 p-3 bg-light rounded-4 border">
                    <div 
                      className="bg-white border rounded-4 shadow-sm d-flex align-items-center justify-content-center overflow-hidden" 
                      style={{ width: "100px", height: "100px", flexShrink: 0 }}
                    >
                      {preview || true ? (
                        <img src={preview || "/logo.png"} alt="Logo preview" style={{ width: "100%", height: "100%", objectFit: "contain", padding: "12px" }} />
                      ) : (
                        <i className="bi bi-image text-muted fs-1"></i>
                      )}
                    </div>
                    <div className="flex-grow-1">
                      <input 
                        type="file" 
                        className="form-control mb-2" 
                        accept="image/*"
                        onChange={handleFileChange}
                        ref={fileInputRef}
                        style={{ display: 'none' }}
                        id="logo-upload"
                      />
                      <div className="d-flex gap-2 mb-2">
                        <label htmlFor="logo-upload" className="btn btn-outline-primary btn-sm px-3 rounded-pill mb-0 cursor-pointer" style={{ cursor: 'pointer' }}>
                          <i className="bi bi-upload me-2" /> Upload New
                        </label>
                        {preview && (
                          <button type="button" className="btn btn-outline-danger btn-sm px-3 rounded-pill" onClick={handleRemoveLogo}>
                            <i className="bi bi-trash me-1" /> Remove
                          </button>
                        )}
                      </div>
                      <div className="text-muted small mt-2">Square image recommended (PNG or SVG). Max 2MB.</div>
                    </div>
                  </div>
                </div>

                <div className="mb-4">
                  <label className="form-label fw-medium text-secondary small text-uppercase mb-3">Favicon</label>
                  <div className="d-flex align-items-center gap-4 p-3 bg-light rounded-4 border">
                    <div 
                      className="bg-white border rounded-4 shadow-sm d-flex align-items-center justify-content-center overflow-hidden" 
                      style={{ width: "64px", height: "64px", flexShrink: 0 }}
                    >
                      {faviconPreview || preview || true ? (
                        <img src={faviconPreview || preview || "/logo.png"} alt="Favicon preview" style={{ width: "100%", height: "100%", objectFit: "contain", padding: "8px" }} />
                      ) : (
                        <i className="bi bi-globe text-muted fs-3"></i>
                      )}
                    </div>
                    <div className="flex-grow-1">
                      <input 
                        type="file" 
                        className="form-control mb-2" 
                        accept="image/*"
                        onChange={handleFaviconChange}
                        ref={faviconInputRef}
                        style={{ display: 'none' }}
                        id="favicon-upload"
                      />
                      <div className="d-flex gap-2 mb-2">
                        <label htmlFor="favicon-upload" className="btn btn-outline-primary btn-sm px-3 rounded-pill mb-0 cursor-pointer" style={{ cursor: 'pointer' }}>
                          <i className="bi bi-upload me-2" /> Upload Custom Favicon
                        </label>
                        {faviconPreview && (
                          <button type="button" className="btn btn-outline-danger btn-sm px-3 rounded-pill" onClick={handleRemoveFavicon}>
                            <i className="bi bi-trash me-1" /> Remove
                          </button>
                        )}
                      </div>
                      <div className="text-muted small mt-2">Recommended: 32x32 or 64x64 PNG. If empty, the Brand Logo will be used.</div>
                    </div>
                  </div>
                </div>

                <div className="row">
                  <div className="col-md-6 mb-4">
                    <label className="form-label fw-medium text-secondary small text-uppercase">Support Email</label>
                    <input 
                      type="email" 
                      className="form-control bg-light" 
                      value={supportEmail} 
                      onChange={e => setSupportEmail(e.target.value)} 
                      placeholder="e.g., support@spimis.gov.tl"
                    />
                  </div>
                </div>

                <div className="mb-4">
                  <div className="form-check form-switch p-3 bg-light rounded-4 border d-flex align-items-center justify-content-between">
                    <div>
                      <label className="form-check-label fw-medium text-dark mb-1 d-block" htmlFor="maintenanceSwitch">Maintenance Mode</label>
                      <div className="text-muted small">Temporarily disable access to the portal for non-administrators.</div>
                    </div>
                    <input 
                      className="form-check-input ms-3 mt-0" 
                      type="checkbox" 
                      role="switch" 
                      id="maintenanceSwitch" 
                      checked={maintenanceMode}
                      onChange={e => setMaintenanceMode(e.target.checked)}
                      style={{ transform: "scale(1.5)" }}
                    />
                  </div>
                </div>

                <hr className="my-4 border-light" />

                {error && <div className="alert alert-danger rounded-3"><i className="bi bi-exclamation-triangle-fill me-2" /> {error}</div>}
                {success && <div className="alert alert-success rounded-3"><i className="bi bi-check-circle-fill me-2" /> Settings successfully updated and applied globally.</div>}

                <div className="d-flex justify-content-end">
                  <button type="submit" className="btn btn-primary rounded-pill px-5 py-2 shadow-sm" disabled={busy}>
                    {busy ? (
                       <><span className="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true" /> Saving Changes...</>
                    ) : (
                       <><i className="bi bi-check2 me-2" /> Save Configuration</>
                    )}
                  </button>
                </div>
              </form>
            </div>
          </div>
        </div>


      </div>
    </div>
  );
}
