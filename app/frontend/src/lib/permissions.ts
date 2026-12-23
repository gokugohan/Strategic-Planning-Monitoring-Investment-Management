"use client";

/*
 * What the signed-in user may change, as reported by /api/auth/me/ (computed on
 * the server from apps/rbac/matrix.py). Used only to hide actions the user
 * cannot perform: the API enforces the same rules regardless.
 */

import { useCallback } from "react";

import { useAuth } from "./auth";

export type Resource =
  | "planning"
  | "program"
  | "indicator"
  | "indicator_value"
  | "indicator_review"
  | "publication"
  | "proposal"
  | "budget_config"
  | "budget_entry"
  | "document"
  | "project_monitoring"
  | "goal_monitoring"
  | "reporting_period";

export type Scope = "national" | "ministry" | null;

export interface ResourcePermission {
  create: Scope;
  edit: Scope;
  delete: Scope;
  own_only: boolean;
}

export type Permissions = Record<Resource, ResourcePermission>;

export function useCan() {
  const { user } = useAuth();

  const scope = useCallback(
    (resource: Resource, action: "create" | "edit" | "delete"): Scope =>
      user?.permissions?.[resource]?.[action] ?? null,
    [user],
  );

  const can = useCallback(
    (resource: Resource, action: "create" | "edit" | "delete") => scope(resource, action) !== null,
    [scope],
  );

  /** Ministries the user may pick when creating: all for national scope, else their own. */
  const ministryChoices = useCallback(
    <T extends { id: number }>(resource: Resource, all: T[]): T[] =>
      scope(resource, "create") === "national" ? all : all.filter((m) => m.id === user?.ministry),
    [scope, user],
  );

  /** Records of this ministry are open only because the user funds them:
   * change histories and internal remarks stay hidden. */
  const asPartner = useCallback(
    (ministry: number | undefined): boolean =>
      Boolean(user?.role_codes.includes("donor_viewer")) &&
      !user?.has_national_scope &&
      (user?.role_codes.every((r) => r === "donor_viewer" || r === "public_user") || ministry !== user?.ministry),
    [user],
  );

  return { can, scope, asPartner, ministryChoices, ownMinistry: user?.ministry ?? null };
}
