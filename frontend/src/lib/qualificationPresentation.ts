/**
 * Utility for evaluating and presenting candidate qualification coverage.
 * Resolves the presentation edge case where transferable, missing, or unverified
 * requirements could falsely display "All met".
 */

export interface CandidateSkillEvidenceLike {
  requirement?: string | null;
  claim?: string | null;
  sourceText?: string | null;
  type?: string | null;
  details?: string | null;
  required?: boolean | null;
}

export interface CandidateMatchDataLike {
  matched_skills?: string[] | null;
  missing_skills?: string[] | null;
  transferable_skills?: string[] | null;
  skill_evidence?: CandidateSkillEvidenceLike[] | null;
  overall_match_score?: number | null;
}

export interface QualificationPresentationResult {
  totalDirectRequirements: number;
  totalSkillsEncountered: number;

  // Categorized required skills
  requiredSkillsTotal: number;
  requiredSkillsMatched: string[];
  requiredSkillsTransferable: string[];
  requiredSkillsMissing: string[];
  requiredSkillsIncomplete: string[];

  // Categorized preferred skills
  preferredSkillsMatched: string[];
  preferredSkillsTransferable: string[];
  preferredSkillsMissing: string[];

  // Missing skills with unknown requirement metadata
  unspecifiedMissingSkills: string[];

  // Coverage flags
  isAllMet: boolean;
  hasMandatoryGaps: boolean;
  hasTransferableOnly: boolean;
  hasIncompleteEvidence: boolean;
  hasNoRequirementsSpecified: boolean;

  // Metric 4 Presentation Tokens
  metricGapsCount: number;
  metricGapsLabel: string;
  metricColorClass: string;
  summaryExplanation: string;
}

export function evaluateQualificationCoverage(
  data?: CandidateMatchDataLike | null
): QualificationPresentationResult {
  const matchedSkills = Array.isArray(data?.matched_skills) ? data.matched_skills : [];
  const missingSkills = Array.isArray(data?.missing_skills) ? data.missing_skills : [];
  const transferableSkills = Array.isArray(data?.transferable_skills) ? data.transferable_skills : [];
  const skillEvidence = Array.isArray(data?.skill_evidence) ? data.skill_evidence : [];

  const matchedCount = matchedSkills.length;
  const missingCount = missingSkills.length;
  const transferableCount = transferableSkills.length;
  const totalDirectRequirements = matchedCount + missingCount;
  const totalSkillsEncountered = matchedCount + transferableCount + missingCount;

  // Map each skill by normalized lowercase key
  const evidenceMap = new Map<
    string,
    {
      name: string;
      required: boolean | null;
      type: string;
    }
  >();

  for (const ev of skillEvidence) {
    if (!ev?.requirement || typeof ev.requirement !== "string") continue;
    const name = ev.requirement.trim();
    if (!name) continue;

    const key = name.toLowerCase();
    const isRequired =
      typeof ev.required === "boolean"
        ? ev.required
        : ev.details === "required"
        ? true
        : ev.details === "preferred"
        ? false
        : null;

    evidenceMap.set(key, {
      name,
      required: isRequired,
      type: (ev.type || "not_detected").toLowerCase(),
    });
  }

  const requiredSkillsMatched: string[] = [];
  const requiredSkillsTransferable: string[] = [];
  const requiredSkillsMissing: string[] = [];
  const requiredSkillsIncomplete: string[] = [];

  const preferredSkillsMatched: string[] = [];
  const preferredSkillsTransferable: string[] = [];
  const preferredSkillsMissing: string[] = [];

  const unspecifiedMissingSkills: string[] = [];

  // 1. Process all explicitly registered evidence items
  const processedKeys = new Set<string>();

  for (const [key, item] of evidenceMap.entries()) {
    processedKeys.add(key);

    if (item.required === true) {
      if (item.type === "matched") {
        requiredSkillsMatched.push(item.name);
      } else if (item.type === "transferable") {
        requiredSkillsTransferable.push(item.name);
      } else if (item.type === "not_provided" || item.type === "incomplete") {
        requiredSkillsIncomplete.push(item.name);
      } else {
        // "not_detected" or "gap"
        requiredSkillsMissing.push(item.name);
      }
    } else if (item.required === false) {
      if (item.type === "matched") {
        preferredSkillsMatched.push(item.name);
      } else if (item.type === "transferable") {
        preferredSkillsTransferable.push(item.name);
      } else {
        preferredSkillsMissing.push(item.name);
      }
    } else {
      // Required flag is unknown / unprovided
      if (item.type === "not_detected" || item.type === "gap") {
        unspecifiedMissingSkills.push(item.name);
      }
    }
  }

  // 2. Incorporate root arrays if not already represented in evidenceMap
  for (const skill of matchedSkills) {
    const key = skill.toLowerCase();
    if (!processedKeys.has(key)) {
      processedKeys.add(key);
      // Untagged direct match: neither explicitly required nor preferred
    }
  }

  for (const skill of transferableSkills) {
    const key = skill.toLowerCase();
    if (!processedKeys.has(key)) {
      processedKeys.add(key);
      // Untagged transferable
    }
  }

  for (const skill of missingSkills) {
    const key = skill.toLowerCase();
    if (!processedKeys.has(key)) {
      processedKeys.add(key);
      unspecifiedMissingSkills.push(skill);
    }
  }

  const requiredSkillsTotal =
    requiredSkillsMatched.length +
    requiredSkillsTransferable.length +
    requiredSkillsMissing.length +
    requiredSkillsIncomplete.length;

  const hasNoRequirementsSpecified = requiredSkillsTotal === 0;
  const hasMandatoryGaps = requiredSkillsMissing.length > 0;
  const hasTransferableOnly = !hasMandatoryGaps && requiredSkillsTransferable.length > 0;
  const hasIncompleteEvidence =
    !hasMandatoryGaps &&
    !hasTransferableOnly &&
    (requiredSkillsIncomplete.length > 0 || unspecifiedMissingSkills.length > 0);

  // STRICT INVARIANT: "All met" is ONLY permitted when:
  // 1. There is at least one mandatory requirement specified.
  // 2. Zero mandatory gaps exist.
  // 3. Zero mandatory skills rely solely on transferable evidence.
  // 4. Zero mandatory skills have incomplete evidence.
  // 5. Zero unspecified missing skills exist.
  // 6. Every mandatory requirement is directly satisfied.
  const isAllMet =
    !hasNoRequirementsSpecified &&
    !hasMandatoryGaps &&
    !hasTransferableOnly &&
    !hasIncompleteEvidence &&
    requiredSkillsMatched.length === requiredSkillsTotal;

  let metricGapsCount = 0;
  let metricGapsLabel = "All met";
  let metricColorClass = "text-emerald-500";
  let summaryExplanation = "All mandatory requirements verified with direct evidence.";

  if (isAllMet) {
    metricGapsCount = 0;
    metricGapsLabel = "All met";
    metricColorClass = "text-emerald-500";
    summaryExplanation = "All mandatory requirements verified with direct evidence.";
  } else if (hasNoRequirementsSpecified) {
    metricGapsCount = 0;
    metricGapsLabel = totalSkillsEncountered > 0 ? "preferred only" : "none specified";
    metricColorClass = "text-slate-400";
    summaryExplanation =
      totalSkillsEncountered > 0
        ? "Role defines preferred skills with no mandatory requirements."
        : "No mandatory skill requirements defined for this requisition.";
  } else if (hasMandatoryGaps) {
    metricGapsCount = requiredSkillsMissing.length;
    metricGapsLabel = requiredSkillsMissing.length === 1 ? "mandatory gap" : "mandatory gaps";
    metricColorClass = "text-rose-400";
    summaryExplanation = `${requiredSkillsMissing.length} mandatory requirement${
      requiredSkillsMissing.length > 1 ? "s" : ""
    } not detected in candidate evidence.`;
  } else if (hasTransferableOnly) {
    metricGapsCount = requiredSkillsTransferable.length;
    metricGapsLabel = "transferable";
    metricColorClass = "text-teal-400";
    summaryExplanation = `${requiredSkillsTransferable.length} mandatory requirement${
      requiredSkillsTransferable.length > 1 ? "s" : ""
    } satisfied via adjacent transferable capabilities; direct evidence not detected.`;
  } else if (hasIncompleteEvidence) {
    metricGapsCount = requiredSkillsIncomplete.length + unspecifiedMissingSkills.length;
    metricGapsLabel = "unverified";
    metricColorClass = "text-amber-400";
    summaryExplanation =
      "Requirement priority metadata or qualification evidence is incomplete or unverified.";
  }

  return {
    totalDirectRequirements,
    totalSkillsEncountered,
    requiredSkillsTotal,
    requiredSkillsMatched,
    requiredSkillsTransferable,
    requiredSkillsMissing,
    requiredSkillsIncomplete,
    preferredSkillsMatched,
    preferredSkillsTransferable,
    preferredSkillsMissing,
    unspecifiedMissingSkills,
    isAllMet,
    hasMandatoryGaps,
    hasTransferableOnly,
    hasIncompleteEvidence,
    hasNoRequirementsSpecified,
    metricGapsCount,
    metricGapsLabel,
    metricColorClass,
    summaryExplanation,
  };
}
