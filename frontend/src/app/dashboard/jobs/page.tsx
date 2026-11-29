"use client";

import React, { useState, useEffect, useMemo, useRef } from "react";
import Link from "next/link";
import api, { getApiErrorMessage } from "@/lib/api";
import { useTheme } from "@/lib/theme";
import { useAuth } from "@/lib/auth";
import { resolveActiveResume, onActiveResumeChange, setActiveResumeId } from "@/lib/activeResume";
import {
  IconSearch,
  IconTarget,
  IconBuilding,
  IconBriefcase,
  IconMapPin,
  IconCheckCircle,
  IconAlertTriangle,
  IconDocument,
} from "@/components/Icons";

export interface JobSkill {
  id?: string;
  name: string;
  required: boolean;
  min_years?: number | null;
}

export interface JobWeights {
  skills: number;
  experience: number;
  education: number;
  semantic: number;
}

export interface JobItem {
  id: string;
  title: string;
  department?: string | null;
  location?: string | null;
  employment_type?: string;
  work_arrangement?: string;
  experience_min_years?: number;
  education_required?: string;
  description: string;
  status?: string;
  skills: JobSkill[];
  evaluation_weights?: JobWeights;
  created_at?: string;
  applicant_count?: number;
  matchScore?: number;
  salary?: string;
}

interface ResumeRecord {
  id: string;
  original_filename?: string;
  mime_type: string;
  byte_size: number;
  processing_status: string;
  uploaded_at: string;
}

const PAGE_SIZE = 12;
const FILTER_STORAGE_KEY = "careersync_jobs_filter_state";

function getStoredFilterState() {
  if (typeof window === "undefined") return null;
  try {
    const raw = sessionStorage.getItem(FILTER_STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export default function JobsPage() {
  const { isDark } = useTheme();
  const { user } = useAuth();
  const lastRequestedResumeIdRef = useRef<string | null>(null);
  const recommendationsCacheRef = useRef<Map<string, JobItem[]>>(new Map());

  const [jobs, setJobs] = useState<JobItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [jobsLoading, setJobsLoading] = useState(false);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [searchTerm, setSearchTerm] = useState(() => getStoredFilterState()?.searchTerm || "");
  const [debouncedSearch, setDebouncedSearch] = useState(() => getStoredFilterState()?.searchTerm || "");
  const [selectedCategory, setSelectedCategory] = useState(() => getStoredFilterState()?.selectedCategory || "all");
  const [selectedArrangement, setSelectedArrangement] = useState(() => getStoredFilterState()?.selectedArrangement || "all");
  const [selectedExpLevel, setSelectedExpLevel] = useState(() => getStoredFilterState()?.selectedExpLevel || "all");
  const [sortBy, setSortBy] = useState<"recent" | "exp_asc" | "exp_desc" | "title">(
    () => getStoredFilterState()?.sortBy || "recent"
  );
  const [currentPage, setCurrentPage] = useState(1);
  const [hasNextPage, setHasNextPage] = useState(false);

  const [activeTab, setActiveTab] = useState<"directory" | "recommended">(
    () => getStoredFilterState()?.activeTab || "directory"
  );
  const [recommendedJobs, setRecommendedJobs] = useState<JobItem[]>([]);
  const [recommendedLoading, setRecommendedLoading] = useState(false);
  const [recommendedError, setRecommendedError] = useState<string | null>(null);

  const [appliedJobs, setAppliedJobs] = useState<Record<string, boolean>>({});
  const [resumesList, setResumesList] = useState<ResumeRecord[]>([]);
  const [activeResume, setActiveResume] = useState<ResumeRecord | null>(null);
  const [hasCheckedResume, setHasCheckedResume] = useState(false);
  const [statusMessage, setStatusMessage] = useState<{
    type: "success" | "error" | "info";
    text: string;
    showResumeLink?: boolean;
  } | null>(null);
  const [expandedJobId, setExpandedJobId] = useState<string | null>(null);
  const [applyingJobId, setApplyingJobId] = useState<string | null>(null);

  // Persist filter selections to sessionStorage
  useEffect(() => {
    try {
      if (typeof window !== "undefined") {
        sessionStorage.setItem(
          "careersync_job_filters",
          JSON.stringify({
            searchTerm,
            selectedCategory,
            selectedArrangement,
            selectedExpLevel,
            sortBy,
            activeTab,
          })
        );
      }
    } catch {
      // Ignore storage access errors
    }
  }, [searchTerm, selectedCategory, selectedArrangement, selectedExpLevel, sortBy, activeTab]);

  // Debounce search input by 300ms to avoid overwhelming backend on keystrokes
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(searchTerm);
      setCurrentPage(1);
    }, 300);
    return () => clearTimeout(timer);
  }, [searchTerm]);

  // Load user candidate data (applications and resumes) once on mount
  useEffect(() => {
    let isMounted = true;
    const controller = new AbortController();

    const fetchUserData = async () => {
      try {
        const [appsRes, resumesRes] = await Promise.allSettled([
          api.get("/applications/me", { signal: controller.signal }),
          api.get("/profile/resumes", { signal: controller.signal }),
        ]);

        if (!isMounted || controller.signal.aborted) return;

        if (appsRes.status === "fulfilled" && Array.isArray(appsRes.value.data)) {
          const appliedMap: Record<string, boolean> = {};
          for (const app of appsRes.value.data) {
            if (app.job_id) {
              appliedMap[app.job_id] = true;
            }
          }
          setAppliedJobs(appliedMap);
        }

        if (resumesRes.status === "fulfilled" && Array.isArray(resumesRes.value.data) && resumesRes.value.data.length > 0) {
          const resumeList = resumesRes.value.data as ResumeRecord[];
          setResumesList(resumeList);
          setActiveResume(resolveActiveResume(resumeList));
        } else {
          setResumesList([]);
          setActiveResume(resolveActiveResume([]));
        }
        setHasCheckedResume(true);
      } catch (err) {
        if (controller.signal.aborted) return;
        console.warn("Error fetching user applications/resumes:", err);
      }
    };

    void fetchUserData();

    return () => {
      isMounted = false;
      controller.abort();
    };
  }, []);

  // Sync active resume selection across tabs/components
  useEffect(() => {
    return onActiveResumeChange((newResumeId) => {
      if (resumesList.length === 0) return;
      const nextActive = resolveActiveResume(resumesList, user?.id);
      setActiveResume(nextActive);
      if (!nextActive || nextActive.id !== newResumeId) {
        setRecommendedJobs([]);
      }
    });
  }, [resumesList, user?.id]);

  // Fetch server-side open jobs whenever page, debounced search, or arrangement filter changes
  useEffect(() => {
    let isMounted = true;
    const controller = new AbortController();

    const fetchOpenJobs = async () => {
      setJobsLoading(true);
      try {
        const params: Record<string, string | number> = {
          skip: (currentPage - 1) * PAGE_SIZE,
          limit: PAGE_SIZE,
        };

        const trimmedQuery = debouncedSearch.trim();
        if (trimmedQuery) {
          params.q = trimmedQuery.slice(0, 100);
        }

        if (selectedArrangement !== "all") {
          params.work_arrangement = selectedArrangement.slice(0, 50);
        }

        const res = await api.get("/jobs/public/open", {
          params,
          signal: controller.signal,
        });

        if (!isMounted || controller.signal.aborted) return;

        if (Array.isArray(res.data)) {
          setJobs(res.data);
          setHasNextPage(res.data.length === PAGE_SIZE);
          setFetchError(null);
        } else {
          setJobs([]);
          setHasNextPage(false);
          setFetchError("Unable to retrieve open job requisitions from the server.");
        }
      } catch (err) {
        if (controller.signal.aborted) return;
        console.warn("Error fetching server-side jobs:", err);
        if (isMounted) {
          setFetchError("Unable to connect to the jobs directory.");
        }
      } finally {
        if (isMounted && !controller.signal.aborted) {
          setLoading(false);
          setJobsLoading(false);
        }
      }
    };

    void fetchOpenJobs();

    return () => {
      isMounted = false;
      controller.abort();
    };
  }, [currentPage, debouncedSearch, selectedArrangement]);

  // Manual retry handler
  const handleRetry = async () => {
    setLoading(true);
    setJobsLoading(true);
    setFetchError(null);
    try {
      const params: Record<string, string | number> = {
        skip: (currentPage - 1) * PAGE_SIZE,
        limit: PAGE_SIZE,
      };
      if (debouncedSearch.trim()) params.q = debouncedSearch.trim().slice(0, 100);
      if (selectedArrangement !== "all") params.work_arrangement = selectedArrangement.slice(0, 50);

      const [jobsRes, appsRes, resumesRes] = await Promise.allSettled([
        api.get("/jobs/public/open", { params }),
        api.get("/applications/me"),
        api.get("/profile/resumes"),
      ]);

      if (jobsRes.status === "fulfilled" && Array.isArray(jobsRes.value.data)) {
        setJobs(jobsRes.value.data);
        setHasNextPage(jobsRes.value.data.length === PAGE_SIZE);
      } else {
        setJobs([]);
        setHasNextPage(false);
        setFetchError("Unable to retrieve open job requisitions from the server.");
      }

      if (appsRes.status === "fulfilled" && Array.isArray(appsRes.value.data)) {
        const appliedMap: Record<string, boolean> = {};
        for (const app of appsRes.value.data) {
          if (app.job_id) {
            appliedMap[app.job_id] = true;
          }
        }
        setAppliedJobs(appliedMap);
      }

      if (resumesRes.status === "fulfilled" && Array.isArray(resumesRes.value.data) && resumesRes.value.data.length > 0) {
        const resumeList = resumesRes.value.data as ResumeRecord[];
        setResumesList(resumeList);
        setActiveResume(resolveActiveResume(resumeList));
      } else {
        setResumesList([]);
        setActiveResume(resolveActiveResume([]));
      }
      setHasCheckedResume(true);
    } catch {
      setFetchError("Unable to connect to the jobs directory.");
    } finally {
      setLoading(false);
      setJobsLoading(false);
    }
  };

  // Fetch candidate recommendations when recommended tab is active
  useEffect(() => {
    if (activeTab !== "recommended") return;
    let isMounted = true;
    const controller = new AbortController();
    const reqResumeId = activeResume?.id || null;
    lastRequestedResumeIdRef.current = reqResumeId;

    const fetchRecommendations = async () => {
      if (hasCheckedResume && (!activeResume || activeResume.processing_status !== "completed")) {
        setRecommendedJobs([]);
        return;
      }

      // Fast-path client cache for A -> B -> A resume switching
      if (reqResumeId && recommendationsCacheRef.current.has(reqResumeId)) {
        const cached = recommendationsCacheRef.current.get(reqResumeId)!;
        setRecommendedJobs(cached);
        setRecommendedLoading(false);
        return;
      }

      setRecommendedLoading(true);
      setRecommendedError(null);
      try {
        const res = await api.get("/jobs/recommendations", {
          params: activeResume?.id ? { limit: 20, resume_id: activeResume.id } : { limit: 20 },
          signal: controller.signal,
        });

        if (!isMounted || controller.signal.aborted) return;
        if (lastRequestedResumeIdRef.current !== reqResumeId) return;

        if (Array.isArray(res.data)) {
          if (reqResumeId) {
            recommendationsCacheRef.current.set(reqResumeId, res.data);
          }
          setRecommendedJobs(res.data);
        } else {
          setRecommendedJobs([]);
        }
      } catch (err: unknown) {
        if (controller.signal.aborted) return;
        if (lastRequestedResumeIdRef.current !== reqResumeId) return;
        console.warn("Error fetching recommendations:", err);
        if (isMounted) {
          setRecommendedError(
            getApiErrorMessage(
              err,
              "Unable to load recommendations. Make sure your active CV is processed in Resume Studio."
            )
          );
        }
      } finally {
        if (isMounted && !controller.signal.aborted && lastRequestedResumeIdRef.current === reqResumeId) {
          setRecommendedLoading(false);
        }
      }
    };

    void fetchRecommendations();

    return () => {
      isMounted = false;
      controller.abort();
    };
  }, [activeTab, activeResume, hasCheckedResume]);

  const handleRetryRecommendations = async () => {
    if (hasCheckedResume && (!activeResume || activeResume.processing_status !== "completed")) {
      setRecommendedJobs([]);
      setRecommendedError(null);
      return;
    }
    const reqResumeId = activeResume?.id || null;
    lastRequestedResumeIdRef.current = reqResumeId;
    if (reqResumeId) {
      recommendationsCacheRef.current.delete(reqResumeId);
    }
    setRecommendedLoading(true);
    setRecommendedError(null);
    try {
      const res = await api.get("/jobs/recommendations", {
        params: activeResume?.id ? { limit: 20, resume_id: activeResume.id } : { limit: 20 },
      });
      if (lastRequestedResumeIdRef.current !== reqResumeId) return;
      if (Array.isArray(res.data)) {
        setRecommendedJobs(res.data);
      } else {
        setRecommendedJobs([]);
      }
    } catch (err: unknown) {
      if (lastRequestedResumeIdRef.current !== reqResumeId) return;
      setRecommendedError(
        getApiErrorMessage(
          err,
          "Unable to load recommendations. Make sure your active CV is processed in Resume Studio."
        )
      );
    } finally {
      if (lastRequestedResumeIdRef.current === reqResumeId) {
        setRecommendedLoading(false);
      }
    }
  };

  // Quick Filter Chips
  const filterChips = [
    { label: "All Roles", value: "all" },
    { label: "Frontend", value: "frontend" },
    { label: "AI & ML", value: "ai" },
    { label: "DevOps", value: "devops" },
    { label: "Remote Only", value: "remote" },
  ];

  // Dynamic Filtering & Sorting
  const filteredJobs = useMemo(() => {
    const result = jobs.filter((job) => {
      const query = searchTerm.toLowerCase().trim();
      const matchSearch =
        !query ||
        job.title.toLowerCase().includes(query) ||
        job.department?.toLowerCase().includes(query) ||
        job.location?.toLowerCase().includes(query) ||
        (job.skills || []).some((s) => s?.name?.toLowerCase().includes(query)) ||
        job.description.toLowerCase().includes(query);

      const matchArrangement =
        selectedArrangement === "all" ||
        job.work_arrangement?.toLowerCase() === selectedArrangement.toLowerCase();

      const exp = job.experience_min_years ?? 0;
      const matchExp =
        selectedExpLevel === "all" ||
        (selectedExpLevel === "entry" && exp <= 2) ||
        (selectedExpLevel === "mid" && exp > 2 && exp <= 5) ||
        (selectedExpLevel === "senior" && exp > 5);

      const matchCategory =
        selectedCategory === "all" ||
        (selectedCategory === "frontend" &&
          (job.title.toLowerCase().includes("frontend") ||
            (job.skills || []).some((s) => s?.name?.toLowerCase().includes("react")))) ||
        (selectedCategory === "ai" &&
          (job.title.toLowerCase().includes("ai") ||
            (job.skills || []).some((s) =>
              s?.name?.toLowerCase().includes("python") || s?.name?.toLowerCase().includes("pytorch")
            ))) ||
        (selectedCategory === "devops" &&
          (job.title.toLowerCase().includes("devops") ||
            (job.skills || []).some((s) =>
              s?.name?.toLowerCase().includes("kubernetes") || s?.name?.toLowerCase().includes("docker")
            ))) ||
        (selectedCategory === "remote" && job.work_arrangement?.toLowerCase().includes("remote"));

      return matchSearch && matchArrangement && matchExp && matchCategory;
    });

    if (sortBy === "recent") {
      result.sort((a, b) => {
        const timeA = a.created_at ? new Date(a.created_at).getTime() : 0;
        const timeB = b.created_at ? new Date(b.created_at).getTime() : 0;
        return timeB - timeA;
      });
    } else if (sortBy === "exp_asc") {
      result.sort((a, b) => (a.experience_min_years ?? 0) - (b.experience_min_years ?? 0));
    } else if (sortBy === "exp_desc") {
      result.sort((a, b) => (b.experience_min_years ?? 0) - (a.experience_min_years ?? 0));
    } else if (sortBy === "title") {
      result.sort((a, b) => a.title.localeCompare(b.title));
    }

    return result;
  }, [jobs, searchTerm, selectedArrangement, selectedExpLevel, selectedCategory, sortBy]);

  // Server-side bounded pagination with local refinements
  const totalPages = hasNextPage ? currentPage + 1 : Math.max(1, currentPage);
  const safePage = currentPage;
  const paginatedJobs = filteredJobs;

  const handleApply = async (job: JobItem) => {
    const jobId = job.id;
    const jobTitle = job.title;

    if (appliedJobs[jobId] || applyingJobId === jobId) return;

    if (job.status && job.status.toLowerCase() !== "open") {
      setStatusMessage({
        type: "error",
        text: `Requisition "${jobTitle}" is ${job.status} and is no longer accepting submissions.`,
        showResumeLink: false,
      });
      return;
    }

    // Proactive client-side warning if no resume is loaded
    if (hasCheckedResume && !activeResume) {
      setStatusMessage({
        type: "error",
        text: "You haven't uploaded a resume yet. Upload and analyze your CV in AI Resume Studio to apply.",
        showResumeLink: true,
      });
      return;
    }

    try {
      setApplyingJobId(jobId);
      await api.post(`/jobs/${jobId}/applications`, {});
      setAppliedJobs((prev) => ({ ...prev, [jobId]: true }));
      setStatusMessage({
        type: "success",
        text: `Application submitted for "${jobTitle}"! Recruiter notified.`,
        showResumeLink: false,
      });
    } catch (err: unknown) {
      const errResponse = (err as { response?: { status?: number; data?: { detail?: unknown } } })?.response;
      const statusCode = errResponse?.status;
      const serverMsg = getApiErrorMessage(err, "");

      if (statusCode === 409) {
        setAppliedJobs((prev) => ({ ...prev, [jobId]: true }));
        setStatusMessage({
          type: "success",
          text: `You have already applied to "${jobTitle}".`,
          showResumeLink: false,
        });
      } else if (statusCode === 404) {
        setStatusMessage({
          type: "error",
          text: "This job opening is no longer active or accepting applications.",
          showResumeLink: false,
        });
      } else if (statusCode === 422) {
        setStatusMessage({
          type: "error",
          text: serverMsg || "Your uploaded resume requires attention before applying. Please check Resume Studio.",
          showResumeLink: true,
        });
      } else if (statusCode === 400 && serverMsg.toLowerCase().includes("resume")) {
        setStatusMessage({
          type: "error",
          text: "No resume on file. Please upload your resume in Resume Studio before applying.",
          showResumeLink: true,
        });
      } else if (statusCode === 403) {
        setStatusMessage({
          type: "error",
          text: serverMsg || "Only candidate accounts can apply to job requisitions.",
          showResumeLink: false,
        });
      } else {
        setStatusMessage({
          type: "error",
          text: serverMsg || "Failed to submit application. Please upload your resume in Resume Studio first.",
          showResumeLink: serverMsg.toLowerCase().includes("resume") || !serverMsg,
        });
      }
    } finally {
      setApplyingJobId(null);
    }
  };

  const handleSkillClick = (skillName: string) => {
    setSearchTerm(skillName);
    setCurrentPage(1);
  };

  const renderJobCard = (job: JobItem, isRecommendation = false, rankIndex?: number) => {
    const isApplied = !!appliedJobs[job.id];
    const isExpanded = expandedJobId === job.id;
    const isClosed = job.status ? job.status.toLowerCase() !== "open" : false;

    const requiredSkills = (job.skills || []).filter((s) => s.required);
    const preferredSkills = (job.skills || []).filter((s) => !s.required);

    return (
      <div
        key={job.id}
        className={`p-6 rounded-2xl border transition-all duration-300 shadow-xs hover:shadow-md ${
          isDark
            ? "bg-slate-900 border-slate-800 hover:border-emerald-500/40 text-slate-100"
            : "bg-white border-slate-200 hover:border-emerald-500/50 text-slate-900"
        }`}
      >
        <div className="flex flex-col md:flex-row md:items-start justify-between gap-6">
          {/* Job Details */}
          <div className="space-y-3 flex-1">
            <div className="flex flex-wrap items-center gap-2.5">
              <h2 className="text-lg font-bold font-display leading-snug">
                {job.title}
              </h2>

              {isRecommendation && (
                <span className="px-2.5 py-0.5 text-xs font-semibold text-emerald-500 bg-emerald-500/10 border border-emerald-500/30 rounded-md flex items-center gap-1">
                  <IconTarget size={12} />
                  Recommendation #{rankIndex !== undefined ? rankIndex + 1 : 1}
                </span>
              )}

              {/* Status badge */}
              {isClosed ? (
                <span className="px-2.5 py-0.5 text-xs font-semibold text-rose-500 bg-rose-500/10 border border-rose-500/20 rounded-md">
                  Requisition Closed
                </span>
              ) : (
                <span className="px-2.5 py-0.5 text-xs font-medium text-emerald-600 dark:text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 rounded-md">
                  Open Role
                </span>
              )}

              <span className="px-2.5 py-0.5 text-xs font-medium text-teal-600 dark:text-teal-400 bg-teal-500/10 border border-teal-500/20 rounded-md">
                {job.work_arrangement || "Full-time"}
              </span>
            </div>

            {/* Metadata line with SVG icons */}
            <div className={`flex flex-wrap items-center gap-4 text-xs ${isDark ? "text-slate-400" : "text-slate-500"}`}>
              <span className="font-medium flex items-center gap-1.5">
                <IconBuilding size={14} className="text-emerald-500" />
                {job.department || "Engineering"}
              </span>
              <span className="flex items-center gap-1.5">
                <IconMapPin size={14} />
                {job.location || "Remote"}
              </span>
              <span className="flex items-center gap-1.5">
                <IconBriefcase size={14} />
                {job.experience_min_years != null && job.experience_min_years > 0
                  ? `${job.experience_min_years}+ yrs exp`
                  : "Any experience level"}
              </span>
              {job.education_required && job.education_required !== "Any" && (
                <span className="flex items-center gap-1.5">
                  <IconDocument size={14} />
                  {job.education_required}
                </span>
              )}
              {job.created_at && (
                <span className="flex items-center gap-1.5">
                  <IconDocument size={14} />
                  {new Date(job.created_at).toLocaleDateString(undefined, {
                    month: "short",
                    day: "numeric",
                  })}
                </span>
              )}
            </div>

            <p className={`text-xs max-w-3xl leading-relaxed ${isDark ? "text-slate-400" : "text-slate-600"}`}>
              {job.description}
            </p>

            {/* Skill Badges */}
            <div className="space-y-2 pt-1">
              {requiredSkills.length > 0 && (
                <div className="flex flex-wrap gap-1.5 items-center">
                  <span className={`text-xs font-semibold mr-1 ${isDark ? "text-emerald-400" : "text-emerald-600"}`}>
                    Required:
                  </span>
                  {requiredSkills.map((s, idx) => (
                    <button
                      key={`req-${idx}`}
                      type="button"
                      onClick={() => {
                        if (activeTab !== "directory") setActiveTab("directory");
                        handleSkillClick(s.name);
                      }}
                      title={`Filter by ${s.name} (Required)`}
                      className={`px-2.5 py-1 text-xs font-medium rounded-lg border transition cursor-pointer ${
                        isDark
                          ? "bg-emerald-950/40 text-emerald-300 border-emerald-800 hover:bg-emerald-900/60"
                          : "bg-emerald-50 text-emerald-800 border-emerald-300 hover:bg-emerald-100"
                      }`}
                    >
                      {s.name} {s.min_years ? `(${s.min_years}y)` : ""}
                    </button>
                  ))}
                </div>
              )}

              {preferredSkills.length > 0 && (
                <div className="flex flex-wrap gap-1.5 items-center">
                  <span className={`text-xs font-semibold mr-1 ${isDark ? "text-slate-400" : "text-slate-500"}`}>
                    Preferred:
                  </span>
                  {preferredSkills.map((s, idx) => (
                    <button
                      key={`pref-${idx}`}
                      type="button"
                      onClick={() => {
                        if (activeTab !== "directory") setActiveTab("directory");
                        handleSkillClick(s.name);
                      }}
                      title={`Filter by ${s.name} (Preferred)`}
                      className={`px-2.5 py-1 text-xs font-medium rounded-lg border transition cursor-pointer ${
                        isDark
                          ? "bg-slate-950 hover:bg-slate-800 text-slate-300 border-slate-800"
                          : "bg-slate-50 hover:bg-slate-100 text-slate-700 border-slate-200"
                      }`}
                    >
                      {s.name} {s.min_years ? `(${s.min_years}y)` : ""}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Actions Column */}
          <div className={`flex flex-col sm:flex-row md:flex-col items-stretch sm:items-center justify-center gap-2.5 shrink-0 border-t md:border-t-0 pt-4 md:pt-0 ${
            isDark ? "border-slate-800" : "border-slate-100"
          }`}>
            <button
              disabled={isApplied || isClosed || applyingJobId === job.id}
              onClick={() => handleApply(job)}
              className={`px-6 py-2.5 rounded-xl font-semibold text-xs transition-all shadow-md cursor-pointer ${
                isApplied
                  ? isDark
                    ? "bg-slate-800 text-emerald-400 border border-emerald-500/30 cursor-default"
                    : "bg-emerald-50 text-emerald-700 border border-emerald-200 cursor-default"
                  : isClosed
                  ? "bg-slate-800/60 text-slate-500 border border-slate-700/50 cursor-not-allowed"
                  : applyingJobId === job.id
                  ? "bg-emerald-700 text-white cursor-wait opacity-80"
                  : "bg-[#059669] hover:bg-[#047857] text-white hover:shadow-lg hover:shadow-emerald-600/30 hover:-translate-y-0.5"
              }`}
            >
              {isApplied
                ? "✓ Application Sent"
                : isClosed
                ? "Requisition Closed"
                : applyingJobId === job.id
                ? "Submitting..."
                : "Quick Apply"}
            </button>
            <button
              type="button"
              onClick={() => setExpandedJobId(isExpanded ? null : job.id)}
              className={`px-4 py-2 text-xs font-semibold rounded-xl border transition cursor-pointer ${
                isDark
                  ? "bg-slate-950 hover:bg-slate-800 text-slate-300 border-slate-800"
                  : "bg-slate-50 hover:bg-slate-100 text-slate-700 border-slate-200"
              }`}
            >
              {isExpanded ? "Hide Details" : "Role Insights"}
            </button>
          </div>
        </div>

        {/* Expanded Insights Drawer */}
        {isExpanded && (
          <div className={`mt-5 pt-4 border-t space-y-4 text-xs animate-fadeIn ${
            isDark ? "border-slate-800" : "border-slate-100"
          }`}>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className={`p-4 rounded-xl border ${
                isDark ? "bg-slate-950/70 border-slate-800" : "bg-slate-50 border-slate-200"
              }`}>
                <span className="text-xs text-emerald-600 dark:text-emerald-400 font-semibold block mb-1">
                  Role Requirements Breakdown
                </span>
                <div className="space-y-1.5 text-xs text-slate-300">
                  <p>
                    <span className="font-semibold text-slate-400">Required Skills: </span>
                    {requiredSkills.length > 0
                      ? requiredSkills.map((s) => `${s.name}${s.min_years ? ` (${s.min_years}y)` : ""}`).join(", ")
                      : "No mandatory skill filters specified."}
                  </p>
                  <p>
                    <span className="font-semibold text-slate-400">Experience Minimum: </span>
                    {job.experience_min_years != null && job.experience_min_years > 0
                      ? `${job.experience_min_years} continuous years`
                      : "Open to early career / transferable experience"}
                  </p>
                  <p>
                    <span className="font-semibold text-slate-400">Education Standard: </span>
                    {job.education_required || "Any educational background accepted"}
                  </p>
                </div>
              </div>

              <div className={`p-4 rounded-xl border ${
                isDark ? "bg-slate-950/70 border-slate-800" : "bg-slate-50 border-slate-200"
              }`}>
                <span className="text-xs text-teal-600 dark:text-teal-400 font-semibold block mb-1">
                  ATS Evaluation Weighting
                </span>
                {job.evaluation_weights ? (
                  <div className="space-y-2 mt-2">
                    <div className="grid grid-cols-4 gap-2 text-center text-xs font-mono">
                      <div className="p-2 rounded-lg bg-slate-900 border border-slate-800">
                        <span className="block text-slate-400 text-[10px]">Skills</span>
                        <span className="font-bold text-emerald-400">{job.evaluation_weights.skills}%</span>
                      </div>
                      <div className="p-2 rounded-lg bg-slate-900 border border-slate-800">
                        <span className="block text-slate-400 text-[10px]">Experience</span>
                        <span className="font-bold text-teal-400">{job.evaluation_weights.experience}%</span>
                      </div>
                      <div className="p-2 rounded-lg bg-slate-900 border border-slate-800">
                        <span className="block text-slate-400 text-[10px]">Education</span>
                        <span className="font-bold text-blue-400">{job.evaluation_weights.education}%</span>
                      </div>
                      <div className="p-2 rounded-lg bg-slate-900 border border-slate-800">
                        <span className="block text-slate-400 text-[10px]">Semantic</span>
                        <span className="font-bold text-purple-400">{job.evaluation_weights.semantic}%</span>
                      </div>
                    </div>
                    <p className="text-[11px] text-slate-400">
                      Matches are scored objectively by evaluating your resume against these weighted dimensions.
                    </p>
                  </div>
                ) : (
                  <p className={`text-xs leading-relaxed ${isDark ? "text-slate-400" : "text-slate-600"}`}>
                    Standard evaluation weighting applies (Skills 35%, Experience 35%, Education 15%, Semantic 15%).
                  </p>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    );
  };

  return (
    <div className="space-y-6 max-w-6xl mx-auto font-sans">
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
            <div className="flex items-center gap-2 mb-1">
              <span className="w-2 h-2 rounded-full bg-emerald-500 animate-ping" />
              <span className="text-xs font-semibold text-emerald-500 uppercase tracking-wider">
                CareerSync • Role Directory
              </span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-display font-extrabold tracking-tight">
              Opportunities &amp; Job Matches
            </h1>
            <p className={`text-xs sm:text-sm mt-1 max-w-xl ${isDark ? "text-slate-400" : "text-slate-600"}`}>
              Browse verified engineering openings with transparent evaluation weighting and skill prerequisites.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3 shrink-0">
            {activeResume ? (
              <div
                className={`px-3.5 py-2 rounded-xl border text-xs font-medium flex items-center gap-2 ${
                  isDark ? "bg-slate-950 border-slate-800 text-slate-300" : "bg-slate-50 border-slate-200 text-slate-700"
                }`}
              >
                <IconDocument size={15} className="text-emerald-500 shrink-0" />
                <span>Active CV on file</span>
              </div>
            ) : hasCheckedResume ? (
              <Link
                href="/dashboard/resume"
                className="px-3.5 py-2 rounded-xl border border-amber-500/30 bg-amber-500/10 text-amber-500 hover:bg-amber-500/20 text-xs font-semibold flex items-center gap-1.5 transition"
              >
                <IconAlertTriangle size={14} />
                <span>Upload CV to Apply</span>
              </Link>
            ) : null}

            <div
              className={`px-4 py-2.5 rounded-xl border text-xs font-semibold flex items-center gap-2 ${
                isDark
                  ? "bg-slate-950 border-slate-800 text-emerald-400"
                  : "bg-slate-50 border-slate-200 text-emerald-600"
              }`}
            >
              <IconTarget size={16} />
              <span>
                {filteredJobs.length === 0
                  ? "0 Roles Found"
                  : `Page ${currentPage} • ${filteredJobs.length} Roles Loaded`}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Instant Notification Toast */}
      {statusMessage && (
        <div
          role="alert"
          className={`p-4 sm:p-5 rounded-2xl border text-xs font-medium flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-lg animate-fadeIn ${
            statusMessage.type === "error"
              ? isDark
                ? "bg-rose-950/80 border-rose-800 text-rose-200"
                : "bg-rose-50 border-rose-300 text-rose-900 shadow-rose-100"
              : isDark
              ? "bg-emerald-950/80 border-emerald-800 text-emerald-200"
              : "bg-emerald-50 border-emerald-300 text-emerald-900 shadow-emerald-100"
          }`}
        >
          <div className="flex items-center gap-3">
            {statusMessage.type === "error" ? (
              <IconAlertTriangle
                size={20}
                className={isDark ? "text-rose-400 shrink-0" : "text-rose-600 shrink-0"}
              />
            ) : (
              <IconCheckCircle
                size={20}
                className={isDark ? "text-emerald-400 shrink-0" : "text-emerald-600 shrink-0"}
              />
            )}
            <div className="space-y-0.5">
              <p className="font-semibold text-sm leading-snug">{statusMessage.text}</p>
              {statusMessage.showResumeLink && (
                <p className={`text-xs ${isDark ? "text-rose-300" : "text-rose-700"}`}>
                  Upload your CV in{" "}
                  <Link
                    href="/dashboard/resume"
                    className="underline font-bold hover:text-white transition"
                  >
                    AI Resume Studio →
                  </Link>{" "}
                  to enable one-click Quick Apply.
                </p>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2 self-end sm:self-center">
            {statusMessage.type === "success" && (
              <Link
                href="/dashboard/applications"
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
                  isDark
                    ? "bg-emerald-500 text-slate-950 hover:bg-emerald-400"
                    : "bg-emerald-600 text-white hover:bg-emerald-700"
                }`}
              >
                Track in My Applications →
              </Link>
            )}
            {statusMessage.showResumeLink && (
              <Link
                href="/dashboard/resume"
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
                  isDark
                    ? "bg-rose-900 hover:bg-rose-800 text-rose-100"
                    : "bg-rose-600 hover:bg-rose-700 text-white"
                }`}
              >
                Go to Resume Studio
              </Link>
            )}
            <button
              type="button"
              onClick={() => setStatusMessage(null)}
              aria-label="Dismiss notification"
              className={`p-1.5 rounded-lg text-sm font-bold transition cursor-pointer ${
                isDark
                  ? "text-rose-400 hover:text-white hover:bg-rose-900/60"
                  : "text-rose-700 hover:text-rose-950 hover:bg-rose-200"
              }`}
            >
              ✕
            </button>
          </div>
        </div>
      )}

      {/* Navigation View Switcher */}
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={() => setActiveTab("directory")}
          className={`px-4 py-2.5 rounded-xl text-xs font-semibold transition cursor-pointer flex items-center gap-2 ${
            activeTab === "directory"
              ? "bg-[#059669] text-white shadow-sm"
              : isDark
              ? "bg-slate-900 hover:bg-slate-800 text-slate-300 border border-slate-800"
              : "bg-slate-100 hover:bg-slate-200 text-slate-700 border border-slate-200"
          }`}
        >
          <IconSearch size={15} />
          <span>Job Directory</span>
        </button>

        <button
          type="button"
          onClick={() => setActiveTab("recommended")}
          className={`px-4 py-2.5 rounded-xl text-xs font-semibold transition cursor-pointer flex items-center gap-2 ${
            activeTab === "recommended"
              ? "bg-[#059669] text-white shadow-sm"
              : isDark
              ? "bg-slate-900 hover:bg-slate-800 text-slate-300 border border-slate-800"
              : "bg-slate-100 hover:bg-slate-200 text-slate-700 border border-slate-200"
          }`}
        >
          <IconTarget size={15} />
          <span>Recommended For You</span>
          {activeResume && (
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
          )}
        </button>
      </div>

      {activeTab === "recommended" ? (
        <div className="space-y-4 animate-fadeIn">
          {/* Explanation Banner */}
          <div
            className={`p-5 rounded-2xl border flex flex-col sm:flex-row sm:items-center justify-between gap-4 ${
              isDark
                ? "bg-slate-900 border-slate-800 text-slate-100"
                : "bg-emerald-50/70 border-emerald-200 text-slate-900"
            }`}
          >
            <div className="flex items-start gap-3">
              <div className="w-9 h-9 rounded-xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center shrink-0 text-emerald-500">
                <IconTarget size={18} />
              </div>
              <div className="space-y-0.5">
                <h2 className="text-sm font-bold">
                  Algorithmic Resume Match Recommendations
                </h2>
                <p className={`text-xs ${isDark ? "text-slate-400" : "text-slate-600"}`}>
                  Ranked by backend matching evaluation against your active resume. Scores are based on available resume criteria and formal evaluation.
                </p>
              </div>
            </div>
            {activeResume && (
              <span className="text-xs font-semibold px-3 py-1.5 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-emerald-500 shrink-0 self-start sm:self-center">
                ✓ Active Resume Linked
              </span>
            )}
          </div>

          {/* Recommended Content */}
          {recommendedLoading ? (
            <div className="space-y-4">
              {[1, 2, 3].map((skeleton) => (
                <div
                  key={skeleton}
                  className="p-6 rounded-2xl bg-slate-900/60 border border-slate-800 relative overflow-hidden"
                >
                  <div className="animate-shimmer absolute inset-0 pointer-events-none" />
                  <div className="flex items-start justify-between gap-4">
                    <div className="space-y-3 flex-1">
                      <div className="flex items-center gap-3">
                        <div className="w-48 h-6 bg-slate-800 rounded-lg" />
                        <div className="w-20 h-5 bg-slate-800 rounded-full" />
                      </div>
                      <div className="w-64 h-4 bg-slate-800/70 rounded-md" />
                    </div>
                    <div className="w-32 h-10 bg-slate-800 rounded-xl" />
                  </div>
                </div>
              ))}
            </div>
          ) : recommendedError ? (
            <div className="p-12 text-center text-rose-400 rounded-2xl bg-rose-500/10 border border-rose-500/20 space-y-3">
              <div className="w-12 h-12 rounded-2xl bg-rose-500/20 border border-rose-500/30 flex items-center justify-center mx-auto text-rose-400">
                <IconAlertTriangle size={22} />
              </div>
              <p className="text-base font-bold text-slate-200">Unable to Load Recommendations</p>
              <p className="text-xs text-rose-300 max-w-sm mx-auto">{recommendedError}</p>
              <button
                type="button"
                onClick={() => void handleRetryRecommendations()}
                className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold rounded-xl border border-slate-700 transition cursor-pointer"
              >
                Retry Recommendations
              </button>
            </div>
          ) : hasCheckedResume && (!activeResume || activeResume.processing_status !== "completed") ? (
            <div className="p-12 text-center text-slate-400 rounded-2xl bg-slate-900/60 border border-slate-800 space-y-4">
              <div className="w-12 h-12 rounded-2xl bg-amber-500/10 border border-amber-500/20 flex items-center justify-center mx-auto text-amber-400">
                <IconAlertTriangle size={22} />
              </div>
              <div className="space-y-1">
                <p className="text-base font-bold text-slate-200">
                  {!activeResume
                    ? "No Resume on File"
                    : activeResume.processing_status === "needs_attention"
                    ? "Selected Resume Requires Attention"
                    : "Selected Resume Under Analysis"}
                </p>
                <p className="text-xs text-slate-400 max-w-md mx-auto">
                  {!activeResume
                    ? "Personalized job recommendations are generated by analyzing your skills and experience against verified requisitions. Upload and analyze your CV in AI Resume Studio to activate recommendations."
                    : activeResume.processing_status === "needs_attention"
                    ? "Your selected resume could not be fully analyzed. Please visit AI Resume Studio to inspect or re-upload your resume."
                    : `Your selected resume is currently being analyzed (${activeResume.processing_status}). Recommendations will become available automatically once analysis completes.`}
                </p>
              </div>

              {(() => {
                const otherCompleted = resumesList.find(
                  (r) => r.processing_status === "completed" && r.id !== activeResume?.id
                );
                if (otherCompleted) {
                  return (
                    <div className="pt-2">
                      <button
                        type="button"
                        onClick={() => {
                          setActiveResumeId(otherCompleted.id, user?.id);
                          setActiveResume(otherCompleted);
                        }}
                        className="inline-flex items-center gap-2 px-4 py-2 bg-slate-800 hover:bg-slate-700 text-emerald-400 text-xs font-semibold rounded-xl border border-emerald-500/30 transition cursor-pointer"
                      >
                        <IconCheckCircle size={14} />
                        Switch to completed resume ({otherCompleted.original_filename || "Resume"}) →
                      </button>
                    </div>
                  );
                }
                return null;
              })()}

              <div>
                <Link
                  href="/dashboard/resume"
                  className="inline-flex items-center gap-2 px-5 py-2.5 bg-[#059669] hover:bg-[#047857] text-white text-xs font-semibold rounded-xl transition shadow-md"
                >
                  <IconDocument size={14} />
                  Open AI Resume Studio →
                </Link>
              </div>
            </div>
          ) : recommendedJobs.length === 0 ? (
            <div className="p-12 text-center text-slate-400 rounded-2xl bg-slate-900/60 border border-slate-800 space-y-4">
              <div className="w-12 h-12 rounded-2xl bg-slate-800/80 border border-slate-700/60 flex items-center justify-center mx-auto text-slate-400">
                <IconTarget size={22} />
              </div>
              <div className="space-y-1">
                <p className="text-base font-bold text-slate-200">No Current Recommendations</p>
                <p className="text-xs text-slate-400 max-w-md mx-auto">
                  No active requisitions matched your current resume profile. Browse all available positions in the Job Directory or update your resume in Resume Studio.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setActiveTab("directory")}
                className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-emerald-400 text-xs font-semibold rounded-xl border border-slate-700 transition cursor-pointer"
              >
                Browse Job Directory →
              </button>
            </div>
          ) : (
            <div className="space-y-4">
              {recommendedJobs.map((job, idx) => renderJobCard(job, true, idx))}
            </div>
          )}
        </div>
      ) : (
        <div className="space-y-6">
          {/* Search Input & Multi-Filter Controls */}
      <div
        className={`p-5 rounded-2xl border space-y-4 shadow-sm ${
          isDark ? "bg-slate-900 border-slate-800" : "bg-white border-slate-200"
        }`}
      >
        <div className="grid grid-cols-1 md:grid-cols-12 gap-3">
          {/* Main Search Input */}
          <div className="relative md:col-span-5 w-full">
            <div className={`absolute left-3.5 top-3.5 ${isDark ? "text-slate-400" : "text-slate-400"}`}>
              <IconSearch size={16} />
            </div>
            <input
              type="text"
              aria-label="Search jobs"
              placeholder="Search title, department, skill, or location..."
              value={searchTerm}
              onChange={(e) => {
                setSearchTerm(e.target.value);
                setCurrentPage(1);
              }}
              className={`w-full text-xs rounded-xl pl-10 pr-10 py-3 border focus:outline-none focus:border-emerald-500 transition ${
                isDark
                  ? "bg-slate-950 border-slate-800 text-slate-100 placeholder:text-slate-600"
                  : "bg-slate-50 border-slate-200 text-slate-900 placeholder:text-slate-400"
              }`}
            />
            {searchTerm && (
              <button
                type="button"
                onClick={() => {
                  setSearchTerm("");
                  setCurrentPage(1);
                }}
                aria-label="Clear search"
                className="absolute right-3.5 top-3 text-slate-400 hover:text-slate-200 text-sm cursor-pointer"
              >
                ✕
              </button>
            )}
          </div>

          {/* Work Arrangement Filter */}
          <select
            value={selectedArrangement}
            onChange={(e) => {
              setSelectedArrangement(e.target.value);
              setCurrentPage(1);
            }}
            aria-label="Filter by work arrangement"
            className={`md:col-span-2 text-xs font-semibold rounded-xl px-3.5 py-3 border focus:outline-none focus:border-emerald-500 transition cursor-pointer ${
              isDark
                ? "bg-slate-950 border-slate-800 text-slate-100"
                : "bg-slate-50 border-slate-200 text-slate-900"
            }`}
          >
            <option value="all">All Arrangements</option>
            <option value="remote">Remote</option>
            <option value="hybrid">Hybrid</option>
            <option value="on-site">On-site</option>
          </select>

          {/* Experience Level Filter */}
          <select
            value={selectedExpLevel}
            onChange={(e) => {
              setSelectedExpLevel(e.target.value);
              setCurrentPage(1);
            }}
            aria-label="Filter by experience level"
            className={`md:col-span-2 text-xs font-semibold rounded-xl px-3.5 py-3 border focus:outline-none focus:border-emerald-500 transition cursor-pointer ${
              isDark
                ? "bg-slate-950 border-slate-800 text-slate-100"
                : "bg-slate-50 border-slate-200 text-slate-900"
            }`}
          >
            <option value="all">All Experience Levels</option>
            <option value="entry">Entry (0–2 years)</option>
            <option value="mid">Mid-level (3–5 years)</option>
            <option value="senior">Senior (5+ years)</option>
          </select>

          {/* Sort Dropdown */}
          <select
            value={sortBy}
            onChange={(e) => {
              setSortBy(e.target.value as "recent" | "exp_asc" | "exp_desc" | "title");
              setCurrentPage(1);
            }}
            aria-label="Sort roles"
            className={`md:col-span-3 text-xs font-semibold rounded-xl px-3.5 py-3 border focus:outline-none focus:border-emerald-500 transition cursor-pointer ${
              isDark
                ? "bg-slate-950 border-slate-800 text-slate-100"
                : "bg-slate-50 border-slate-200 text-slate-900"
            }`}
          >
            <option value="recent">Sort: Most Recent</option>
            <option value="exp_asc">Sort: Min Experience (Low → High)</option>
            <option value="exp_desc">Sort: Min Experience (High → Low)</option>
            <option value="title">Sort: Role Title (A → Z)</option>
          </select>
        </div>

        {/* Quick Filter Chips & Result Counter */}
        <div className={`flex flex-wrap items-center justify-between gap-3 pt-2 border-t ${isDark ? "border-slate-800" : "border-slate-100"}`}>
          <div className="flex flex-wrap items-center gap-2">
            <span className={`text-xs font-semibold mr-1 ${isDark ? "text-slate-400" : "text-slate-500"}`}>
              Quick Filter:
            </span>
            {filterChips.map((chip) => {
              const isActive = selectedCategory === chip.value;
              return (
                <button
                  key={chip.value}
                  type="button"
                  onClick={() => {
                    setSelectedCategory(chip.value);
                    setCurrentPage(1);
                  }}
                  className={`px-3 py-1 rounded-lg text-xs font-semibold transition-all cursor-pointer ${
                    isActive
                      ? "bg-[#059669] text-white shadow-xs"
                      : isDark
                      ? "bg-slate-950 text-slate-400 hover:text-slate-200 border border-slate-800"
                      : "bg-slate-100 text-slate-700 hover:text-slate-900 border border-slate-200"
                  }`}
                >
                  {chip.label}
                </button>
              );
            })}
          </div>

          <div className={`text-xs font-medium ${isDark ? "text-slate-400" : "text-slate-500"}`}>
            Showing roles {filteredJobs.length === 0 ? 0 : (currentPage - 1) * PAGE_SIZE + 1}–
            {(currentPage - 1) * PAGE_SIZE + filteredJobs.length} (Page {currentPage})
          </div>
        </div>

        <div className={`text-[11px] pt-2 border-t flex items-center justify-between gap-2 ${isDark ? "border-slate-800 text-slate-400" : "border-slate-100 text-slate-500"}`}>
          <div>
            <span className="font-semibold text-emerald-500">Live Backend Query:</span> Keyword search &amp; arrangement filter the full database. Experience &amp; sorting refine the retrieved page.
          </div>
          {jobsLoading && (
            <span className="text-emerald-500 font-medium animate-pulse text-[11px]">
              Fetching from server...
            </span>
          )}
        </div>
      </div>

      {/* Job Cards Listing */}
      <div className="space-y-4">
        {loading ? (
          /* Animated Skeleton Loading State */
          <div className="space-y-4">
            {[1, 2, 3].map((skeleton) => (
              <div
                key={skeleton}
                className="p-6 rounded-2xl bg-slate-900/60 border border-slate-800 relative overflow-hidden"
              >
                <div className="animate-shimmer absolute inset-0 pointer-events-none" />
                <div className="flex items-start justify-between gap-4">
                  <div className="space-y-3 flex-1">
                    <div className="flex items-center gap-3">
                      <div className="w-48 h-6 bg-slate-800 rounded-lg" />
                      <div className="w-20 h-5 bg-slate-800 rounded-full" />
                    </div>
                    <div className="w-64 h-4 bg-slate-800/70 rounded-md" />
                    <div className="w-full max-w-xl h-3.5 bg-slate-800/50 rounded-md" />
                    <div className="flex gap-2 pt-2">
                      <div className="w-16 h-6 bg-slate-800 rounded-md" />
                      <div className="w-20 h-6 bg-slate-800 rounded-md" />
                      <div className="w-16 h-6 bg-slate-800 rounded-md" />
                    </div>
                  </div>
                  <div className="w-32 h-10 bg-slate-800 rounded-xl" />
                </div>
              </div>
            ))}
          </div>
        ) : fetchError ? (
          /* API Failure State with Retry */
          <div className="p-12 text-center text-rose-400 rounded-2xl bg-rose-500/10 border border-rose-500/20 space-y-3">
            <div className="w-12 h-12 rounded-2xl bg-rose-500/20 border border-rose-500/30 flex items-center justify-center mx-auto text-rose-400">
              <IconAlertTriangle size={22} />
            </div>
            <p className="text-base font-bold text-slate-200">Failed to Load Opportunities</p>
            <p className="text-xs text-rose-300 max-w-sm mx-auto">
              {fetchError}
            </p>
            <button
              onClick={() => void handleRetry()}
              className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold rounded-xl border border-slate-700 transition cursor-pointer"
            >
              Retry Connection
            </button>
          </div>
        ) : filteredJobs.length === 0 ? (
          /* Empty Search / Filter State with Suggestions */
          <div className="p-12 text-center text-slate-400 rounded-2xl bg-slate-900/60 border border-slate-800 space-y-4">
            <div className="w-12 h-12 rounded-2xl bg-slate-800/80 border border-slate-700/60 flex items-center justify-center mx-auto text-slate-400">
              <IconSearch size={22} />
            </div>
            <div className="space-y-1">
              <p className="text-base font-bold text-slate-200">No matching jobs found</p>
              <p className="text-xs text-slate-400 max-w-md mx-auto">
                No active roles match your search filters
                {searchTerm ? ` for "${searchTerm}"` : ""}. Try adjusting your criteria or explore recommended skills.
              </p>
            </div>

            <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
              <span className="text-xs text-slate-500">Suggested searches:</span>
              {["React", "Python", "Docker", "Remote", "Engineering"].map((term) => (
                <button
                  key={term}
                  type="button"
                  onClick={() => {
                    setSearchTerm(term);
                    setCurrentPage(1);
                  }}
                  className="px-2.5 py-1 text-xs rounded-lg border border-slate-700 bg-slate-800/50 hover:bg-slate-800 text-slate-300 transition"
                >
                  {term}
                </button>
              ))}
            </div>

            <button
              onClick={() => {
                setSearchTerm("");
                setSelectedCategory("all");
                setSelectedArrangement("all");
                setSelectedExpLevel("all");
                setSortBy("recent");
                setCurrentPage(1);
              }}
              className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-emerald-400 text-xs font-semibold rounded-xl border border-slate-700 transition cursor-pointer"
            >
              Reset All Filters
            </button>
          </div>
        ) : (
          /* Paginated Job Cards */
          paginatedJobs.map((job) => renderJobCard(job, false))
        )}
      </div>

      {/* Pagination Navigation Controls */}
      {(totalPages > 1 || currentPage > 1 || hasNextPage) && (
        <div
          role="navigation"
          aria-label="Job listings pagination"
          className={`p-4 rounded-2xl border flex flex-col sm:flex-row items-center justify-between gap-3 ${
            isDark ? "bg-slate-900 border-slate-800" : "bg-white border-slate-200"
          }`}
        >
          <div className={`text-xs ${isDark ? "text-slate-400" : "text-slate-600"}`}>
            Page <span className="font-semibold text-emerald-500">{safePage}</span>
            {hasNextPage ? (
              <span className="text-slate-400"> (more roles available on server)</span>
            ) : (
              <span> of {totalPages}</span>
            )}
          </div>

          <div className="flex items-center gap-1.5">
            <button
              type="button"
              disabled={safePage <= 1 || jobsLoading}
              onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
              className={`px-3 py-1.5 text-xs font-semibold rounded-lg border transition ${
                safePage <= 1 || jobsLoading
                  ? "opacity-40 cursor-not-allowed border-transparent text-slate-500"
                  : isDark
                  ? "bg-slate-950 hover:bg-slate-800 text-slate-200 border-slate-800 cursor-pointer"
                  : "bg-slate-100 hover:bg-slate-200 text-slate-800 border-slate-200 cursor-pointer"
              }`}
            >
              ← Previous
            </button>

            <button
              type="button"
              aria-current="page"
              className="w-8 h-8 text-xs font-semibold rounded-lg border bg-[#059669] text-white border-emerald-600 font-bold"
            >
              {safePage}
            </button>

            {hasNextPage && (
              <button
                type="button"
                onClick={() => setCurrentPage((p) => p + 1)}
                className={`w-8 h-8 text-xs font-semibold rounded-lg border transition cursor-pointer ${
                  isDark
                    ? "bg-slate-950 hover:bg-slate-800 text-slate-300 border-slate-800"
                    : "bg-slate-50 hover:bg-slate-100 text-slate-700 border-slate-200"
                }`}
              >
                {safePage + 1}
              </button>
            )}

            <button
              type="button"
              disabled={!hasNextPage || jobsLoading}
              onClick={() => setCurrentPage((p) => p + 1)}
              className={`px-3 py-1.5 text-xs font-semibold rounded-lg border transition ${
                !hasNextPage || jobsLoading
                  ? "opacity-40 cursor-not-allowed border-transparent text-slate-500"
                  : isDark
                  ? "bg-slate-950 hover:bg-slate-800 text-slate-200 border-slate-800 cursor-pointer"
                  : "bg-slate-100 hover:bg-slate-200 text-slate-800 border-slate-200 cursor-pointer"
              }`}
            >
              Next →
            </button>
          </div>
        </div>
      )}
        </div>
      )}
    </div>
  );
}
