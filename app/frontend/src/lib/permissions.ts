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

  return { can, scope, ministryChoices, ownMinistry: user?.ministry ?? null };
}
