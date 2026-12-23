"use client";

import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";

/** Says on every page why some data is missing: the account is limited to a
 * municipality, or to what its funding sources pay for. */
export function AccessNotice() {
  const { t } = useI18n();
  const { user } = useAuth();
  if (!user) return null;
  const partner = user.role_codes.includes("donor_viewer") && !user.has_national_scope;
  const sources = user.funding_source_names ?? [];
  const nothing = partner && sources.length === 0;
  const lines = [
    nothing && t("No funding source is linked to your account yet, so no partner data is shown. Ask an administrator to link it."),
    partner && !nothing && t("You see the projects, budget and indicators funded by: {sources}.", { sources: sources.join(", ") }),
    user.region_name && t("Your account is limited to {region}. National plans and figures are shown for reference.", { region: user.region_name }),
  ].filter(Boolean);
  if (!lines.length) return null;
  return (
    <div className={`alert ${nothing ? "alert-warning" : "alert-info"} py-2 small`} role="status">
      {lines.map((line) => <div key={line as string}><i className="bi bi-info-circle me-1" aria-hidden />{line}</div>)}
    </div>
  );
}
