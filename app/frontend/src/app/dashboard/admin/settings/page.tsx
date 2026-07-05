"use client";

import { useEffect, useState, useRef } from "react";
import { apiFetch, apiUpload } from "@/lib/api";
import { useSettings, type SystemSettings } from "@/lib/settings";
import { useI18n } from "@/lib/i18n";

export default function PortalSettingsPage() {
  const { t } = useI18n();
  const { settings, reloadSettings } = useSettings();
  const [name, setName] = useState(settings.portal_name);
  const [tagline, setTagline] = useState(settings.portal_tagline);
  const [logoFile, setLogoFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(settings.logo);
  const [busy, setBusy] = useState(false);
  const [success, setSuccess] = useState(false);
  const [error, setError] = useState("");
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setName(settings.portal_name);
    setTagline(settings.portal_tagline);
    setPreview(settings.logo);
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

  async function onSave(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setSuccess(false);

    try {
      const formData = new FormData();
      formData.append("portal_name", name);
      formData.append("portal_tagline", tagline);
      
      if (logoFile) {
        formData.append("logo", logoFile);
      } else if (preview === null) {
        // If they explicitly removed the logo
        formData.append("logo", ""); 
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
    <div>
      <h1 className="h3 fw-semibold mb-4">Portal Settings</h1>
      
      <div className="card shadow-sm border-0 max-w-2xl" style={{ maxWidth: "800px" }}>
        <div className="card-body p-4">
          <form onSubmit={onSave}>
            <div className="mb-4">
              <label className="form-label fw-medium">Portal Name</label>
              <input 
                type="text" 
                className="form-control" 
                value={name} 
                onChange={e => setName(e.target.value)} 
                required 
              />
              <div className="form-text">This will be displayed in the sidebar, login page, and browser tab.</div>
            </div>

            <div className="mb-4">
              <label className="form-label fw-medium">Portal Tagline</label>
              <input 
                type="text" 
                className="form-control" 
                value={tagline} 
                onChange={e => setTagline(e.target.value)} 
                required 
              />
              <div className="form-text">Displayed on the login screen below the main portal name.</div>
            </div>

            <div className="mb-4">
              <label className="form-label fw-medium">Portal Logo</label>
              <div className="d-flex align-items-start gap-4 mt-2">
                <div 
                  className="bg-light border rounded-3 d-flex align-items-center justify-content-center overflow-hidden" 
                  style={{ width: "120px", height: "120px", flexShrink: 0 }}
                >
                  {preview || true ? (
                    <img src={preview || "/logo.png"} alt="Logo preview" style={{ width: "100%", height: "100%", objectFit: "contain", padding: "8px" }} />
                  ) : null}
                </div>
                <div className="flex-grow-1">
                  <input 
                    type="file" 
                    className="form-control mb-2" 
                    accept="image/*"
                    onChange={handleFileChange}
                    ref={fileInputRef}
                  />
                  <div className="form-text mb-3">Square image recommended. PNG or SVG preferred. Maximum size: 2MB.</div>
                  {preview && (
                    <button type="button" className="btn btn-sm btn-outline-danger" onClick={handleRemoveLogo}>
                      <i className="bi bi-trash me-1" /> Remove Logo
                    </button>
                  )}
                </div>
              </div>
            </div>

            <hr className="my-4" />

            {error && <div className="alert alert-danger">{error}</div>}
            {success && <div className="alert alert-success"><i className="bi bi-check-circle me-2" /> Settings saved successfully.</div>}

            <div className="d-flex justify-content-end">
              <button type="submit" className="btn btn-primary px-4" disabled={busy}>
                {busy ? (
                   <><span className="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true" /> Saving...</>
                ) : (
                   <><i className="bi bi-save me-2" /> Save Changes</>
                )}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
