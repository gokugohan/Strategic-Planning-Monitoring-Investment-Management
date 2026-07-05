"use client";

import { useEffect, useState } from "react";
import { toast } from "react-toastify";

import { apiFetch } from "@/lib/api";

type SeedStatus = {
  is_seeded: boolean;
  counts: {
    users: number;
    strategic_goals: number;
    outcomes: number;
    objectives: number;
    programs: number;
    proposals: number;
    indicators: number;
    indicator_values: number;
    budget_ceilings: number;
    budget_allocations: number;
  };
};

export default function AdministrationPage() {
  const [status, setStatus] = useState<SeedStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [showPurgeModal, setShowPurgeModal] = useState(false);

  useEffect(() => {
    fetchStatus();
  }, []);

  const fetchStatus = async () => {
    try {
      const data = await apiFetch<SeedStatus>("/api/admin/seed-demo/");
      setStatus(data);
    } catch (err) {
      toast.error("Failed to load seeder status.");
    } finally {
      setLoading(false);
    }
  };

  const handleSeed = async (force: boolean = false) => {
    setActionLoading(true);
    try {
      const data = await apiFetch<{ success: boolean; status: SeedStatus; error?: string }>(
        "/api/admin/seed-demo/seed/",
        {
          method: "POST",
          body: JSON.stringify({ force }),
        }
      );
      if (data.success) {
        toast.success("Demo data seeded successfully!");
        setStatus(data.status);
      } else {
        toast.error(data.error || "Failed to seed data.");
      }
    } catch (err: any) {
        if (err.message && err.message.includes("already seeded")) {
            toast.error("Data already seeded. Please purge first or use force mode.");
        } else {
            toast.error("Failed to seed demo data.");
        }
    } finally {
      setActionLoading(false);
    }
  };

  const handlePurge = async () => {
    setActionLoading(true);
    setShowPurgeModal(false);
    try {
      const data = await apiFetch<{ success: boolean; status: SeedStatus }>(
        "/api/admin/seed-demo/purge/",
        {
          method: "POST",
        }
      );
      if (data.success) {
        toast.success("Demo data purged successfully.");
        setStatus(data.status);
      } else {
        toast.error("Failed to purge data.");
      }
    } catch (err) {
      toast.error("An error occurred during purge.");
    } finally {
      setActionLoading(false);
    }
  };

  if (loading) return <div>Loading administration panel...</div>;

  return (
    <div className="container-fluid py-3">
      <h2 className="mb-4 fw-bold">Administration & System Health</h2>

      <div className="row g-4">
        <div className="col-lg-6">
          <div className="card h-100">
            <div className="card-header bg-white border-bottom-0 pt-4 pb-0">
              <h5 className="card-title mb-0">
                <i className="bi bi-database me-2 text-primary"></i>
                Data Seeder Management
              </h5>
            </div>
            <div className="card-body">
              <p className="text-secondary mb-4">
                The SPIMIS Data Seeder allows you to inject a rich, realistic dataset into the system
                for demonstration and testing purposes. This includes Strategic Goals across all frameworks
                (SDP, MTP, SDG), indicators, users, budget ceilings, and sample project proposals.
              </p>

              <div className="alert alert-light border d-flex align-items-center justify-content-between">
                <div>
                  <strong>Current Status:</strong>{" "}
                  {status?.is_seeded ? (
                    <span className="text-success fw-bold">
                      <i className="bi bi-check-circle-fill me-1"></i> Data Seeded
                    </span>
                  ) : (
                    <span className="text-warning fw-bold">
                      <i className="bi bi-exclamation-triangle-fill me-1"></i> No Demo Data
                    </span>
                  )}
                </div>
                <div className="d-flex gap-2">
                  <button
                    className="btn btn-outline-danger"
                    disabled={!status?.is_seeded || actionLoading}
                    onClick={() => setShowPurgeModal(true)}
                  >
                    <i className="bi bi-trash3 me-1"></i> Purge Data
                  </button>
                  <button
                    className="btn btn-primary"
                    disabled={status?.is_seeded || actionLoading}
                    onClick={() => handleSeed(false)}
                  >
                    {actionLoading ? (
                      <span className="spinner-border spinner-border-sm me-1" />
                    ) : (
                      <i className="bi bi-cloud-download me-1"></i>
                    )}
                    Seed Full Demo
                  </button>
                </div>
              </div>

              {status?.is_seeded && (
                <div className="text-muted small">
                  <i className="bi bi-info-circle me-1"></i>
                  Data is currently seeded. To re-seed, you must purge the existing data first. 
                  Purging does not delete user accounts or core reference data.
                </div>
              )}
            </div>
          </div>
        </div>

        <div className="col-lg-6">
          <div className="card h-100">
            <div className="card-header bg-white border-bottom-0 pt-4 pb-0">
              <h5 className="card-title mb-0">
                <i className="bi bi-bar-chart-steps me-2 text-primary"></i>
                System Record Counts
              </h5>
            </div>
            <div className="card-body">
              <div className="row g-3">
                <StatCard label="Users" value={status?.counts.users} icon="bi-people" />
                <StatCard label="Strategic Goals" value={status?.counts.strategic_goals} icon="bi-bullseye" />
                <StatCard label="Outcomes" value={status?.counts.outcomes} icon="bi-diagram-3" />
                <StatCard label="Objectives" value={status?.counts.objectives} icon="bi-list-check" />
                <StatCard label="Programs" value={status?.counts.programs} icon="bi-folder2-open" />
                <StatCard label="Proposals" value={status?.counts.proposals} icon="bi-file-earmark-text" />
                <StatCard label="Indicators" value={status?.counts.indicators} icon="bi-graph-up" />
                <StatCard label="Indicator Values" value={status?.counts.indicator_values} icon="bi-input-cursor-text" />
                <StatCard label="Budget Ceilings" value={status?.counts.budget_ceilings} icon="bi-safe" />
                <StatCard label="Allocations" value={status?.counts.budget_allocations} icon="bi-cash-coin" />
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Purge Confirmation Modal */}
      {showPurgeModal && (
        <>
          <div className="modal-backdrop fade show"></div>
          <div className="modal fade show d-block" tabIndex={-1}>
            <div className="modal-dialog modal-dialog-centered">
              <div className="modal-content border-0 shadow">
                <div className="modal-header bg-danger text-white border-bottom-0">
                  <h5 className="modal-title">
                    <i className="bi bi-exclamation-triangle-fill me-2"></i>
                    Confirm Data Purge
                  </h5>
                  <button
                    type="button"
                    className="btn-close btn-close-white"
                    onClick={() => setShowPurgeModal(false)}
                  ></button>
                </div>
                <div className="modal-body py-4">
                  <p className="mb-0">
                    Are you sure you want to purge all demo data? This will permanently delete:
                  </p>
                  <ul className="mt-2 text-danger fw-medium">
                    <li>Strategic Goals, Outcomes, Objectives, and Programs</li>
                    <li>All Project Proposals and Workflows</li>
                    <li>All Budget Allocations and Expenditures</li>
                    <li>All Indicators and Indicator Values</li>
                  </ul>
                  <p className="mb-0 small text-muted">
                    Note: User accounts, roles, and organizational reference data will remain intact.
                  </p>
                </div>
                <div className="modal-footer bg-light border-top-0">
                  <button
                    type="button"
                    className="btn btn-outline-secondary"
                    onClick={() => setShowPurgeModal(false)}
                  >
                    Cancel
                  </button>
                  <button type="button" className="btn btn-danger" onClick={handlePurge}>
                    Yes, Purge Data
                  </button>
                </div>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

function StatCard({ label, value, icon }: { label: string; value: number | undefined; icon: string }) {
  return (
    <div className="col-6 col-md-4">
      <div className="p-3 border rounded bg-light d-flex align-items-center gap-3">
        <div className="text-primary fs-3">
          <i className={`bi ${icon}`}></i>
        </div>
        <div>
          <div className="fs-4 fw-bold lh-1">{value !== undefined ? value : "-"}</div>
          <div className="text-secondary small">{label}</div>
        </div>
      </div>
    </div>
  );
}
