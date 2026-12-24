export interface Transition {
  code: string;
  name: string;
  comment_required: boolean;
}

export interface Proposal {
  id: number;
  code: string;
  title: string;
  description: string;
  feasibility_notes: string | null;
  ministry: number;
  ministry_name: string;
  municipality: number | null;
  municipality_name: string | null;
  latitude: number | null;
  longitude: number | null;
  estimated_cost: string | null;
  priority_score: number | null;
  current_state_code: string | null;
  current_state_name: string | null;
  is_approved: boolean;
  in_review: boolean;
  available_transitions: Transition[];
  needs_other_reviewer: boolean;
  can_edit: boolean;
}

export function stateBadgeClass(code: string | null, approved: boolean): string {
  if (approved) return "bg-success";
  if (code === "rejected") return "bg-danger";
  if (code === "revision_requested") return "bg-warning text-dark";
  if (code === "draft") return "bg-secondary";
  return "bg-info text-dark";
}
