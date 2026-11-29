"use client";

import React, { useState, useMemo } from "react";
import Link from "next/link";
import {
  ParsedResumeData,
  getResumeQualitySummary,
  prioritizeResumeIssues,
  ATS_DIMENSION_EXPLANATIONS,
  getSectionGuidance,
} from "@/lib/resumeStudio";
import { MatchScoreGauge } from "@/components/MatchScoreGauge";
import { IconCheckCircle, IconAlertTriangle, IconSearch } from "@/components/Icons";

interface ResumeStudioResultsProps {
  data: ParsedResumeData;
  isPartial: boolean;
  isDemoPreview: boolean;
  isDark?: boolean;
}

export const ResumeStudioResults: React.FC<ResumeStudioResultsProps> = ({
  data,
  isPartial,
  isDemoPreview,
  isDark = true,
}) => {
  const [skillSearch, setSkillSearch] = useState("");
  const [showAllSkills, setShowAllSkills] = useState(false);
  const [expandedDimension, setExpandedDimension] = useState<string | null>(null);

  const qualitySummary = getResumeQualitySummary(data?.atsScore);
  const skills = data?.skills;
  const issues = data?.issues;

  const rawSkillsList = Array.isArray(skills) ? skills : [];
  const issuesList = Array.isArray(issues) ? issues : [];
  const strengthsList = Array.isArray(data?.strengths) ? data.strengths : [];
  const experienceList = Array.isArray(data?.experience) ? data.experience : [];
  const missingCriticalSectionsList = Array.isArray(data?.missingCriticalSections)
    ? data.missingCriticalSections
    : [];

  const prioritizedIssues = useMemo(
    () => prioritizeResumeIssues(issues),
    [issues]
  );

  // Filter skills based on user search query
  const filteredSkills = useMemo(() => {
    const list = Array.isArray(skills) ? skills : [];
    if (!skillSearch.trim()) return list;
    const query = skillSearch.toLowerCase();
    return list.filter((s) => s.toLowerCase().includes(query));
  }, [skills, skillSearch]);

  const dimensions = [
    {
      key: "skillsScore",
      label: "Keyword & Skill Density",
      value: data?.skillsScore,
      barClass: "bg-emerald-500",
    },
    {
      key: "formattingScore",
      label: "Formatting & Readability",
      value: data?.formattingScore,
      barClass: "bg-teal-500",
    },
    {
      key: "impactScore",
      label: "Action Verbs & Impact",
      value: data?.impactScore,
      barClass: "bg-emerald-600",
    },
    {
      key: "sectionScore",
      label: "Section Organization",
      value: data?.sectionScore,
      barClass: "bg-cyan-500",
    },
  ];

  const detectedSectionEntries =
    data?.detectedSections && typeof data.detectedSections === "object"
      ? Object.entries(data.detectedSections)
      : [];

  const toggleDimension = (key: string) => {
    setExpandedDimension((prev) => (prev === key ? null : key));
  };

  return (
    <div className="space-y-6" role="region" aria-label="Resume Studio Results">
      {/* Distinction Notice: Resume Quality vs Job Suitability & Information Gaps */}
      <section
        role="note"
        aria-label="Evaluation Guidance"
        className={`p-4 sm:p-5 rounded-2xl border text-xs space-y-3 ${
          isDark
            ? "bg-slate-900/70 border-slate-800 text-slate-300"
            : "bg-slate-50 border-slate-200 text-slate-700 shadow-xs"
        }`}
      >
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <span className="font-bold text-sm text-emerald-400">
                Understanding Your Resume Studio Score
              </span>
            </div>
            <p className={isDark ? "text-slate-400" : "text-slate-600"}>
              <strong>Quality vs. Job Suitability:</strong> ATS compatibility reflects resume layout, section labeling, and recognized technical terminology. It does <em>not</em> represent suitability for a specific role until matched against an open job requisition.
            </p>
            <p className={isDark ? "text-slate-400" : "text-slate-600"}>
              <strong>Information Gaps vs. Quality Issues:</strong> Missing sections or unmentioned tools simply indicate unstated information. Adding those credentials explicitly will directly raise your compatibility.
            </p>
            <div className="flex flex-wrap items-center gap-3 pt-1 text-[11px]">
              <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 font-medium">
                <IconCheckCircle size={12} />
                Verified In-Document Finding: Grounded directly in extracted text
              </span>
              <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded bg-slate-800 text-slate-400 border border-slate-700 font-medium">
                <span className="w-1.5 h-1.5 rounded-full bg-amber-400" />
                Heuristic Analysis: Structural guideline recommendations
              </span>
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0 self-start sm:self-center">
            <Link
              href="/dashboard/jobs"
              className="px-3.5 py-2 rounded-xl text-xs font-semibold bg-emerald-500 text-slate-950 hover:bg-emerald-400 transition shadow-sm focus:outline-none focus:ring-2 focus:ring-emerald-400"
            >
              Browse &amp; Match Jobs
            </Link>
            <Link
              href="/dashboard/applications"
              className={`px-3.5 py-2 rounded-xl text-xs font-semibold border transition shadow-sm focus:outline-none focus:ring-2 focus:ring-slate-400 ${
                isDark
                  ? "border-slate-700 text-slate-200 hover:bg-slate-800"
                  : "border-slate-300 text-slate-700 hover:bg-slate-100"
              }`}
            >
              View Applications
            </Link>
          </div>
        </div>
      </section>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Overall ATS Score & Dimension Explanations */}
        <section
          aria-label="ATS Score Breakdown"
          className={`p-6 rounded-2xl border backdrop-blur-md space-y-6 ${
            isDark
              ? "bg-slate-900/80 border-slate-800 text-slate-100"
              : "bg-white border-slate-200 text-slate-900 shadow-sm"
          }`}
        >
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <h2 className="text-base font-bold">ATS Compatibility</h2>
              {isPartial && !isDemoPreview && (
                <span className="px-2 py-0.5 text-[10px] font-bold uppercase rounded-md bg-amber-500/10 text-amber-500 border border-amber-500/20">
                  Partial Data
                </span>
              )}
            </div>
            {data.grade ? (
              <span
                className={`px-2.5 py-0.5 text-xs font-bold font-mono rounded-full border ${
                  isDark
                    ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                    : "bg-emerald-50 text-emerald-800 border-emerald-200"
                }`}
              >
                Grade {data.grade}
              </span>
            ) : (
              <span className="px-2.5 py-0.5 text-xs font-mono rounded-full border text-slate-400 border-slate-700">
                Grade —
              </span>
            )}
          </div>

          {/* Circular Gauge */}
          <div
            className={`flex flex-col items-center justify-center p-5 rounded-xl border ${
              isDark ? "bg-slate-950/80 border-slate-800" : "bg-slate-50 border-slate-200"
            }`}
          >
            <MatchScoreGauge score={data.atsScore} size={132} strokeWidth={10} />
            <span
              className={`text-xs font-semibold mt-2 ${
                qualitySummary.tone === "emerald"
                  ? "text-emerald-500"
                  : qualitySummary.tone === "amber"
                  ? "text-amber-500"
                  : qualitySummary.tone === "rose"
                  ? "text-rose-500"
                  : "text-slate-400"
              }`}
            >
              {qualitySummary.label}
            </span>
            <p className="text-[11px] text-slate-400 text-center mt-1">
              {typeof data?.atsScore === "number"
                ? `Scored ${data.atsScore}/100 across 4 automated parsing dimensions.`
                : "Overall ATS score not computed by the server."}
            </p>
          </div>

          {/* Sub-Score Dimensions with Interactive Explanations */}
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                Scoring Dimensions
              </h3>
              <span className="text-[11px] text-slate-500">Click to inspect</span>
            </div>

            {dimensions.map((dim) => {
              const hasVal = typeof dim.value === "number";
              const clamped = hasVal ? Math.min(100, Math.max(0, dim.value as number)) : 0;
              const explanation = ATS_DIMENSION_EXPLANATIONS[dim.key];
              const isExpanded = expandedDimension === dim.key;

              return (
                <div
                  key={dim.key}
                  className={`p-3 rounded-xl border transition-all ${
                    isExpanded
                      ? isDark
                        ? "bg-slate-950/90 border-emerald-500/40"
                        : "bg-emerald-50/50 border-emerald-300"
                      : isDark
                      ? "bg-slate-950/40 border-slate-800/80 hover:border-slate-700"
                      : "bg-slate-50/60 border-slate-200 hover:border-slate-300"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => toggleDimension(dim.key)}
                    aria-expanded={isExpanded}
                    className="w-full text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400 rounded-lg"
                  >
                    <div
                      className={`flex justify-between text-xs font-semibold mb-1.5 ${
                        isDark ? "text-slate-200" : "text-slate-800"
                      }`}
                    >
                      <span className="flex items-center gap-1.5">
                        <span>{dim.label}</span>
                        <span className="text-[10px] text-slate-400">
                          {isExpanded ? "▲" : "▼"}
                        </span>
                      </span>
                      <span className="font-mono">{hasVal ? `${dim.value}%` : "Unavailable"}</span>
                    </div>
                    <div
                      className={`w-full rounded-full h-2 overflow-hidden ${
                        isDark ? "bg-slate-800" : "bg-slate-200"
                      }`}
                    >
                      <div
                        className={`${dim.barClass} h-2 rounded-full transition-all duration-500`}
                        style={{ width: `${clamped}%` }}
                      />
                    </div>
                  </button>

                  {/* Expanded Dimension Explanation */}
                  {isExpanded && explanation && (
                    <div className="mt-3 pt-2.5 border-t border-slate-700/40 text-xs space-y-1.5 animate-fadeIn">
                      <p className={`text-[11px] leading-relaxed ${isDark ? "text-slate-300" : "text-slate-600"}`}>
                        {explanation.description}
                      </p>
                      <div className="p-2 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-[11px] text-emerald-400">
                        <strong>Action Tip: </strong>{explanation.tip}
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {/* Document Telemetry */}
          <div
            className={`grid grid-cols-3 gap-2 pt-3 border-t text-center ${
              isDark ? "border-slate-800" : "border-slate-200"
            }`}
          >
            <div>
              <p className="text-sm font-bold font-mono">{data.wordCount ?? "—"}</p>
              <p className="text-[11px] text-slate-400">Words</p>
            </div>
            <div>
              <p className="text-sm font-bold font-mono">{data.metricsCount ?? 0}</p>
              <p className="text-[11px] text-slate-400">Metrics</p>
            </div>
            <div>
              <p className="text-sm font-bold font-mono">{data.actionVerbs?.length ?? 0}</p>
              <p className="text-[11px] text-slate-400">Action Verbs</p>
            </div>
          </div>

          {/* Strengths */}
          {strengthsList.length > 0 && (
            <div
              className={`pt-3 border-t ${
                isDark ? "border-slate-800/60" : "border-slate-200"
              }`}
            >
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">
                Detected Strengths ({strengthsList.length})
              </h3>
              <ul className="space-y-1.5" aria-label="Detected strengths list">
                {strengthsList.map((str, idx) => (
                  <li key={idx} className="flex items-start gap-2 text-xs">
                    <IconCheckCircle size={14} className="text-emerald-500 shrink-0 mt-0.5" />
                    <span className={isDark ? "text-slate-300" : "text-slate-700"}>
                      {str}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>

        {/* Right Column: Skills, Section Recognition, Experience/Education, Prioritized Suggestions */}
        <section
          aria-label="Extracted Skills and Section Analysis"
          className={`lg:col-span-2 p-6 rounded-2xl border backdrop-blur-md space-y-6 ${
            isDark
              ? "bg-slate-900/80 border-slate-800 text-slate-100"
              : "bg-white border-slate-200 text-slate-900 shadow-sm"
          }`}
        >
          {/* Section Recognition & Information Gap Guidance */}
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-bold">Section-Level Recognition</h2>
                <p className={`text-xs mt-0.5 ${isDark ? "text-slate-400" : "text-slate-600"}`}>
                  Standard professional sections detected by automated document parsing.
                </p>
              </div>
            </div>

            {detectedSectionEntries.length > 0 ? (
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
                {detectedSectionEntries.map(([section, present]) => {
                  const guidance = getSectionGuidance(section);
                  return (
                    <div
                      key={section}
                      className={`p-3 rounded-xl border text-xs flex flex-col justify-between ${
                        present
                          ? isDark
                            ? "bg-emerald-950/20 border-emerald-500/30 text-emerald-300"
                            : "bg-emerald-50 border-emerald-200 text-emerald-900"
                          : isDark
                          ? "bg-amber-950/20 border-amber-500/30 text-amber-300"
                          : "bg-amber-50 border-amber-200 text-amber-900"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-1 mb-1">
                        <span className="font-semibold capitalize truncate">{guidance.label}</span>
                        {present ? (
                          <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-400">
                            ✓ Detected
                          </span>
                        ) : (
                          <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-400">
                            ⚠ Unmentioned
                          </span>
                        )}
                      </div>
                      <p className={`text-[11px] leading-snug mt-1 opacity-80 ${isDark ? "text-slate-400" : "text-slate-600"}`}>
                        {present
                          ? "Structure detected and indexed."
                          : guidance.guidance}
                      </p>
                    </div>
                  );
                })}
              </div>
            ) : (
              <div
                className={`p-3 rounded-xl border text-xs ${
                  isDark ? "bg-slate-950/40 border-slate-800 text-slate-400" : "bg-slate-50 border-slate-200 text-slate-600"
                }`}
              >
                Section detection telemetry was not returned for this analysis.
              </div>
            )}

            {missingCriticalSectionsList.length > 0 && (
              <div
                role="alert"
                className={`p-3 rounded-xl border text-xs flex items-start gap-2.5 ${
                  isDark
                    ? "bg-amber-950/30 border-amber-700/60 text-amber-200"
                    : "bg-amber-50 border-amber-300 text-amber-900"
                }`}
              >
                <IconAlertTriangle size={16} className="shrink-0 text-amber-500 mt-0.5" />
                <div>
                  <p className="font-semibold">Missing Recommended Sections</p>
                  <p className="text-[11px] mt-0.5">
                    Your resume appears to lack: <strong>{missingCriticalSectionsList.join(", ")}</strong>. These are vital for ATS indexing. Consider adding standard headings to boost match scores.
                  </p>
                </div>
              </div>
            )}
          </div>

          {/* Extracted Skills with Search Filter */}
          <div className="space-y-3 pt-2 border-t border-slate-800/60">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <h3 className="text-base font-bold">Extracted Canonical Skills</h3>
                <p className={`text-xs ${isDark ? "text-slate-400" : "text-slate-600"}`}>
                  Technical tools, frameworks, and domain competencies grounded in your resume text.
                </p>
              </div>
              <div className="flex items-center gap-2">
                <span
                  className={`text-xs font-mono font-semibold px-2.5 py-1 rounded-lg border ${
                    isDark
                      ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                      : "bg-emerald-50 text-emerald-800 border-emerald-200"
                  }`}
                >
                  {rawSkillsList.length} Skills Detected
                </span>
              </div>
            </div>

            {/* Skill Search Input */}
            {rawSkillsList.length > 6 && (
              <div className="relative max-w-sm">
                <input
                  type="text"
                  value={skillSearch}
                  onChange={(e) => setSkillSearch(e.target.value)}
                  placeholder="Filter extracted skills..."
                  aria-label="Filter extracted skills"
                  className={`w-full pl-9 pr-3 py-1.5 text-xs rounded-xl border focus:outline-none focus:ring-2 focus:ring-emerald-500/50 transition ${
                    isDark
                      ? "bg-slate-950/80 border-slate-800 text-slate-100 placeholder:text-slate-500"
                      : "bg-slate-50 border-slate-300 text-slate-900 placeholder:text-slate-400"
                  }`}
                />
                <IconSearch
                  size={14}
                  className="absolute left-3 top-2.5 text-slate-500 pointer-events-none"
                />
                {skillSearch && (
                  <button
                    type="button"
                    onClick={() => setSkillSearch("")}
                    className="absolute right-2.5 top-2 text-slate-400 hover:text-slate-200 text-xs"
                    aria-label="Clear filter"
                  >
                    ✕
                  </button>
                )}
              </div>
            )}

            {/* Skills Pills */}
            {(() => {
              const displaySkills = showAllSkills || skillSearch.trim() || filteredSkills.length <= 24
                ? filteredSkills
                : filteredSkills.slice(0, 24);

              return (
                <div className="space-y-3">
                  <div className="flex flex-wrap gap-2" role="list" aria-label="Extracted skills">
                    {displaySkills.length > 0 ? (
                      displaySkills.map((skill, idx) => (
                        <span
                          key={idx}
                          role="listitem"
                          className={`inline-flex items-center gap-1.5 px-3 py-1 text-xs font-medium rounded-lg border transition ${
                            isDark
                              ? "text-emerald-300 bg-emerald-500/10 border-emerald-500/20 hover:border-emerald-500/40"
                              : "text-emerald-800 bg-emerald-50 border-emerald-200 hover:border-emerald-300"
                          }`}
                        >
                          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                          <span>{skill}</span>
                        </span>
                      ))
                    ) : rawSkillsList.length > 0 ? (
                      <div
                        className={`p-3 rounded-xl border text-xs w-full ${
                          isDark
                            ? "bg-slate-950/40 border-slate-800 text-slate-400"
                            : "bg-slate-50 border-slate-200 text-slate-600"
                        }`}
                      >
                        No skills matched &ldquo;{skillSearch}&rdquo;.
                      </div>
                    ) : (
                      <div
                        className={`p-3 rounded-xl border text-xs w-full ${
                          isDark
                            ? "bg-slate-950/40 border-slate-800 text-slate-400"
                            : "bg-slate-50 border-slate-200 text-slate-600"
                        }`}
                      >
                        No explicit technical skills recognized in this document. Add explicit tool and taxonomy keywords in your resume to ensure matching.
                      </div>
                    )}
                  </div>

                  {filteredSkills.length > 24 && !skillSearch.trim() && (
                    <div className="pt-1">
                      <button
                        type="button"
                        onClick={() => setShowAllSkills((prev) => !prev)}
                        className={`text-xs font-semibold px-3 py-1.5 rounded-lg border transition cursor-pointer ${
                          isDark
                            ? "bg-slate-800 border-slate-700 text-slate-300 hover:bg-slate-700 hover:text-white"
                            : "bg-slate-100 border-slate-200 text-slate-700 hover:bg-slate-200"
                        }`}
                      >
                        {showAllSkills
                          ? "Show fewer skills (first 24)"
                          : `Show all ${filteredSkills.length} extracted skills (${filteredSkills.length - 24} more)`}
                      </button>
                    </div>
                  )}
                </div>
              );
            })()}
          </div>

          {/* Experience & Education Findings */}
          <div className="space-y-3 pt-2 border-t border-slate-800/60">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold">Experience &amp; Work History</h3>
              <span className={`text-xs ${isDark ? "text-slate-400" : "text-slate-500"}`}>
                {experienceList.length > 0
                  ? `${experienceList.length} Role${experienceList.length > 1 ? "s" : ""} Parsed`
                  : "Section Status"}
              </span>
            </div>

            {experienceList.length > 0 ? (
              <div className="space-y-3">
                {experienceList.map((exp, idx) => (
                  <article
                    key={idx}
                    className={`p-4 rounded-xl border transition ${
                      isDark
                        ? "bg-slate-950/80 border-slate-800"
                        : "bg-slate-50 border-slate-200"
                    }`}
                  >
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between text-xs font-bold gap-1">
                      <span className="text-sm font-semibold">{exp.title}</span>
                      <span className="font-mono text-[11px] text-slate-400">{exp.period}</span>
                    </div>
                    <p className="text-xs font-semibold mt-0.5 text-emerald-500">
                      {exp.company}
                    </p>
                    <p className="text-xs mt-2 leading-relaxed opacity-85">{exp.summary}</p>
                  </article>
                ))}
              </div>
            ) : (
              <div
                className={`p-4 rounded-xl border text-xs space-y-2 ${
                  isDark
                    ? "bg-slate-950/80 border-slate-800 text-slate-300"
                    : "bg-slate-50 border-slate-200 text-slate-700"
                }`}
              >
                <div className="flex flex-wrap gap-4 font-semibold">
                  <span>
                    Experience section:{" "}
                    {data?.detectedSections?.experience ? (
                      <span className="text-emerald-500 font-bold">✓ Detected</span>
                    ) : (
                      <span className="text-amber-500 font-bold">⚠ Not Detected</span>
                    )}
                  </span>
                  <span>
                    Education section:{" "}
                    {data?.detectedSections?.education ? (
                      <span className="text-emerald-500 font-bold">✓ Detected</span>
                    ) : (
                      <span className="text-amber-500 font-bold">⚠ Not Detected</span>
                    )}
                  </span>
                </div>
                <p className={`text-[11px] leading-relaxed ${isDark ? "text-slate-400" : "text-slate-600"}`}>
                  Individual role and education breakdowns are cross-referenced directly against job requisitions during candidate matching.
                </p>
              </div>
            )}
          </div>

          {/* Prioritized Improvement Suggestions & Action Plan */}
          <div className="space-y-3 pt-2 border-t border-slate-800/60">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-base font-bold">
                  Prioritized Action Items ({issuesList.length})
                </h3>
                <p className={`text-xs ${isDark ? "text-slate-400" : "text-slate-600"}`}>
                  Actionable suggestions ranked by impact on automated parsing and candidate matching.
                </p>
              </div>
            </div>

            {issuesList.length > 0 ? (
              <div className="space-y-3">
                {/* High Priority Actions */}
                {prioritizedIssues.high.length > 0 && (
                  <div className="space-y-2">
                    <h4 className="text-xs font-bold uppercase tracking-wider text-rose-400 flex items-center gap-1.5">
                      <span className="w-2 h-2 rounded-full bg-rose-500" />
                      High Priority (Critical Impact)
                    </h4>
                    {prioritizedIssues.high.map((iss, idx) => (
                      <div
                        key={`high-${idx}`}
                        className={`p-3.5 rounded-xl border text-xs space-y-1 ${
                          isDark
                            ? "bg-rose-950/30 border-rose-800/60 text-rose-200"
                            : "bg-rose-50 border-rose-200 text-rose-900"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <p className="font-semibold text-sm">{iss.issue}</p>
                          <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase bg-rose-500/20 text-rose-400 border border-rose-500/30 shrink-0">
                            High Impact
                          </span>
                        </div>
                        <p className={`text-xs ${isDark ? "text-slate-300" : "text-slate-700"}`}>
                          <strong>Recommendation: </strong>
                          {iss.recommendation || "Address this section or format issue to prevent parsing drops."}
                        </p>
                      </div>
                    ))}
                  </div>
                )}

                {/* Medium Priority Improvements */}
                {prioritizedIssues.medium.length > 0 && (
                  <div className="space-y-2">
                    <h4 className="text-xs font-bold uppercase tracking-wider text-amber-400 flex items-center gap-1.5">
                      <span className="w-2 h-2 rounded-full bg-amber-500" />
                      Medium Priority (Enhancement)
                    </h4>
                    {prioritizedIssues.medium.map((iss, idx) => (
                      <div
                        key={`med-${idx}`}
                        className={`p-3.5 rounded-xl border text-xs space-y-1 ${
                          isDark
                            ? "bg-amber-950/20 border-amber-800/50 text-amber-200"
                            : "bg-amber-50 border-amber-200 text-amber-900"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <p className="font-semibold text-sm">{iss.issue}</p>
                          <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase bg-amber-500/20 text-amber-400 border border-amber-500/30 shrink-0">
                            Medium Impact
                          </span>
                        </div>
                        <p className={`text-xs ${isDark ? "text-slate-300" : "text-slate-700"}`}>
                          <strong>Recommendation: </strong>
                          {iss.recommendation || "Refine this area to strengthen ATS scoring."}
                        </p>
                      </div>
                    ))}
                  </div>
                )}

                {/* Low Priority Polish */}
                {prioritizedIssues.low.length > 0 && (
                  <div className="space-y-2">
                    <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                      <span className="w-2 h-2 rounded-full bg-slate-400" />
                      Low Priority (Refinement)
                    </h4>
                    {prioritizedIssues.low.map((iss, idx) => (
                      <div
                        key={`low-${idx}`}
                        className={`p-3 rounded-xl border text-xs space-y-1 ${
                          isDark
                            ? "bg-slate-950/60 border-slate-800 text-slate-300"
                            : "bg-slate-50 border-slate-200 text-slate-700"
                        }`}
                      >
                        <p className="font-semibold">{iss.issue}</p>
                        <p className={`text-[11px] ${isDark ? "text-slate-400" : "text-slate-600"}`}>
                          <strong>Recommendation: </strong>
                          {iss.recommendation || "Minor polish to further improve readability."}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <div
                className={`p-4 rounded-xl border text-xs flex items-center gap-3 ${
                  isDark
                    ? "bg-slate-950/40 border-slate-800 text-slate-400"
                    : "bg-slate-50 border-slate-200 text-slate-600"
                }`}
              >
                <IconCheckCircle size={18} className="text-emerald-500 shrink-0" />
                <span>
                  No critical ATS formatting or structural issues were flagged. Your document structure is clean and ready for matching against open jobs.
                </span>
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  );
};
