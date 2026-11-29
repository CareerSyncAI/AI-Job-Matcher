"use client";

import React, { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import api, { getApiErrorMessage } from "@/lib/api";
import { getApplicationStatusLabel } from "@/lib/applicationStatus";
import { useTheme } from "@/lib/theme";
import { useAuth } from "@/lib/auth";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import { Modal } from "@/components/Modal";
import { SkeletonCard, SkeletonDashboardMetric } from "@/components/SkeletonLoader";
import {
  IconTarget,
  IconBriefcase,
  IconBuilding,
  IconMapPin,
  IconSearch,
  IconAlertTriangle,
} from "@/components/Icons";

interface ApplicationStatusHistoryItem {
  from_status: string | null;
  to_status: string;
  changed_at: string;
}

interface ApplicationItem {
  id: string;
  job_id: string;
  candidate_id: string;
  status: "new" | "under_review" | "shortlisted" | "interviewing" | "offered" | "hired" | "rejected" | "withdrawn" | string;
  applied_at: string;
  status_history?: ApplicationStatusHistoryItem[];
  job_title?: string;
  company_name?: string;
  location?: string;
  is_job_closed?: boolean;
  match_score?: number;
}

function safeFormatDate(dateStr?: string | null): string {
  if (!dateStr) return "Recently";
  const d = new Date(dateStr);
  return Number.isNaN(d.getTime()) ? "Recently" : d.toLocaleDateString();
}

function safeFormatDateTime(dateStr?: string | null): string {
  if (!dateStr) return "Recently";
  const d = new Date(dateStr);
  return Number.isNaN(d.getTime()) ? "Recently" : d.toLocaleString();
}

export default function CandidateApplicationsPage() {
  const { isDark } = useTheme();
  const { user } = useAuth();

  const [applications, setApplications] = useState<ApplicationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [activeFilter, setActiveFilter] = useState<string>("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);
  const [confirmWithdrawApp, setConfirmWithdrawApp] = useState<ApplicationItem | null>(null);
  const [withdrawingId, setWithdrawingId] = useState<string | null>(null);
  const [withdrawError, setWithdrawError] = useState<string | null>(null);

  const handleRefresh = useCallback(() => {
    setLoading(true);
    setRefreshKey((k) => k + 1);
  }, []);

  useEffect(() => {
    if (user && user.role !== "candidate" && user.role !== "admin") {
      return;
    }

    const controller = new AbortController();
    const signal = controller.signal;

    const loadData = async () => {
      setFetchError(null);
      try {
        const res = await api.get("/applications/me", { signal });
        const appsData: ApplicationItem[] = Array.isArray(res.data) ? res.data : [];

        if (appsData.length === 0) {
          if (!signal.aborted) {
            setApplications([]);
            setLoading(false);
          }
          return;
        }

        // Deduplicate job lookups: only query /jobs/{jobId} for items missing backend metadata (B25/B28 optimization)
        const missingMetadataJobIds = Array.from(
          new Set(
            appsData
              .filter((app) => !app.job_title)
              .map((app) => app.job_id)
              .filter(Boolean)
          )
        );

        const jobCache = new Map<
          string,
          {
            job_title: string;
            company_name: string;
            location: string;
            is_job_closed: boolean;
          }
        >();

        if (missingMetadataJobIds.length > 0) {
          await Promise.all(
            missingMetadataJobIds.map(async (jobId) => {
              try {
                const jobRes = await api.get(`/jobs/${jobId}`, { signal });
                jobCache.set(jobId, {
                  job_title: jobRes.data?.title || "Engineering Role",
                  company_name: jobRes.data?.department || "Verified Hiring Partner",
                  location: jobRes.data?.location || "Remote",
                  is_job_closed: false,
                });
              } catch (err: unknown) {
                if (signal.aborted) return;
                const statusCode = (err as { response?: { status?: number } })?.response?.status;
                const isClosed = statusCode === 404;
                jobCache.set(jobId, {
                  job_title: isClosed ? "Role Application (Requisition Closed)" : "Role Application",
                  company_name: "Hiring Organization",
                  location: "Remote / Hybrid",
                  is_job_closed: isClosed,
                });
              }
            })
          );
        }

        if (signal.aborted) return;

        const enriched = appsData.map((app) => {
          if (app.job_title) {
            return {
              ...app,
              job_title: app.job_title,
              company_name: app.company_name || "Verified Hiring Partner",
              location: app.location || "Remote / Hybrid",
              is_job_closed: Boolean(app.is_job_closed),
            };
          }
          const cached = jobCache.get(app.job_id);
          return {
            ...app,
            job_title: cached?.job_title || "Role Application",
            company_name: cached?.company_name || "Hiring Partner",
            location: cached?.location || "Remote / Hybrid",
            is_job_closed: Boolean(cached?.is_job_closed),
          };
        });

        setApplications(enriched);
      } catch (err: unknown) {
        if (signal.aborted) return;
        console.error("Failed to load applications:", err);
        setApplications([]);
        setFetchError(
          getApiErrorMessage(
            err,
            "Failed to load candidate applications from server. Please retry."
          )
        );
      } finally {
        if (!signal.aborted) {
          setLoading(false);
        }
      }
    };

    void loadData();

    return () => {
      controller.abort();
    };
  }, [user, refreshKey]);

  const handleConfirmWithdraw = async () => {
    if (!confirmWithdrawApp) return;
    const appId = confirmWithdrawApp.id;
    setWithdrawingId(appId);
    setWithdrawError(null);
    try {
      const res = await api.post(`/applications/${appId}/withdraw`);
      const updated = res.data;
      setApplications((prev) =>
        prev.map((app) => {
          if (app.id !== appId) return app;
          const newHistory = updated?.status_history || [
            ...(app.status_history || []),
            { from_status: app.status, to_status: "withdrawn", changed_at: new Date().toISOString() },
          ];
          return {
            ...app,
            status: "withdrawn",
            status_history: newHistory,
          };
        })
      );
      setConfirmWithdrawApp(null);
    } catch (err: unknown) {
      console.error("Failed to withdraw application:", err);
      setWithdrawError(getApiErrorMessage(err, "Failed to withdraw application. Please try again."));
    } finally {
      setWithdrawingId(null);
    }
  };

  const getStatusBadge = (status: string) => {
    const s = status?.toLowerCase();
    switch (s) {
      case "shortlisted":
        return { label: getApplicationStatusLabel(s), bg: "bg-purple-500/10 text-purple-400 border-purple-500/20" };
      case "interviewing":
        return { label: getApplicationStatusLabel(s), bg: "bg-sky-500/10 text-sky-400 border-sky-500/20" };
      case "offered":
        return { label: getApplicationStatusLabel(s), bg: "bg-violet-500/10 text-violet-400 border-violet-500/20" };
      case "hired":
        return { label: getApplicationStatusLabel(s), bg: "bg-emerald-500/10 text-emerald-400 border-emerald-500/20" };
      case "under_review":
        return {
          label: getApplicationStatusLabel(s),
          bg: "bg-amber-500/10 text-amber-400 border-amber-500/20",
        };
      case "rejected":
        return {
          label: getApplicationStatusLabel(s),
          bg: "bg-slate-500/10 text-slate-400 border-slate-500/20",
        };
      case "withdrawn":
        return {
          label: "Withdrawn",
          bg: "bg-slate-500/10 text-slate-400 border-slate-500/20",
        };
      case "new":
      default:
        return {
          label: getApplicationStatusLabel(s),
          bg: "bg-emerald-500/10 text-emerald-400 border-emerald-500/20",
        };
    }
  };

  const getNextActionAdvice = (status: string, isJobClosed?: boolean) => {
    if (isJobClosed) {
      return { message: "This requisition has closed.", tip: "You can explore other open requisitions matching your skillset." };
    }
    const s = status?.toLowerCase();
    switch (s) {
      case "new": return { message: "Application submitted and queued for recruiter screening.", tip: "Ensure your active resume in Resume Studio showcases your strongest qualifications." };
      case "under_review": return { message: "A recruiter is currently evaluating your qualifications.", tip: "Inspect your Match Results to prepare for potential screening conversations." };
      case "shortlisted": return { message: "Shortlisted! The hiring team has highlighted your profile.", tip: "Expect communication regarding scheduling an interview." };
      case "interviewing": return { message: "Interview process in progress.", tip: "Review the required and preferred skills in the job requisition." };
      case "offered": return { message: "Offer extended! Coordinate with the recruiting team.", tip: "Review offer details and terms with your hiring contact." };
      case "hired": return { message: "Congratulations! You have been hired for this role.", tip: "Welcome to the team!" };
      case "rejected": return { message: "Not selected for this requisition.", tip: "Browse other open positions in the Job Directory that align with your background." };
      case "withdrawn": return { message: "Application was withdrawn.", tip: "You can apply to other open positions anytime." };
      default: return { message: "Application active in hiring pipeline." };
    }
  };

  const filteredApps = applications.filter((app) => {
    const s = app.status?.toLowerCase();
    if (activeFilter === "ACTIVE" && (s === "rejected" || s === "hired" || s === "withdrawn")) return false;
    if (activeFilter === "UNDER_REVIEW" && s !== "under_review") return false;
    if (activeFilter === "SHORTLISTED" && s !== "shortlisted") return false;
    if (activeFilter === "INTERVIEWING" && s !== "interviewing") return false;
    if (activeFilter === "ARCHIVED" && s !== "rejected" && s !== "hired" && s !== "withdrawn") return false;
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      const matchTitle = app.job_title?.toLowerCase().includes(q);
      const matchComp = app.company_name?.toLowerCase().includes(q);
      return matchTitle || matchComp;
    }
    return true;
  });

  return (
    <ProtectedRoute allowedRoles={["candidate", "admin"]}>
      <div className="space-y-8 animate-fadeIn max-w-6xl mx-auto">
      {/* Header Banner */}
      <div
        className={`p-6 sm:p-8 rounded-2xl border transition-all relative overflow-hidden ${
          isDark
            ? "bg-gradient-to-r from-slate-900 via-slate-900/90 to-slate-950 border-slate-800 text-slate-100 shadow-xl"
            : "bg-white border-slate-200 text-slate-900 shadow-sm"
        }`}
      >
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-6">
          <div className="space-y-1">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-emerald-500/10 text-emerald-500 border border-emerald-500/20 flex items-center justify-center">
                <IconTarget size={20} />
              </div>
              <h1 className="font-display text-2xl font-bold tracking-tight">My Applications Tracker</h1>
            </div>
            <p className={`text-sm ${isDark ? "text-slate-400" : "text-slate-600"}`}>
              Real-time pipeline transparency for roles you applied to across hiring teams.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              onClick={handleRefresh}
              disabled={loading}
              className={`px-3.5 py-2 rounded-xl text-xs font-semibold border transition ${
                isDark
                  ? "bg-slate-900 border-slate-800 text-slate-300 hover:bg-slate-800"
                  : "bg-white border-slate-200 text-slate-700 hover:bg-slate-50 shadow-xs"
              }`}
            >
              Refresh
            </button>
            <Link
              href="/dashboard/jobs"
              className="px-5 py-2 bg-[#059669] hover:bg-[#047857] text-white text-xs font-semibold rounded-xl transition shadow-md shadow-emerald-600/20 flex items-center gap-2 cursor-pointer"
            >
              <IconBriefcase size={15} />
              Browse More Opportunities
            </Link>
          </div>
        </div>
      </div>

      {/* Metrics Row */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        {loading ? (
          <>
            <SkeletonDashboardMetric isDark={isDark} />
            <SkeletonDashboardMetric isDark={isDark} />
            <SkeletonDashboardMetric isDark={isDark} />
            <SkeletonDashboardMetric isDark={isDark} />
          </>
        ) : (
          <>
            <div
              className={`p-5 rounded-2xl border ${
                isDark ? "bg-slate-900 border-slate-800" : "bg-white border-slate-200 shadow-xs"
              }`}
            >
              <span className={`text-xs ${isDark ? "text-slate-400" : "text-slate-500"}`}>Total Applied</span>
              <p className="text-2xl font-bold font-mono leading-none mt-2 text-emerald-500">{applications.length}</p>
            </div>
            <div
              className={`p-5 rounded-2xl border ${
                isDark ? "bg-slate-900 border-slate-800" : "bg-white border-slate-200 shadow-xs"
              }`}
            >
              <span className={`text-xs ${isDark ? "text-slate-400" : "text-slate-500"}`}>Reviewed</span>
              <p className="text-2xl font-bold font-mono leading-none mt-2 text-amber-500">
                {applications.filter((a) => a.status?.toLowerCase() === "under_review").length}
              </p>
            </div>
            <div
              className={`p-5 rounded-2xl border ${
                isDark ? "bg-slate-900 border-slate-800" : "bg-white border-slate-200 shadow-xs"
              }`}
            >
              <span className={`text-xs ${isDark ? "text-slate-400" : "text-slate-500"}`}>Shortlisted</span>
              <p className="text-2xl font-bold font-mono leading-none mt-2 text-purple-500">
                {applications.filter((a) => a.status?.toLowerCase() === "shortlisted").length}
              </p>
            </div>
            <div
              className={`p-5 rounded-2xl border ${
                isDark ? "bg-slate-900 border-slate-800" : "bg-white border-slate-200 shadow-xs"
              }`}
            >
              <span className={`text-xs ${isDark ? "text-slate-400" : "text-slate-500"}`}>Hiring Outcomes</span>
              <p className="text-2xl font-bold font-mono leading-none mt-2 text-slate-400">
                {applications.filter((a) => a.status === "hired" || a.status === "rejected").length}
              </p>
            </div>
          </>
        )}
      </div>

      {/* Filter and Search Bar */}
      <div
        className={`p-4 rounded-2xl border flex flex-col sm:flex-row sm:items-center justify-between gap-4 ${
          isDark ? "bg-slate-900 border-slate-800" : "bg-white border-slate-200 shadow-xs"
        }`}
      >
        <div className="flex gap-1.5 overflow-x-auto">
          {[
            { key: "ALL", label: "All" },
            { key: "ACTIVE", label: "Active" },
            { key: "UNDER_REVIEW", label: "Reviewed" },
            { key: "SHORTLISTED", label: "Shortlisted" },
            { key: "INTERVIEWING", label: "Interviewing" },
            { key: "ARCHIVED", label: "Archived" },
          ].map((f) => (
            <button
              key={f.key}
              onClick={() => setActiveFilter(f.key)}
              className={`px-3.5 py-1.5 rounded-xl text-xs font-semibold transition cursor-pointer whitespace-nowrap ${
                activeFilter === f.key
                  ? "bg-[#059669] text-white"
                  : isDark
                  ? "text-slate-400 hover:text-slate-200 hover:bg-slate-800"
                  : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>

        <div className="relative min-w-64">
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search role or company..."
            aria-label="Search applications by role or company"
            className={`w-full text-xs rounded-xl px-3.5 py-2 pl-9 border focus:outline-none focus:border-emerald-500 transition ${
              isDark
                ? "bg-slate-950 border-slate-800 text-slate-100 placeholder:text-slate-600"
                : "bg-slate-50 border-slate-200 text-slate-900 placeholder:text-slate-400"
            }`}
          />
          <IconSearch size={15} className="absolute left-3 top-2.5 text-slate-400" />
        </div>
      </div>

      {/* Applications List */}
      <div className="space-y-4">
        {loading ? (
          <div className="space-y-4">
            <SkeletonCard isDark={isDark} />
            <SkeletonCard isDark={isDark} />
            <SkeletonCard isDark={isDark} />
          </div>
        ) : fetchError ? (
          <div
            role="alert"
            className={`p-8 sm:p-12 text-center rounded-2xl border space-y-4 ${
              isDark ? "bg-rose-950/20 border-rose-800/60 text-rose-200" : "bg-rose-50 border-rose-200 text-rose-900"
            }`}
          >
            <div className="w-12 h-12 rounded-2xl bg-rose-500/10 border border-rose-500/20 text-rose-500 flex items-center justify-center mx-auto">
              <IconAlertTriangle size={24} />
            </div>
            <div>
              <h3 className="text-base font-bold">Failed to Load Applications</h3>
              <p className="text-xs sm:text-sm mt-1 max-w-md mx-auto opacity-90">
                {fetchError}
              </p>
            </div>
            <div className="pt-2 flex items-center justify-center gap-3">
              <button
                type="button"
                onClick={handleRefresh}
                className="px-4 py-2 text-xs font-semibold rounded-xl bg-rose-500 text-white hover:bg-rose-600 transition shadow-sm cursor-pointer"
              >
                Retry Request
              </button>
            </div>
          </div>
        ) : filteredApps.length === 0 ? (
          <div
            className={`p-12 text-center rounded-2xl border ${
              isDark ? "bg-slate-900 border-slate-800" : "bg-white border-slate-200 shadow-xs"
            }`}
          >
            <IconTarget size={36} className="mx-auto text-slate-400 mb-3" />
            <h3 className="text-base font-semibold">
              {applications.length === 0
                ? "No applications submitted yet"
                : "No applications found in this filter"}
            </h3>
            <p className={`text-xs mt-1.5 max-w-md mx-auto ${isDark ? "text-slate-400" : "text-slate-500"}`}>
              {applications.length === 0
                ? "Explore verified job requisitions matched against your skill matrix and apply directly with your ATS resume."
                : "Try resetting your search query or choosing another filter category above."}
            </p>
            <div className="mt-5 flex flex-wrap items-center justify-center gap-3">
              <Link
                href="/dashboard/jobs"
                className="px-5 py-2.5 bg-[#059669] hover:bg-[#047857] text-white text-xs font-semibold rounded-xl shadow-md shadow-emerald-600/20 transition flex items-center gap-2"
              >
                <IconBriefcase size={15} />
                Browse Open Opportunities
              </Link>
              <Link
                href="/dashboard/resume"
                className={`px-4 py-2.5 rounded-xl text-xs font-semibold border transition ${
                  isDark
                    ? "bg-slate-800 border-slate-700 text-slate-300 hover:bg-slate-700"
                    : "bg-slate-100 border-slate-200 text-slate-700 hover:bg-slate-200"
                }`}
              >
                Upload CV in Resume Studio
              </Link>
              {applications.length > 0 && (
                <button
                  type="button"
                  onClick={() => {
                    setActiveFilter("ALL");
                    setSearchQuery("");
                  }}
                  className={`px-4 py-2.5 rounded-xl text-xs font-semibold border transition ${
                    isDark
                      ? "bg-slate-800 border-slate-700 text-slate-300 hover:bg-slate-700"
                      : "bg-slate-100 border-slate-200 text-slate-700 hover:bg-slate-200"
                  }`}
                >
                  Reset Filters
                </button>
              )}
            </div>
          </div>
        ) : (
          filteredApps.map((app) => {
            const badge = getStatusBadge(app.status);
            return (
              <div
                key={app.id}
                className={`p-5 sm:p-6 rounded-2xl border transition-all ${
                  isDark
                    ? "bg-slate-900 border-slate-800 hover:border-emerald-500/30 text-slate-100 shadow-xs"
                    : "bg-white border-slate-200 hover:border-emerald-500/40 text-slate-900 shadow-xs"
                }`}
              >
                <div className="space-y-4">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                    <div className="space-y-1.5">
                      <div className="flex flex-wrap items-center gap-2.5">
                        <h3 className="font-semibold text-base">{app.job_title || "Software Engineering Role"}</h3>
                        <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold border ${badge.bg}`}>
                          {badge.label}
                        </span>
                        {app.is_job_closed && (
                          <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold border ${
                            isDark ? "bg-slate-800 text-slate-400 border-slate-700" : "bg-slate-100 text-slate-600 border-slate-200"
                          }`}>
                            Requisition Closed
                          </span>
                        )}
                      </div>

                      <div className={`flex flex-wrap items-center gap-4 text-xs ${isDark ? "text-slate-400" : "text-slate-500"}`}>
                        <span className="flex items-center gap-1 font-medium">
                          <IconBuilding size={14} className="text-emerald-500" />
                          {app.company_name || "Enterprise Partner"}
                        </span>
                        <span className="flex items-center gap-1">
                          <IconMapPin size={14} />
                          {app.location || "Remote / Hybrid"}
                        </span>
                        <span>
                          Applied {safeFormatDate(app.applied_at)}
                        </span>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-3 shrink-0">
                      {app.match_score != null && (
                        <div className="text-right mr-1">
                          <span className="text-xs text-slate-400 font-medium block">Match Score</span>
                          <span className="text-2xl font-bold font-mono leading-none text-emerald-500">{app.match_score}%</span>
                        </div>
                      )}

                      <Link
                        href={`/dashboard/applications/${app.id}/match-results`}
                        className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white rounded-xl text-xs font-semibold shadow-xs transition flex items-center gap-1.5"
                      >
                        <IconTarget size={14} />
                        View Match Results
                      </Link>

                      <Link
                        href="/dashboard/resume"
                        className={`px-3.5 py-2 rounded-xl text-xs font-semibold border transition ${
                          isDark
                            ? "bg-slate-800 border-slate-700 text-slate-200 hover:bg-slate-700"
                            : "bg-slate-100 border-slate-200 text-slate-700 hover:bg-slate-200"
                        }`}
                        title="Optimize your resume in Resume Studio"
                      >
                        Resume Studio
                      </Link>

                      <Link
                        href="/dashboard/jobs"
                        className={`px-4 py-2 rounded-xl text-xs font-semibold border transition ${
                          isDark
                            ? "bg-slate-800 border-slate-700 text-slate-200 hover:bg-slate-700"
                            : "bg-slate-100 border-slate-200 text-slate-700 hover:bg-slate-200"
                        }`}
                      >
                        Job Details
                      </Link>

                      {(() => {
                        const s = app.status?.toLowerCase();
                        const canWithdraw = s !== "withdrawn" && s !== "rejected" && s !== "hired";
                        if (!canWithdraw) return null;
                        const isPending = withdrawingId === app.id;
                        return (
                          <button
                            type="button"
                            onClick={() => {
                              setWithdrawError(null);
                              setConfirmWithdrawApp(app);
                            }}
                            disabled={isPending}
                            className={`px-3.5 py-2 rounded-xl text-xs font-semibold border transition cursor-pointer ${
                              isDark
                                ? "bg-rose-500/10 border-rose-500/30 text-rose-400 hover:bg-rose-500/20"
                                : "bg-rose-50 border-rose-200 text-rose-600 hover:bg-rose-100"
                            }`}
                            title="Withdraw this application from active review"
                          >
                            Withdraw
                          </button>
                        );
                      })()}
                    </div>
                  </div>

                  {/* Application Progression Pipeline & Candidate Action Guidance */}
                  {(() => {
                    const normStatus = app.status?.toLowerCase();
                    const isTerminalNegative = normStatus === "rejected" || normStatus === "withdrawn";
                    const isHired = normStatus === "hired" || normStatus === "offered";
                    const stagesList = ["new", "under_review", "shortlisted", "interviewing", isHired ? "hired" : isTerminalNegative ? normStatus : "decision"];
                    const stageLabels: Record<string, string> = {
                      new: "Applied",
                      under_review: "Under Review",
                      shortlisted: "Shortlisted",
                      interviewing: "Interviewing",
                      hired: "Hired / Offered",
                      decision: "Decision",
                      rejected: "Rejected",
                      withdrawn: "Withdrawn",
                    };

                    const currentIdx = normStatus === "rejected" || normStatus === "withdrawn"
                      ? 4
                      : normStatus === "hired" || normStatus === "offered"
                      ? 4
                      : normStatus === "interviewing"
                      ? 3
                      : normStatus === "shortlisted"
                      ? 2
                      : normStatus === "under_review"
                      ? 1
                      : 0;

                    const actionAdvice = getNextActionAdvice(normStatus, app.is_job_closed);

                    return (
                      <div className={`p-4 rounded-xl border space-y-3 ${
                        isDark ? "bg-slate-950/60 border-slate-800/80" : "bg-slate-50 border-slate-200"
                      }`}>
                        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                          <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                            Progression Pipeline
                          </span>
                          <span className={`text-xs font-medium ${
                            isTerminalNegative ? "text-rose-400" : isHired ? "text-emerald-400" : "text-emerald-500"
                          }`}>
                            {actionAdvice.message}
                          </span>
                        </div>

                        {/* Progression Stepper */}
                        <div className="flex items-center justify-between relative pt-1">
                          <div className={`absolute top-3.5 left-4 right-4 h-0.5 -z-0 ${
                            isDark ? "bg-slate-800" : "bg-slate-200"
                          }`} />
                          {stagesList.map((stgKey, sIdx) => {
                            const isPast = sIdx < currentIdx;
                            const isCurrent = sIdx === currentIdx;
                            const isFail = isCurrent && isTerminalNegative;

                            return (
                              <div key={stgKey} className="flex flex-col items-center z-10 space-y-1">
                                <div className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold transition-all ${
                                  isFail
                                    ? "bg-rose-500 text-white ring-4 ring-rose-500/20"
                                    : isCurrent
                                    ? "bg-emerald-500 text-white ring-4 ring-emerald-500/20 shadow-md"
                                    : isPast
                                    ? "bg-emerald-600 text-white"
                                    : isDark
                                    ? "bg-slate-800 text-slate-500"
                                    : "bg-slate-200 text-slate-400"
                                }`}>
                                  {isPast ? "✓" : isFail ? "✕" : sIdx + 1}
                                </div>
                                <span className={`text-[10px] font-medium hidden sm:block ${
                                  isCurrent ? (isFail ? "text-rose-400 font-bold" : "text-emerald-400 font-bold") : "text-slate-400"
                                }`}>
                                  {stageLabels[stgKey] || stgKey}
                                </span>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    );
                  })()}

                  {app.status_history && app.status_history.length > 0 && (
                    <div className={`border-t pt-3 ${isDark ? "border-slate-800" : "border-slate-200"}`}>
                      <p className={`mb-2 text-xs font-semibold ${isDark ? "text-slate-400" : "text-slate-500"}`}>Status history</p>
                      <ol className="flex flex-wrap gap-x-5 gap-y-2">
                        {app.status_history.map((entry, index) => (
                          <li key={`${entry.changed_at}-${index}`} className={`text-xs ${isDark ? "text-slate-300" : "text-slate-600"}`}>
                            <span className="font-medium">{getStatusBadge(entry.to_status).label}</span>
                            <span className="ml-1.5 text-slate-500">{safeFormatDateTime(entry.changed_at)}</span>
                          </li>
                        ))}
                      </ol>
                    </div>
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Withdrawal Confirmation Modal */}
      {confirmWithdrawApp && (
        <Modal
          isOpen={true}
          onClose={() => {
            if (!withdrawingId) {
              setConfirmWithdrawApp(null);
              setWithdrawError(null);
            }
          }}
          title="Withdraw Application"
          description="Confirm withdrawal from active recruiter evaluation."
          maxWidth="max-w-md"
        >
          <div className="space-y-4 pt-2">
            <p className={`text-xs sm:text-sm leading-relaxed ${isDark ? "text-slate-300" : "text-slate-600"}`}>
              Are you sure you want to withdraw your application for{" "}
              <strong className={isDark ? "text-white" : "text-slate-900"}>
                {confirmWithdrawApp.job_title || "this role"}
              </strong>{" "}
              at{" "}
              <strong className={isDark ? "text-white" : "text-slate-900"}>
                {confirmWithdrawApp.company_name || "the hiring organization"}
              </strong>
              ?
            </p>
            <p className="text-xs text-rose-400 bg-rose-500/10 border border-rose-500/20 p-3 rounded-xl">
              This action cannot be undone. Once withdrawn, recruiters will no longer advance your application for this requisition.
            </p>

            {withdrawError && (
              <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/20 text-xs text-rose-400">
                {withdrawError}
              </div>
            )}

            <div className="flex items-center justify-end gap-3 pt-3">
              <button
                type="button"
                onClick={() => {
                  setConfirmWithdrawApp(null);
                  setWithdrawError(null);
                }}
                disabled={Boolean(withdrawingId)}
                className={`px-4 py-2 rounded-xl text-xs font-semibold border transition ${
                  isDark
                    ? "bg-slate-800 border-slate-700 text-slate-300 hover:bg-slate-700"
                    : "bg-slate-100 border-slate-200 text-slate-700 hover:bg-slate-200"
                }`}
              >
                Keep Application
              </button>
              <button
                type="button"
                onClick={handleConfirmWithdraw}
                disabled={Boolean(withdrawingId)}
                className="px-4 py-2 bg-rose-600 hover:bg-rose-500 text-white rounded-xl text-xs font-semibold shadow-xs transition flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
              >
                {withdrawingId ? "Withdrawing..." : "Confirm Withdrawal"}
              </button>
            </div>
          </div>
        </Modal>
      )}
    </div>
    </ProtectedRoute>
  );
}
