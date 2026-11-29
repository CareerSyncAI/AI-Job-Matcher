"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import api, { getApiErrorMessage } from "@/lib/api";
import { useTheme } from "@/lib/theme";
import { Modal } from "@/components/Modal";
import {
  IconBriefcase,
  IconBuilding,
  IconMapPin,
} from "@/components/Icons";

interface JobSkillInput {
  name: string;
  required: boolean;
  min_years?: number;
}

interface JobPosting {
  id: string;
  title: string;
  department: string | null;
  location: string | null;
  employment_type: string;
  work_arrangement: string;
  experience_min_years: number;
  education_required: string;
  description: string;
  status: "draft" | "open" | "closed" | "archived" | string;
  skills: JobSkillInput[];
  applicant_count: number;
  created_at: string;
}

export default function RecruiterJobsPage() {
  const { isDark } = useTheme();

  const [jobs, setJobs] = useState<JobPosting[]>([]);
  const [loading, setLoading] = useState(true);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  // Modal state (create or edit)
  const [modalOpen, setModalOpen] = useState(false);
  const [editingJobId, setEditingJobId] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  // Job form fields
  const [title, setTitle] = useState("");
  const [department, setDepartment] = useState("");
  const [location, setLocation] = useState("");
  const [employmentType, setEmploymentType] = useState("Full-time");
  const [workArrangement, setWorkArrangement] = useState("Remote");
  const [experienceMinYears, setExperienceMinYears] = useState(3);
  const [educationRequired, setEducationRequired] = useState("Bachelor");
  const [description, setDescription] = useState("");
  const [skillNameInput, setSkillNameInput] = useState("");
  const [skillRequiredInput, setSkillRequiredInput] = useState(true);
  const [skillsList, setSkillsList] = useState<JobSkillInput[]>([
    { name: "Python", required: true },
    { name: "TypeScript", required: true },
  ]);

  useEffect(() => {
    let isMounted = true;
    const loadJobs = async () => {
      try {
        const res = await api.get("/jobs");
        if (isMounted) {
          setJobs(Array.isArray(res.data) ? res.data : []);
          setFetchError(null);
        }
      } catch (err: unknown) {
        if (!isMounted) return;
        console.warn("Could not fetch recruiter jobs:", err);
        setJobs([]);
        setFetchError("Unable to retrieve job requisitions from the server.");
      } finally {
        if (isMounted) setLoading(false);
      }
    };

    void loadJobs();
    return () => {
      isMounted = false;
    };
  }, [refreshKey]);

  const handleOpenCreateModal = () => {
    setEditingJobId(null);
    setTitle("");
    setDepartment("");
    setLocation("");
    setEmploymentType("Full-time");
    setWorkArrangement("Remote");
    setExperienceMinYears(3);
    setEducationRequired("Bachelor");
    setDescription("");
    setSkillNameInput("");
    setSkillsList([
      { name: "Python", required: true },
      { name: "TypeScript", required: true },
    ]);
    setFormError(null);
    setModalOpen(true);
  };

  const handleOpenEditModal = (job: JobPosting) => {
    setEditingJobId(job.id);
    setTitle(job.title);
    setDepartment(job.department || "");
    setLocation(job.location || "");
    setEmploymentType(job.employment_type || "Full-time");
    setWorkArrangement(job.work_arrangement || "Remote");
    setExperienceMinYears(job.experience_min_years ?? 0);
    setEducationRequired(job.education_required || "Bachelor");
    setDescription(job.description || "");
    setSkillNameInput("");
    setSkillsList(job.skills ? [...job.skills] : []);
    setFormError(null);
    setModalOpen(true);
  };

  const handleAddSkill = (e: React.KeyboardEvent | React.MouseEvent) => {
    if ("key" in e && e.key !== "Enter") return;
    e.preventDefault();
    const clean = skillNameInput.trim();
    if (clean && !skillsList.some((s) => s.name.toLowerCase() === clean.toLowerCase())) {
      setSkillsList([...skillsList, { name: clean, required: skillRequiredInput }]);
      setSkillNameInput("");
      setSkillRequiredInput(true);
    }
  };

  const handleRemoveSkill = (skillName: string) => {
    setSkillsList(skillsList.filter((s) => s.name !== skillName));
  };

  const handleSaveJob = async (statusOverride?: "open" | "draft") => {
    if (!title.trim() || !description.trim()) {
      setFormError("Job title and detailed description are required.");
      return;
    }
    setSubmitting(true);
    setFormError(null);

    try {
      const payload = {
        title: title.trim(),
        department: department.trim() || undefined,
        location: location.trim() || undefined,
        employment_type: employmentType,
        work_arrangement: workArrangement,
        experience_min_years: Number(experienceMinYears),
        education_required: educationRequired,
        description: description.trim(),
        skills: skillsList.map((s) => ({ name: s.name, required: s.required })),
        ...(statusOverride ? { status: statusOverride } : {}),
      };

      if (editingJobId) {
        // Edit existing job
        await api.patch(`/jobs/${editingJobId}`, payload);
      } else {
        // Create new job
        await api.post("/jobs", {
          ...payload,
          status: statusOverride || "open",
        });
      }

      setModalOpen(false);
      setRefreshKey((prev) => prev + 1);
    } catch (err: unknown) {
      setFormError(
        getApiErrorMessage(
          err,
          editingJobId ? "Failed to update job requisition." : "Failed to publish job opening."
        )
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleStatusChange = async (jobId: string, newStatus: string) => {
    setActionError(null);
    try {
      await api.patch(`/jobs/${jobId}`, { status: newStatus });
      setJobs((prev) => prev.map((j) => (j.id === jobId ? { ...j, status: newStatus } : j)));
    } catch (err: unknown) {
      console.error("Failed to update status:", err);
      setActionError(getApiErrorMessage(err, "Failed to update requisition status. Please try again."));
      setRefreshKey((prev) => prev + 1);
    }
  };

  const handleCloseJobWithConfirmation = (jobId: string, jobTitle: string) => {
    if (
      typeof window !== "undefined" &&
      !window.confirm(`Are you sure you want to close requisition "${jobTitle}"? Candidates will no longer be able to submit applications.`)
    ) {
      return;
    }
    void handleStatusChange(jobId, "closed");
  };

  const handleToggleSkillRequired = (name: string) => {
    setSkillsList((prev) =>
      prev.map((s) => (s.name === name ? { ...s, required: !s.required } : s))
    );
  };

  return (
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
                <IconBriefcase size={20} />
              </div>
              <h1 className="font-display text-2xl font-bold tracking-tight">Job Requisitions Management</h1>
            </div>
            <p className={`text-sm ${isDark ? "text-slate-400" : "text-slate-600"}`}>
              Publish, configure, and manage engineering openings. Define required vs. preferred skills for ATS candidate matching.
            </p>
          </div>

          <button
            type="button"
            onClick={handleOpenCreateModal}
            className="px-5 py-2.5 bg-[#059669] hover:bg-[#047857] text-white text-xs font-semibold rounded-xl transition shadow-md shadow-emerald-600/20 flex items-center gap-2 cursor-pointer self-start sm:self-auto"
          >
            <span>+</span> Post New Job Requisition
          </button>
        </div>
      </div>

      {/* Metrics Row */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div
          className={`p-5 rounded-2xl border ${
            isDark ? "bg-slate-900 border-slate-800" : "bg-white border-slate-200 shadow-xs"
          }`}
        >
          <span className={`text-xs ${isDark ? "text-slate-400" : "text-slate-600"}`}>Active Openings</span>
          <p className={`text-2xl font-bold font-mono leading-none mt-2 ${isDark ? "text-emerald-400" : "text-emerald-700"}`}>
            {jobs.filter((j) => j.status?.toLowerCase() === "open").length}
          </p>
        </div>
        <div
          className={`p-5 rounded-2xl border ${
            isDark ? "bg-slate-900 border-slate-800" : "bg-white border-slate-200 shadow-xs"
          }`}
        >
          <span className={`text-xs ${isDark ? "text-slate-400" : "text-slate-600"}`}>Total Requisitions</span>
          <p className={`text-2xl font-bold font-mono leading-none mt-2 ${isDark ? "text-slate-200" : "text-slate-900"}`}>{jobs.length}</p>
        </div>
        <div
          className={`p-5 rounded-2xl border ${
            isDark ? "bg-slate-900 border-slate-800" : "bg-white border-slate-200 shadow-xs"
          }`}
        >
          <span className={`text-xs ${isDark ? "text-slate-400" : "text-slate-600"}`}>Total Applicants</span>
          <p className={`text-2xl font-bold font-mono leading-none mt-2 ${isDark ? "text-teal-400" : "text-teal-700"}`}>
            {jobs.reduce((acc, curr) => acc + (curr.applicant_count || 0), 0)}
          </p>
        </div>
        <div
          className={`p-5 rounded-2xl border ${
            isDark ? "bg-slate-900 border-slate-800" : "bg-white border-slate-200 shadow-xs"
          }`}
        >
          <span className={`text-xs ${isDark ? "text-slate-400" : "text-slate-600"}`}>Draft / Closed</span>
          <p className={`text-2xl font-bold font-mono leading-none mt-2 ${isDark ? "text-amber-400" : "text-amber-700"}`}>
            {jobs.filter((j) => j.status?.toLowerCase() !== "open").length}
          </p>
        </div>
      </div>

      {/* Action Error Alert */}
      {actionError && (
        <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-300 text-xs flex items-center justify-between">
          <span>{actionError}</span>
          <button
            type="button"
            onClick={() => setActionError(null)}
            className="text-rose-400 hover:text-rose-200 cursor-pointer ml-3 font-semibold"
          >
            ✕
          </button>
        </div>
      )}

      {/* Jobs List */}
      <div className="space-y-4">
        {loading && jobs.length === 0 ? (
          <div
            className={`p-12 text-center rounded-2xl border ${
              isDark ? "bg-slate-900 border-slate-800 text-slate-400" : "bg-white border-slate-200 text-slate-600"
            } animate-pulse`}
          >
            Loading job requisitions...
          </div>
        ) : fetchError ? (
          <div
            className={`p-12 text-center rounded-2xl border ${
              isDark ? "bg-rose-500/10 border-rose-500/20 text-rose-300" : "bg-rose-50 border-rose-200 text-rose-700"
            }`}
          >
            <IconBriefcase size={32} className="mx-auto text-rose-400 mb-3" />
            <h3 className="text-sm font-semibold">Failed to load job requisitions</h3>
            <p className="text-xs mt-1 max-w-sm mx-auto">
              {fetchError}
            </p>
            <button
              onClick={() => setRefreshKey((prev) => prev + 1)}
              className="mt-4 px-4 py-2 bg-slate-800 hover:bg-slate-700 text-white text-xs font-semibold rounded-xl cursor-pointer"
            >
              Retry Connection
            </button>
          </div>
        ) : jobs.length === 0 ? (
          <div
            className={`p-12 text-center rounded-2xl border ${
              isDark ? "bg-slate-900 border-slate-800" : "bg-white border-slate-200 shadow-xs"
            }`}
          >
            <IconBriefcase size={32} className="mx-auto text-slate-400 mb-3" />
            <h3 className="text-sm font-semibold">No job requisitions created yet</h3>
            <p className={`text-xs mt-1 max-w-md mx-auto ${isDark ? "text-slate-400" : "text-slate-600"}`}>
              Your recruiter account currently has no active or draft requisitions. Publish an opening to begin receiving AI-ranked candidate applications.
            </p>
            <button
              onClick={handleOpenCreateModal}
              className="mt-4 px-5 py-2.5 bg-[#059669] hover:bg-[#047857] text-white text-xs font-semibold rounded-xl transition cursor-pointer"
            >
              Post First Requisition
            </button>
          </div>
        ) : (
          jobs.map((job) => {
            const isClosed = job.status?.toLowerCase() === "closed";
            const isDraft = job.status?.toLowerCase() === "draft";
            const isOpen = job.status?.toLowerCase() === "open";

            const requiredSkills = (job.skills || []).filter((s) => s.required);
            const preferredSkills = (job.skills || []).filter((s) => !s.required);

            return (
              <div
                key={job.id}
                className={`p-6 rounded-2xl border transition-all ${
                  isDark
                    ? "bg-slate-900 border-slate-800 hover:border-emerald-500/30 text-slate-100 shadow-xs"
                    : "bg-white border-slate-200 hover:border-emerald-500/40 text-slate-900 shadow-xs"
                }`}
              >
                <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
                  <div className="space-y-2 flex-1">
                    <div className="flex flex-wrap items-center gap-3">
                      <Link
                        href={`/dashboard/recruiter/pipeline?jobId=${job.id}`}
                        className="font-semibold text-lg hover:text-emerald-500 transition-colors cursor-pointer"
                      >
                        {job.title}
                      </Link>

                      <span
                        className={`text-xs font-semibold px-2.5 py-0.5 rounded-md border ${
                          isOpen
                            ? isDark
                              ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                              : "bg-emerald-50 text-emerald-700 border-emerald-200"
                            : isDraft
                            ? isDark
                              ? "bg-amber-500/10 text-amber-400 border-amber-500/20"
                              : "bg-amber-50 text-amber-700 border-amber-200"
                            : isDark
                            ? "bg-rose-500/10 text-rose-400 border-rose-500/20"
                            : "bg-rose-50 text-rose-700 border-rose-200"
                        }`}
                      >
                        {isOpen ? "Open (Active)" : isDraft ? "Draft" : "Closed"}
                      </span>
                    </div>

                    <div className={`flex flex-wrap items-center gap-4 text-xs ${isDark ? "text-slate-400" : "text-slate-600"}`}>
                      <span className="flex items-center gap-1 font-medium">
                        <IconBuilding size={14} className={isDark ? "text-emerald-400" : "text-emerald-700"} />
                        {job.department || "Engineering"}
                      </span>
                      <span className="flex items-center gap-1">
                        <IconMapPin size={14} />
                        {job.location || "Remote"}
                      </span>
                      <span>{job.work_arrangement} • {job.employment_type}</span>
                      <span>Min {job.experience_min_years} Years Exp</span>
                      {job.education_required && <span>Degree: {job.education_required}</span>}
                    </div>

                    {/* Skills breakdown */}
                    <div className="space-y-1 pt-1">
                      {requiredSkills.length > 0 && (
                        <div className="flex flex-wrap gap-1.5 items-center">
                          <span className={`text-[11px] font-semibold ${isDark ? "text-emerald-400" : "text-emerald-700"}`}>
                            Required:
                          </span>
                          {requiredSkills.map((s, idx) => (
                            <span
                              key={`req-${idx}`}
                              className={`px-2 py-0.5 rounded-md text-[11px] font-medium border ${
                                isDark
                                  ? "bg-emerald-950/40 text-emerald-300 border-emerald-800"
                                  : "bg-emerald-50 text-emerald-800 border-emerald-300"
                              }`}
                            >
                              {s.name}
                            </span>
                          ))}
                        </div>
                      )}

                      {preferredSkills.length > 0 && (
                        <div className="flex flex-wrap gap-1.5 items-center">
                          <span className={`text-[11px] font-semibold ${isDark ? "text-slate-400" : "text-slate-500"}`}>
                            Preferred:
                          </span>
                          {preferredSkills.map((s, idx) => (
                            <span
                              key={`pref-${idx}`}
                              className={`px-2 py-0.5 rounded-md text-[11px] font-medium border ${
                                isDark
                                  ? "bg-slate-800 border-slate-700 text-slate-300"
                                  : "bg-slate-100 border-slate-200 text-slate-600"
                              }`}
                            >
                              {s.name}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Actions Column */}
                  <div className="flex sm:flex-col items-center sm:items-end justify-between gap-3 shrink-0 pt-2 sm:pt-0">
                    <div className="text-left sm:text-right">
                      <span className={`text-xs font-medium block ${isDark ? "text-slate-400" : "text-slate-600"}`}>Applicants</span>
                      <span className={`text-2xl font-bold font-mono leading-none ${isDark ? "text-emerald-400" : "text-emerald-700"}`}>
                        {job.applicant_count || 0}
                      </span>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        onClick={() => handleOpenEditModal(job)}
                        className={`px-3 py-1.5 rounded-xl text-xs font-semibold border transition cursor-pointer ${
                          isDark
                            ? "bg-slate-950 hover:bg-slate-800 text-slate-300 border-slate-800"
                            : "bg-slate-50 hover:bg-slate-100 text-slate-700 border-slate-200"
                        }`}
                      >
                        Edit
                      </button>

                      {isDraft && (
                        <button
                          type="button"
                          onClick={() => handleStatusChange(job.id, "open")}
                          className="px-3 py-1.5 rounded-xl text-xs font-semibold bg-[#059669] hover:bg-[#047857] text-white transition cursor-pointer"
                        >
                          Publish
                        </button>
                      )}

                      {isOpen && (
                        <button
                          type="button"
                          onClick={() => handleCloseJobWithConfirmation(job.id, job.title)}
                          className="px-3 py-1.5 rounded-xl text-xs font-semibold bg-rose-500/10 hover:bg-rose-500/20 text-rose-400 border border-rose-500/30 transition cursor-pointer"
                        >
                          Close
                        </button>
                      )}

                      {isClosed && (
                        <button
                          type="button"
                          onClick={() => handleStatusChange(job.id, "open")}
                          className="px-3 py-1.5 rounded-xl text-xs font-semibold bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 transition cursor-pointer"
                        >
                          Reopen
                        </button>
                      )}

                      <Link
                        href={`/dashboard/recruiter/pipeline?jobId=${job.id}`}
                        className="px-3.5 py-1.5 rounded-xl text-xs font-semibold bg-[#059669] hover:bg-[#047857] text-white shadow-xs transition inline-flex items-center gap-1 cursor-pointer"
                      >
                        Pipeline →
                      </Link>
                    </div>
                  </div>
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Create / Edit Job Modal */}
      <Modal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editingJobId ? "Edit Job Requisition" : "Create Job Requisition"}
        description={
          editingJobId
            ? "Update role requirements, specifications, and skill criteria."
            : "Define role requirements and skill vectors for deterministic candidate scoring."
        }
        maxWidth="max-w-2xl"
        className={`max-h-[90vh] overflow-y-auto ${
          isDark ? "bg-slate-900 border-slate-800 text-slate-100" : "bg-white border-slate-200 text-slate-900"
        }`}
      >
        <div className="space-y-4 pt-1">
          {formError && (
            <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-500 text-xs">
              {formError}
            </div>
          )}

          <form
            onSubmit={(e) => {
              e.preventDefault();
              void handleSaveJob();
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <label htmlFor="job-title" className="block text-xs font-medium">Job Title *</label>
              <input
                id="job-title"
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. Senior Backend Engineer"
                required
                className={`w-full text-xs rounded-xl p-3 border focus:outline-none focus:border-emerald-500 ${
                  isDark ? "bg-slate-950 border-slate-800 text-white" : "bg-slate-50 border-slate-200 text-slate-900"
                }`}
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="space-y-1.5">
                <label htmlFor="job-department" className="block text-xs font-medium">Department</label>
                <input
                  id="job-department"
                  type="text"
                  value={department}
                  onChange={(e) => setDepartment(e.target.value)}
                  placeholder="e.g. Platform Infrastructure"
                  className={`w-full text-xs rounded-xl p-3 border focus:outline-none focus:border-emerald-500 ${
                    isDark ? "bg-slate-950 border-slate-800 text-white" : "bg-slate-50 border-slate-200 text-slate-900"
                  }`}
                />
              </div>

              <div className="space-y-1.5">
                <label htmlFor="job-location" className="block text-xs font-medium">Location</label>
                <input
                  id="job-location"
                  type="text"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  placeholder="e.g. San Francisco, CA / Remote"
                  className={`w-full text-xs rounded-xl p-3 border focus:outline-none focus:border-emerald-500 ${
                    isDark ? "bg-slate-950 border-slate-800 text-white" : "bg-slate-50 border-slate-200 text-slate-900"
                  }`}
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="space-y-1.5">
                <label htmlFor="job-work-arrangement" className="block text-xs font-medium">Work Arrangement</label>
                <select
                  id="job-work-arrangement"
                  value={workArrangement}
                  onChange={(e) => setWorkArrangement(e.target.value)}
                  className={`w-full text-xs rounded-xl p-3 border focus:outline-none focus:border-emerald-500 ${
                    isDark ? "bg-slate-950 border-slate-800 text-white" : "bg-slate-50 border-slate-200 text-slate-900"
                  }`}
                >
                  <option value="Remote">Remote</option>
                  <option value="Hybrid">Hybrid</option>
                  <option value="Onsite">On-site</option>
                </select>
              </div>

              <div className="space-y-1.5">
                <label htmlFor="job-employment-type" className="block text-xs font-medium">Employment Type</label>
                <select
                  id="job-employment-type"
                  value={employmentType}
                  onChange={(e) => setEmploymentType(e.target.value)}
                  className={`w-full text-xs rounded-xl p-3 border focus:outline-none focus:border-emerald-500 ${
                    isDark ? "bg-slate-950 border-slate-800 text-white" : "bg-slate-50 border-slate-200 text-slate-900"
                  }`}
                >
                  <option value="Full-time">Full-time</option>
                  <option value="Contract">Contract</option>
                  <option value="Part-time">Part-time</option>
                </select>
              </div>

              <div className="space-y-1.5">
                <label htmlFor="job-exp-min" className="block text-xs font-medium">Min Experience (Years)</label>
                <input
                  id="job-exp-min"
                  type="number"
                  min={0}
                  value={experienceMinYears}
                  onChange={(e) => setExperienceMinYears(Number(e.target.value))}
                  className={`w-full text-xs rounded-xl p-3 border focus:outline-none focus:border-emerald-500 ${
                    isDark ? "bg-slate-950 border-slate-800 text-white" : "bg-slate-50 border-slate-200 text-slate-900"
                  }`}
                />
              </div>

              <div className="space-y-1.5">
                <label htmlFor="job-education-level" className="block text-xs font-medium">Education Level</label>
                <select
                  id="job-education-level"
                  value={educationRequired}
                  onChange={(e) => setEducationRequired(e.target.value)}
                  className={`w-full text-xs rounded-xl p-3 border focus:outline-none focus:border-emerald-500 ${
                    isDark ? "bg-slate-950 border-slate-800 text-white" : "bg-slate-50 border-slate-200 text-slate-900"
                  }`}
                >
                  <option value="Bachelor">Bachelor&apos;s Degree</option>
                  <option value="Master">Master&apos;s Degree</option>
                  <option value="Doctorate">Doctorate / PhD</option>
                  <option value="Associate">Associate Degree / Diploma</option>
                  <option value="Any">Any Level</option>
                </select>
              </div>
            </div>

            {/* Skills Matrix with Required / Preferred toggle */}
            <div className="space-y-2">
              <label htmlFor="job-skills-input" className="block text-xs font-medium">
                Skill Prerequisites (Required &amp; Preferred)
              </label>
              <div className="flex flex-col sm:flex-row gap-2">
                <input
                  id="job-skills-input"
                  type="text"
                  value={skillNameInput}
                  onChange={(e) => setSkillNameInput(e.target.value)}
                  onKeyDown={handleAddSkill}
                  placeholder="Type skill name (e.g. Python, Docker, PyTorch)"
                  className={`flex-1 text-xs rounded-xl p-2.5 border focus:outline-none focus:border-emerald-500 ${
                    isDark ? "bg-slate-950 border-slate-800 text-white" : "bg-slate-50 border-slate-200 text-slate-900"
                  }`}
                />
                <div className="flex items-center gap-2">
                  <label className="flex items-center gap-1.5 text-xs cursor-pointer select-none">
                    <input
                      type="checkbox"
                      checked={skillRequiredInput}
                      onChange={(e) => setSkillRequiredInput(e.target.checked)}
                      className="rounded text-emerald-600 focus:ring-emerald-500"
                    />
                    <span className={isDark ? "text-slate-300" : "text-slate-700"}>Required</span>
                  </label>
                  <button
                    type="button"
                    onClick={handleAddSkill}
                    className="px-4 py-2 bg-slate-800 text-white text-xs font-semibold rounded-xl hover:bg-slate-700 transition"
                  >
                    Add Skill
                  </button>
                </div>
              </div>

              <div className="flex flex-wrap gap-2 pt-1">
                {skillsList.map((skill) => (
                  <span
                    key={skill.name}
                    className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs border ${
                      skill.required
                        ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                        : "bg-slate-800 text-slate-300 border-slate-700"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => handleToggleSkillRequired(skill.name)}
                      className="hover:underline cursor-pointer text-left"
                      title="Click to toggle Required vs Preferred"
                    >
                      {skill.name} {skill.required ? "(Required)" : "(Preferred)"}
                    </button>
                    <button
                      type="button"
                      onClick={() => handleRemoveSkill(skill.name)}
                      className="hover:text-rose-400 cursor-pointer font-bold ml-0.5"
                    >
                      ×
                    </button>
                  </span>
                ))}
              </div>
            </div>

            <div className="space-y-1.5">
              <label htmlFor="job-desc-textarea" className="block text-xs font-medium">Job Description &amp; Responsibilities *</label>
              <textarea
                id="job-desc-textarea"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                rows={4}
                required
                placeholder="Outline key requirements, technical stack, and responsibilities..."
                className={`w-full text-xs rounded-xl p-3 border focus:outline-none focus:border-emerald-500 resize-none ${
                  isDark ? "bg-slate-950 border-slate-800 text-white" : "bg-slate-50 border-slate-200 text-slate-900"
                }`}
              />
            </div>

            <div className="flex items-center justify-end gap-3 pt-3">
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="px-4 py-2.5 rounded-xl text-xs font-semibold bg-slate-800 text-slate-300 hover:bg-slate-700 cursor-pointer"
              >
                Cancel
              </button>
              {!editingJobId && (
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => void handleSaveJob("draft")}
                  className={`px-4 py-2.5 rounded-xl text-xs font-semibold border transition cursor-pointer ${
                    isDark
                      ? "bg-slate-900 border-slate-700 text-amber-400 hover:bg-slate-800"
                      : "bg-amber-50 border-amber-200 text-amber-700 hover:bg-amber-100"
                  }`}
                >
                  Save as Draft
                </button>
              )}
              <button
                type="submit"
                disabled={submitting}
                className="px-6 py-2.5 bg-[#059669] hover:bg-[#047857] text-white text-xs font-semibold rounded-xl transition shadow-md shadow-emerald-600/20 cursor-pointer"
              >
                {submitting
                  ? "Saving..."
                  : editingJobId
                  ? "Save Changes"
                  : "Publish Requisition"}
              </button>
            </div>
          </form>
        </div>
      </Modal>
    </div>
  );
}
