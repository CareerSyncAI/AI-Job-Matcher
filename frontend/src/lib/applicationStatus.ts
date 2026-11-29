export type ApplicationStatus =
  | "new"
  | "under_review"
  | "shortlisted"
  | "interviewing"
  | "offered"
  | "hired"
  | "rejected"
  | "withdrawn";

export const APPLICATION_STATUS_LABELS: Record<ApplicationStatus, string> = {
  new: "Applied",
  under_review: "Reviewed",
  shortlisted: "Shortlisted",
  interviewing: "Interviewing",
  offered: "Offered",
  hired: "Hired",
  rejected: "Rejected",
  withdrawn: "Withdrawn",
};

export const NEXT_APPLICATION_STATUS: Partial<Record<ApplicationStatus, ApplicationStatus>> = {
  new: "under_review",
  under_review: "shortlisted",
  shortlisted: "interviewing",
  interviewing: "offered",
  offered: "hired",
};

/**
 * Valid transitions strictly conforming to PR #12 backend state machine:
 * new -> under_review | rejected
 * under_review -> shortlisted | rejected
 * shortlisted -> interviewing | rejected
 * interviewing -> offered | rejected
 * offered -> hired | rejected
 * hired -> terminal
 * rejected -> terminal
 */
export const ALLOWED_APPLICATION_TRANSITIONS: Record<ApplicationStatus, ApplicationStatus[]> = {
  new: ["under_review", "rejected"],
  under_review: ["shortlisted", "rejected"],
  shortlisted: ["interviewing", "rejected"],
  interviewing: ["offered", "rejected"],
  offered: ["hired", "rejected"],
  hired: [],
  rejected: [],
  withdrawn: [],
};

export function normalizeApplicationStatus(status: string | null | undefined): ApplicationStatus | null {
  if (!status) return null;
  const normalized = status === "screened" ? "under_review" : status.toLowerCase().trim();
  return Object.prototype.hasOwnProperty.call(APPLICATION_STATUS_LABELS, normalized)
    ? (normalized as ApplicationStatus)
    : null;
}

export function getApplicationStatusLabel(status: string | null | undefined): string {
  const normalized = normalizeApplicationStatus(status);
  return normalized ? APPLICATION_STATUS_LABELS[normalized] : "Status unavailable";
}

export function getAllowedNextStatuses(status: string | null | undefined): ApplicationStatus[] {
  const normalized = normalizeApplicationStatus(status);
  return normalized ? (ALLOWED_APPLICATION_TRANSITIONS[normalized] ?? []) : [];
}

export function canTransitionStatus(
  fromStatus: string | null | undefined,
  toStatus: string | null | undefined
): boolean {
  if (!fromStatus || !toStatus) return false;
  const allowed = getAllowedNextStatuses(fromStatus);
  const targetNorm = normalizeApplicationStatus(toStatus);
  return targetNorm ? allowed.includes(targetNorm) : false;
}
