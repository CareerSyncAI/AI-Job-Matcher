"use client";

import React, { useState, useEffect, useRef, Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import api, { getApiErrorMessage } from "@/lib/api";
import {
  APPLICATION_STATUS_LABELS,
  NEXT_APPLICATION_STATUS,
  canTransitionStatus,
  normalizeApplicationStatus,
  type ApplicationStatus,
} from "@/lib/applicationStatus";
import { useTheme } from "@/lib/theme";
import { Modal } from "@/components/Modal";
import {
  IconUsers,
  IconSearch,
  IconMapPin,
  IconBriefcase,
} from "@/components/Icons";

interface CandidateEvidenceItem {
  requirement: string;
  claim: string;
  sourceText?: string | null;
  type: string;
  details?: string | null;
}

interface CandidateCardDTO {
  id: string;
  application_id: string;
  jobId: string;
  name: string;
  currentRole?: string | null;
  location?: string | null;
  experienceYears: number;
  education?: string | null;
  skills: string[];
  matchScore: number;
  skillScore: number;
  experienceScore: number;
  educationScore: number;
  semanticScore: number;
  matchedSkills: string[];
  transferableSkills: string[];
  missingSkills: string[];
  status: string;
  evidence: CandidateEvidenceItem[];
  recruiterNotes?: string | null;
}

interface JobSummary {
  id: string;
  title: string;
  status: string;
  applicant_count: number;
}

export default function RecruiterCandidatesPage() {
  return (
    <Suspense fallback={<div className="p-8 text-center text-xs text-slate-400">Loading candidates directory...</div>}>
      <RecruiterCandidatesContent />
    </Suspense>
  );
}

function RecruiterCandidatesContent() {
  const { isDark } = useTheme();
  const searchParams = useSearchParams();
  const requestedJobId = searchParams.get("jobId");

  const [jobs, setJobs] = useState<JobSummary[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string>("");
  const [candidates, setCandidates] = useState<CandidateCardDTO[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedSkill, setSelectedSkill] = useState<string>("All");
  const [selectedCandidate, setSelectedCandidate] = useState<CandidateCardDTO | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [uploadingResume, setUploadingResume] = useState(false);
  const [savingApplicationId, setSavingApplicationId] = useState<string | null>(null);
  const [uploadFeedback, setUploadFeedback] = useState<{ type: "success" | "error"; message: string } | null>(null);
  const [noteInput, setNoteInput] = useState("");
  const [savingNote, setSavingNote] = useState(false);

  // Fetch recruiter's jobs on mount
  useEffect(() => {
    let isMounted = true;
    const fetchJobs = async () => {
      try {
        setLoading(true);
        const res = await api.get("/jobs");
        if (!isMounted) return;
        const jobsList: JobSummary[] = Array.isArray(res.data) ? res.data : [];
        setJobs(jobsList);
        if (jobsList.length > 0) {
          const matchRequested = requestedJobId && jobsList.some((j) => j.id === requestedJobId);
          setSelectedJobId(matchRequested ? requestedJobId : jobsList[0].id);
          setFetchError(null);
        } else {
          setCandidates([]);
        }
      } catch (err) {
        if (!isMounted) return;
        console.error("Failed to load recruiter jobs:", err);
        setFetchError("Unable to load recruiter requisitions from the server.");
      } finally {
        if (isMounted) setLoading(false);
      }
    };
    void fetchJobs();
    return () => {
      isMounted = false;
    };
  }, [requestedJobId]);

  // Fetch candidate applications whenever selectedJobId changes
  useEffect(() => {
    if (!selectedJobId) {
      return;
    }

    let isMounted = true;
    const fetchCandidates = async () => {
      try {
        setLoading(true);
        const res = await api.get(`/jobs/${selectedJobId}/candidates`);
        if (isMounted) {
          const list: CandidateCardDTO[] = Array.isArray(res.data) ? res.data : [];
          setCandidates(
            list.map((candidate) => ({
              ...candidate,
              status: normalizeApplicationStatus(candidate.status) || candidate.status,
            }))
          );
        }
      } catch (err) {
        console.error("Failed to load job candidates:", err);
        if (isMounted) {
          setCandidates([]);
        }
      } finally {
        if (isMounted) {
          setLoading(false);
        }
      }
    };
    void fetchCandidates();

    return () => {
      isMounted = false;
    };
  }, [selectedJobId]);

  // Derive unique skills across all loaded candidates
  const allSkills = [
    "All",
    ...Array.from(
      new Set(
        candidates.flatMap((c) => [...(c.skills || []), ...(c.matchedSkills || [])])
      )
    ).slice(0, 8),
  ];

  const filteredCandidates = candidates.filter((c) => {
    const candidateSkills = [...(c.skills || []), ...(c.matchedSkills || [])];
    if (selectedSkill !== "All" && !candidateSkills.some((s) => s.toLowerCase() === selectedSkill.toLowerCase())) {
      return false;
    }
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      const matchName = (c.name || "").toLowerCase().includes(q);
      const matchRole = (c.currentRole || "").toLowerCase().includes(q);
      const matchSkill = candidateSkills.some((s) => s.toLowerCase().includes(q));
      return matchName || matchRole || matchSkill;
    }
    return true;
  });

  const handleStatusTransition = async (candidate: CandidateCardDTO, targetStatus: ApplicationStatus) => {
    if (!canTransitionStatus(candidate.status, targetStatus) || savingApplicationId) return;

    if (targetStatus === "rejected" || targetStatus === "hired") {
      const actionName = targetStatus === "rejected" ? "reject this candidate" : "mark this candidate as hired";
      if (
        typeof window !== "undefined" &&
        !window.confirm(`Are you sure you want to ${actionName}? This will advance the application status to ${targetStatus}.`)
      ) {
        return;
      }
    }

    setSavingApplicationId(candidate.application_id);
    setUploadFeedback(null);
    try {
      await api.patch(`/applications/${candidate.application_id}/status`, {
        status: targetStatus,
      });
      setCandidates((prev) =>
        prev.map((c) =>
          c.application_id === candidate.application_id ? { ...c, status: targetStatus } : c
        )
      );
      if (selectedCandidate?.application_id === candidate.application_id) {
        setSelectedCandidate({ ...selectedCandidate, status: targetStatus });
      }
    } catch (err) {
      console.error("Failed to update candidate status:", err);
      setUploadFeedback({
        type: "error",
        message: getApiErrorMessage(err, "The application status could not be updated. Please try again."),
      });
    } finally {
      setSavingApplicationId(null);
    }
  };

  const handleUploadResume = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !selectedJobId) return;

    const ext = file.name.split(".").pop()?.toLowerCase();
    if (ext !== "pdf" && ext !== "docx") {
      setUploadFeedback({
        type: "error",
        message: "Only PDF and DOCX resume formats are supported.",
      });
      return;
    }

    if (file.size === 0) {
      setUploadFeedback({
        type: "error",
        message: "The selected file is empty.",
      });
      return;
    }

    if (file.size > 10 * 1024 * 1024) {
      setUploadFeedback({
        type: "error",
        message: "Resume file size exceeds maximum limit of 10MB.",
      });
      return;
    }

    try {
      setUploadingResume(true);
      setUploadFeedback(null);
      const formData = new FormData();
      formData.append("file", file);

      await api.post(`/jobs/${selectedJobId}/resumes`, formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });

      setUploadFeedback({
        type: "success",
        message: `Successfully uploaded and evaluated "${file.name}".`,
      });

      // Refresh candidate list for current job
      const res = await api.get(`/jobs/${selectedJobId}/candidates`);
      setCandidates(Array.isArray(res.data) ? res.data : []);

      // Also refresh jobs summary to update applicant count
      const jobsRes = await api.get("/jobs");
      if (Array.isArray(jobsRes.data)) {
        setJobs(jobsRes.data);
      }
    } catch (err: unknown) {
      console.error("Failed to upload resume to job:", err);
      const detail = getApiErrorMessage(err, "Failed to upload and evaluate resume. Please try again.");
      setUploadFeedback({
        type: "error",
        message: detail,
      });
    } finally {
      setUploadingResume(false);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
    }
  };

  const handleAddNote = async (candidate: CandidateCardDTO) => {
    if (!noteInput.trim()) return;
    try {
      setSavingNote(true);
      await api.post(`/applications/${candidate.application_id}/notes`, {
        body: noteInput.trim(),
      });
      const updatedNotes = candidate.recruiterNotes
        ? `${candidate.recruiterNotes}\n• ${noteInput.trim()}`
        : noteInput.trim();

      setCandidates((prev) =>
        prev.map((c) =>
          c.application_id === candidate.application_id
            ? { ...c, recruiterNotes: updatedNotes }
            : c
        )
      );
      if (selectedCandidate?.application_id === candidate.application_id) {
        setSelectedCandidate({ ...selectedCandidate, recruiterNotes: updatedNotes });
      }
      setNoteInput("");
    } catch (err) {
      console.error("Failed to save note:", err);
    } finally {
      setSavingNote(false);
    }
  };

  const shortlistedCount = candidates.filter((c) => c.status === "shortlisted").length;

  return (
    <div className="space-y-8 animate-fadeIn max-w-6xl mx-auto font-sans">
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
                <IconUsers size={20} />
              </div>
              <h1 className="font-display text-2xl font-bold tracking-tight">Talent Discovery &amp; Sourcing</h1>
            </div>
            <p className={`text-sm ${isDark ? "text-slate-400" : "text-slate-600"}`}>
              Explore verified candidate profiles scored by deterministic skill affinity against your open requisitions.
            </p>
          </div>

          <div className="flex items-center gap-4">
            <div
              className={`px-4 py-2 rounded-xl border text-xs font-semibold ${
                isDark ? "bg-slate-950 border-slate-800 text-slate-300" : "bg-slate-100 border-slate-200 text-slate-700"
              }`}
            >
              Shortlisted: <strong className={`font-mono ${isDark ? "text-emerald-400" : "text-emerald-700"}`}>{shortlistedCount}</strong>
            </div>
          </div>
        </div>
      </div>

      {/* Recruiter Evaluation Transparency Notice */}
      <div
        className={`p-4 rounded-xl border text-xs flex items-center justify-between gap-3 ${
          isDark
            ? "bg-slate-900/60 border-slate-800 text-slate-300"
            : "bg-slate-50 border-slate-200 text-slate-700"
        }`}
      >
        <p>
          <span className="font-semibold text-emerald-500">Deterministic Match Index: </span>
          Scores represent algorithmic requirement alignment against the job specification. Hiring decisions remain the sole discretion of the hiring team.
        </p>
      </div>

      {/* Job Requisition Selector */}
      <div
        className={`p-5 rounded-2xl border flex flex-col sm:flex-row sm:items-center justify-between gap-4 ${
          isDark ? "bg-slate-900 border-slate-800" : "bg-white border-slate-200 shadow-xs"
        }`}
      >
        <div className="flex flex-wrap items-center gap-3">
          <IconBriefcase size={18} className={isDark ? "text-emerald-400" : "text-emerald-700"} />
          <span className={`text-xs font-semibold ${isDark ? "text-slate-400" : "text-slate-700"}`}>Target Requisition:</span>
          {jobs.length === 0 ? (
            <span className={`text-xs ${isDark ? "text-slate-400" : "text-slate-600"}`}>No active requisitions found</span>
          ) : (
            <select
              value={selectedJobId}
              onChange={(e) => {
                setSelectedJobId(e.target.value);
                setCandidates([]);
                setUploadFeedback(null);
              }}
              aria-label="Target Requisition"
              className={`text-xs font-semibold rounded-xl px-3 py-2 border focus:outline-none focus:border-emerald-500 transition cursor-pointer ${
                isDark ? "bg-slate-950 border-slate-800 text-slate-100" : "bg-slate-50 border-slate-200 text-slate-900"
              }`}
            >
              {jobs.map((job) => {
                const count = job.applicant_count ?? 0;
                const countLabel = count === 1 ? "1 applicant" : `${count} applicants`;
                return (
                  <option key={job.id} value={job.id}>
                    {job.title} ({countLabel}) [{job.status.charAt(0).toUpperCase() + job.status.slice(1)}]
                  </option>
                );
              })}
            </select>
          )}

          {selectedJobId && (
            <button
              type="button"
              disabled={uploadingResume}
              onClick={() => fileInputRef.current?.click()}
              className="px-3 py-1.5 rounded-xl text-xs font-semibold bg-[#059669] hover:bg-[#047857] text-white shadow-xs transition disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
            >
              {uploadingResume ? "Uploading & Evaluating..." : "+ Upload Resume"}
            </button>
          )}
        </div>

        <Link
          href="/dashboard/recruiter/jobs"
          className={`text-xs font-semibold transition flex items-center gap-1 self-start sm:self-auto ${
            isDark ? "text-emerald-400 hover:text-emerald-300" : "text-emerald-700 hover:text-emerald-800"
          }`}
        >
          Manage All Requisitions →
        </Link>
      </div>

      <input
        type="file"
        ref={fileInputRef}
        onChange={(e) => void handleUploadResume(e)}
        accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        className="hidden"
      />

      {uploadFeedback && (
        <div
          className={`p-4 rounded-xl text-xs font-medium border flex items-center justify-between gap-3 ${
            uploadFeedback.type === "success"
              ? isDark
                ? "bg-emerald-500/10 border-emerald-500/20 text-emerald-400"
                : "bg-emerald-50 border-emerald-200 text-emerald-700"
              : isDark
              ? "bg-rose-500/10 border-rose-500/20 text-rose-400"
              : "bg-rose-50 border-rose-200 text-rose-700"
          }`}
        >
          <span>{uploadFeedback.message}</span>
          <button
            type="button"
            onClick={() => setUploadFeedback(null)}
            className="text-current opacity-70 hover:opacity-100 font-bold cursor-pointer"
          >
            ✕
          </button>
        </div>
      )}

      {/* Search and Skill Filters */}
      <div
        className={`p-5 rounded-2xl border space-y-4 ${
          isDark ? "bg-slate-900 border-slate-800" : "bg-white border-slate-200 shadow-xs"
        }`}
      >
        <div className="relative">
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search candidates by name, professional headline, or specific skill..."
            className={`w-full text-xs rounded-xl px-4 py-3 pl-10 border focus:outline-none focus:border-emerald-500 transition ${
              isDark
                ? "bg-slate-950 border-slate-800 text-slate-100 placeholder:text-slate-600"
                : "bg-slate-50 border-slate-200 text-slate-900 placeholder:text-slate-400"
            }`}
          />
          <IconSearch size={16} className="absolute left-3.5 top-3.5 text-slate-400" />
        </div>

        {allSkills.length > 1 && (
          <div className="flex items-center gap-2 overflow-x-auto pt-1">
            <span className={`text-xs font-medium shrink-0 ${isDark ? "text-slate-400" : "text-slate-500"}`}>
              Filter Skill:
            </span>
            {allSkills.map((skill) => (
              <button
                key={skill}
                type="button"
                onClick={() => setSelectedSkill(skill)}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium transition cursor-pointer whitespace-nowrap ${
                  selectedSkill === skill
                    ? "bg-[#059669] text-white"
                    : isDark
                    ? "bg-slate-800 hover:bg-slate-700 text-slate-300"
                    : "bg-slate-100 hover:bg-slate-200 text-slate-700"
                }`}
              >
                {skill}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Candidate Grid */}
      {loading ? (
        <div className={`p-12 text-center rounded-2xl border ${isDark ? "bg-slate-900 border-slate-800 text-slate-400" : "bg-white border-slate-200 text-slate-500"} animate-pulse`}>
          Retrieving evaluated candidates...
        </div>
      ) : fetchError ? (
        <div
          className={`p-12 text-center rounded-2xl border ${
            isDark ? "bg-rose-500/10 border-rose-500/20 text-rose-300" : "bg-rose-50 border-rose-200 text-rose-700"
          }`}
        >
          <IconUsers size={32} className="mx-auto text-rose-400 mb-3" />
          <h3 className="text-sm font-semibold">Failed to load candidates</h3>
          <p className="text-xs mt-1 max-w-sm mx-auto">
            {fetchError}
          </p>
        </div>
      ) : filteredCandidates.length === 0 ? (
        <div
          className={`p-12 text-center rounded-2xl border ${
            isDark ? "bg-slate-900 border-slate-800" : "bg-white border-slate-200 shadow-xs"
          }`}
        >
          <IconUsers size={32} className="mx-auto text-slate-400 mb-3" />
          <h3 className="text-sm font-semibold">No candidates evaluated yet for this requisition</h3>
          <p className={`text-xs mt-1 ${isDark ? "text-slate-400" : "text-slate-500"}`}>
            Upload applicant resumes directly to this job to generate deterministic evidence-backed evaluations.
          </p>
          <button
            type="button"
            disabled={!selectedJobId || uploadingResume}
            onClick={() => fileInputRef.current?.click()}
            className="inline-block mt-4 px-4 py-2 bg-[#059669] hover:bg-[#047857] text-white text-xs font-semibold rounded-xl transition disabled:opacity-50 cursor-pointer"
          >
            {uploadingResume ? "Evaluating Resume..." : "Upload Resume to Requisition"}
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {filteredCandidates.map((candidate) => {
            const currentStatus = candidate.status as ApplicationStatus;
            const nextStatus = NEXT_APPLICATION_STATUS[currentStatus];
            const canAdvance = !!nextStatus && canTransitionStatus(candidate.status, nextStatus);
            const canReject = canTransitionStatus(candidate.status, "rejected");

            return (
              <div
                key={candidate.id}
                className={`p-6 rounded-2xl border transition-all space-y-4 flex flex-col justify-between ${
                  isDark
                    ? "bg-slate-900 border-slate-800 hover:border-emerald-500/30 text-slate-100"
                    : "bg-white border-slate-200 hover:border-emerald-500/40 text-slate-900 shadow-xs"
                }`}
              >
                <div className="space-y-3">
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <div className="w-12 h-12 rounded-xl bg-gradient-to-tr from-[#059669] to-[#0d9488] text-white flex items-center justify-center font-bold text-lg shadow-sm shrink-0">
                        {candidate.name.charAt(0)}
                      </div>
                      <div>
                        <h3 className="font-semibold text-base leading-snug">{candidate.name}</h3>
                        <p className={`text-xs ${isDark ? "text-slate-400" : "text-slate-600"}`}>
                          {candidate.currentRole || "Candidate"}
                        </p>
                      </div>
                    </div>

                    <div className="text-right shrink-0">
                      <span className={`text-xs font-medium block ${isDark ? "text-slate-400" : "text-slate-600"}`}>Match Score</span>
                      <span className={`text-2xl font-bold font-mono leading-none ${isDark ? "text-emerald-400" : "text-emerald-700"}`}>{candidate.matchScore}%</span>
                    </div>
                  </div>

                  <div className={`flex flex-wrap items-center gap-3 text-xs ${isDark ? "text-slate-400" : "text-slate-600"}`}>
                    <span className="flex items-center gap-1">
                      <IconMapPin size={13} />
                      {candidate.location || "Remote / Not Specified"}
                    </span>
                    <span>{candidate.experienceYears} Yrs Experience</span>
                    <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold border capitalize ${
                      isDark ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20" : "bg-emerald-50 text-emerald-700 border-emerald-200"
                    }`}>
                      {APPLICATION_STATUS_LABELS[candidate.status as ApplicationStatus] || candidate.status}
                    </span>
                  </div>

                  {candidate.education && (
                    <p className={`text-xs ${isDark ? "text-slate-400" : "text-slate-600"}`}>
                      Degree: <span className={`font-medium ${isDark ? "text-slate-200" : "text-slate-800"}`}>{candidate.education}</span>
                    </p>
                  )}

                  <div className="space-y-1.5 pt-1">
                    <span className={`text-xs font-semibold block ${isDark ? "text-slate-400" : "text-slate-700"}`}>Verified Skills Breakdown:</span>
                    <div className="flex flex-wrap gap-1.5">
                      {candidate.matchedSkills.map((skill) => (
                        <span
                          key={skill}
                          className={`px-2.5 py-1 rounded-md text-xs font-medium border ${
                            isDark
                              ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                              : "bg-emerald-50 text-emerald-700 border-emerald-200"
                          }`}
                        >
                          ✓ {skill}
                        </span>
                      ))}
                      {candidate.missingSkills.map((skill) => (
                        <span
                          key={skill}
                          className={`px-2.5 py-1 rounded-md text-xs font-medium border ${
                            isDark
                              ? "bg-amber-500/10 text-amber-400 border-amber-500/20"
                              : "bg-amber-50 text-amber-800 border-amber-200"
                          }`}
                        >
                          ✕ {skill} (Missing)
                        </span>
                      ))}
                    </div>
                  </div>
                </div>

                <div className={`flex flex-wrap items-center gap-2 pt-3 border-t ${isDark ? "border-slate-800" : "border-slate-200"}`}>
                  <button
                    type="button"
                    onClick={() => setSelectedCandidate(candidate)}
                    className={`flex-1 py-2 px-3 rounded-xl text-xs font-semibold border transition cursor-pointer ${
                      isDark
                        ? "bg-slate-800 hover:bg-slate-700 border-slate-700 text-slate-200"
                        : "bg-slate-100 hover:bg-slate-200 border-slate-200 text-slate-700"
                    }`}
                  >
                    View Evaluation &amp; Evidence
                  </button>

                  {canAdvance && nextStatus && (
                    <button
                      type="button"
                      disabled={savingApplicationId !== null}
                      onClick={() => void handleStatusTransition(candidate, nextStatus)}
                      className="px-3.5 py-2 rounded-xl text-xs font-semibold transition cursor-pointer bg-[#059669] hover:bg-[#047857] text-white shadow-sm disabled:opacity-50"
                    >
                      {savingApplicationId === candidate.application_id
                        ? "Saving…"
                        : `Advance to ${APPLICATION_STATUS_LABELS[nextStatus]}`}
                    </button>
                  )}

                  {canReject && (
                    <button
                      type="button"
                      disabled={savingApplicationId !== null}
                      onClick={() => void handleStatusTransition(candidate, "rejected")}
                      className="px-3 py-2 rounded-xl text-xs font-semibold transition cursor-pointer bg-rose-500/10 hover:bg-rose-500/20 text-rose-400 border border-rose-500/20 disabled:opacity-50"
                    >
                      Reject
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Candidate Profile / Evidence Modal with Recruiter Notes */}
      <Modal
        isOpen={!!selectedCandidate}
        onClose={() => setSelectedCandidate(null)}
        title={selectedCandidate?.name}
        description={
          selectedCandidate
            ? `${selectedCandidate.currentRole || "Candidate"} • ${selectedCandidate.location || "Location Not Provided"}`
            : undefined
        }
        maxWidth="max-w-2xl"
        className={`max-h-[90vh] overflow-y-auto ${
          isDark ? "bg-slate-900 border-slate-800 text-slate-100" : "bg-white border-slate-200 text-slate-900"
        }`}
      >
        {selectedCandidate && (
          <div className="space-y-6 pt-1">
            {uploadFeedback && uploadFeedback.type === "error" && (
              <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-300 text-xs flex items-center justify-between">
                <span>{uploadFeedback.message}</span>
                <button
                  type="button"
                  onClick={() => setUploadFeedback(null)}
                  className="text-rose-400 hover:text-rose-200 font-semibold cursor-pointer ml-2"
                >
                  ✕
                </button>
              </div>
            )}

            {/* Score Breakdown Cards */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className={`p-3.5 rounded-xl border text-center ${isDark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-200"}`}>
                <span className={`text-xs font-medium block ${isDark ? "text-slate-400" : "text-slate-600"}`}>Match Score</span>
                <span className={`text-2xl font-bold font-mono leading-none mt-1.5 block ${isDark ? "text-emerald-400" : "text-emerald-700"}`}>{selectedCandidate.matchScore}%</span>
              </div>
              <div className={`p-3.5 rounded-xl border text-center ${isDark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-200"}`}>
                <span className={`text-xs font-medium block ${isDark ? "text-slate-400" : "text-slate-600"}`}>Skills Score</span>
                <span className={`text-2xl font-bold font-mono leading-none mt-1.5 block ${isDark ? "text-slate-200" : "text-slate-800"}`}>{selectedCandidate.skillScore}%</span>
              </div>
              <div className={`p-3.5 rounded-xl border text-center ${isDark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-200"}`}>
                <span className={`text-xs font-medium block ${isDark ? "text-slate-400" : "text-slate-600"}`}>Experience</span>
                <span className={`text-2xl font-bold font-mono leading-none mt-1.5 block ${isDark ? "text-slate-200" : "text-slate-800"}`}>{selectedCandidate.experienceScore}%</span>
              </div>
              <div className={`p-3.5 rounded-xl border text-center ${isDark ? "bg-slate-950 border-slate-800" : "bg-slate-50 border-slate-200"}`}>
                <span className={`text-xs font-medium block ${isDark ? "text-slate-400" : "text-slate-600"}`}>Education</span>
                <span className={`text-2xl font-bold font-mono leading-none mt-1.5 block ${isDark ? "text-slate-200" : "text-slate-800"}`}>{selectedCandidate.educationScore}%</span>
              </div>
            </div>

            {/* Verbatim Grounded Evidence Claims */}
            <div className="space-y-3">
              <span className="text-xs font-semibold text-emerald-400 block">
                Evidence-Backed Assessment Claims
              </span>
              {selectedCandidate.evidence && selectedCandidate.evidence.length > 0 ? (
                <div className="space-y-2.5 max-h-60 overflow-y-auto pr-1">
                  {selectedCandidate.evidence.map((ev, idx) => (
                    <div
                      key={idx}
                      className={`p-3 rounded-xl border text-xs space-y-1 ${
                        ev.type === "matched"
                          ? "bg-emerald-500/5 border-emerald-500/20"
                          : ev.type === "transferable"
                          ? "bg-blue-500/5 border-blue-500/20"
                          : "bg-amber-500/5 border-amber-500/20"
                      }`}
                    >
                      <div className="flex items-center justify-between font-semibold">
                        <span className="text-slate-200">{ev.requirement}</span>
                        <span
                          className={`capitalize text-xs px-2.5 py-0.5 rounded font-medium ${
                            ev.type === "matched"
                              ? "bg-emerald-500/20 text-emerald-400"
                              : ev.type === "transferable"
                              ? "bg-blue-500/20 text-blue-400"
                              : "bg-amber-500/20 text-amber-400"
                          }`}
                        >
                          {ev.type}
                        </span>
                      </div>
                      <p className="text-slate-300">{ev.claim}</p>
                      {ev.sourceText && (
                        <blockquote className="border-l-2 border-slate-600 pl-2 text-xs text-slate-400 italic">
                          &ldquo;{ev.sourceText}&rdquo;
                        </blockquote>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-400">No detailed evidence claims recorded.</p>
              )}
            </div>

            {/* Recruiter Notes Section */}
            <div className={`space-y-2 border-t pt-3 ${isDark ? "border-slate-800" : "border-slate-200"}`}>
              <span className={`text-xs font-semibold block ${isDark ? "text-slate-300" : "text-slate-700"}`}>
                Recruiter Evaluation Notes:
              </span>
              {selectedCandidate.recruiterNotes ? (
                <div className={`p-3 rounded-xl border text-xs whitespace-pre-line ${
                  isDark ? "bg-slate-950 border-slate-800 text-slate-300" : "bg-slate-50 border-slate-200 text-slate-700"
                }`}>
                  {selectedCandidate.recruiterNotes}
                </div>
              ) : (
                <p className="text-xs text-slate-500 italic">No notes recorded yet for this applicant.</p>
              )}

              <div className="flex gap-2 pt-2">
                <input
                  type="text"
                  value={noteInput}
                  onChange={(e) => setNoteInput(e.target.value)}
                  placeholder="Record evaluation observation or interview note..."
                  aria-label="Add recruiter evaluation note"
                  className={`flex-1 text-xs rounded-xl px-3 py-2 border focus:outline-none focus:border-emerald-500 ${
                    isDark ? "bg-slate-950 border-slate-800 text-slate-100 placeholder:text-slate-600" : "bg-slate-50 border-slate-200 text-slate-900 placeholder:text-slate-400"
                  }`}
                />
                <button
                  type="button"
                  disabled={savingNote || !noteInput.trim()}
                  onClick={() => void handleAddNote(selectedCandidate)}
                  className="px-4 py-2 bg-[#059669] hover:bg-[#047857] disabled:opacity-50 text-white text-xs font-semibold rounded-xl cursor-pointer"
                >
                  {savingNote ? "Saving..." : "Add Note"}
                </button>
              </div>
            </div>

            <div className={`pt-2 flex justify-end gap-3 border-t ${isDark ? "border-slate-800" : "border-slate-200"}`}>
              <button
                type="button"
                onClick={() => setSelectedCandidate(null)}
                className="px-4 py-2 rounded-xl text-xs font-semibold bg-slate-800 text-slate-300 hover:bg-slate-700 cursor-pointer"
              >
                Close
              </button>
              {NEXT_APPLICATION_STATUS[selectedCandidate.status as ApplicationStatus] &&
                canTransitionStatus(
                  selectedCandidate.status,
                  NEXT_APPLICATION_STATUS[selectedCandidate.status as ApplicationStatus]!
                ) && (
                  <button
                    type="button"
                    disabled={savingApplicationId !== null}
                    onClick={() =>
                      void handleStatusTransition(
                        selectedCandidate,
                        NEXT_APPLICATION_STATUS[selectedCandidate.status as ApplicationStatus]!
                      )
                    }
                    className="px-5 py-2 bg-[#059669] hover:bg-[#047857] text-white text-xs font-semibold rounded-xl disabled:opacity-50 cursor-pointer"
                  >
                    {savingApplicationId === selectedCandidate.application_id
                      ? "Saving…"
                      : `Advance to ${
                          APPLICATION_STATUS_LABELS[
                            NEXT_APPLICATION_STATUS[selectedCandidate.status as ApplicationStatus]!
                          ]
                        }`}
                  </button>
                )}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
