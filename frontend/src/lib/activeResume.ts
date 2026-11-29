export const ACTIVE_RESUME_STORAGE_KEY = "careersync_active_resume_id";
export const ACTIVE_RESUME_EVENT = "careersync_active_resume_changed";

/**
 * Retrieves the currently active resume ID from local storage.
 * Safe for server-side rendering.
 */
export function getActiveResumeId(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return localStorage.getItem(ACTIVE_RESUME_STORAGE_KEY);
  } catch {
    return null;
  }
}

/**
 * Sets and persists the active resume ID, notifying all active listeners
 * across tabs and components.
 */
export function setActiveResumeId(id: string | null): void {
  if (typeof window === "undefined") return;
  try {
    if (id) {
      localStorage.setItem(ACTIVE_RESUME_STORAGE_KEY, id);
    } else {
      localStorage.removeItem(ACTIVE_RESUME_STORAGE_KEY);
    }
  } catch (err) {
    console.warn("Unable to write active resume to localStorage:", err);
  }

  try {
    window.dispatchEvent(
      new CustomEvent(ACTIVE_RESUME_EVENT, { detail: { resumeId: id } })
    );
  } catch {
    // Ignore environments where CustomEvent dispatch fails
  }
}

export interface MinimalResumeRecord {
  id: string;
  processing_status?: string;
  byte_size?: number;
  mime_type?: string;
  uploaded_at?: string;
}

/**
 * Resolves the active resume from a list of candidate resumes:
 * 1. Checks if the candidate previously selected an active resume and it still exists.
 * 2. If valid, retains that active resume.
 * 3. Otherwise, falls back to the most recent 'completed' resume, or the first available resume.
 * 4. Automatically synchronizes storage with the resolved active resume.
 */
export function resolveActiveResume<T extends MinimalResumeRecord>(resumes: T[]): T | null {
  if (!Array.isArray(resumes) || resumes.length === 0) {
    setActiveResumeId(null);
    return null;
  }

  const storedId = getActiveResumeId();
  if (storedId) {
    const matched = resumes.find((r) => r.id === storedId);
    if (matched) {
      return matched;
    }
  }

  // Fallback: prefer latest completed resume, or first in list
  const preferred = resumes.find((r) => r.processing_status === "completed") || resumes[0];
  if (preferred?.id) {
    setActiveResumeId(preferred.id);
  }
  return preferred || null;
}

/**
 * Subscribes to changes in active resume across components.
 * Returns an unbind cleanup function.
 */
export function onActiveResumeChange(callback: (resumeId: string | null) => void): () => void {
  if (typeof window === "undefined") return () => {};

  const handler = (evt: Event) => {
    const customEvt = evt as CustomEvent<{ resumeId: string | null }>;
    callback(customEvt.detail?.resumeId ?? getActiveResumeId());
  };

  const storageHandler = (evt: StorageEvent) => {
    if (evt.key === ACTIVE_RESUME_STORAGE_KEY) {
      callback(evt.newValue);
    }
  };

  window.addEventListener(ACTIVE_RESUME_EVENT, handler);
  window.addEventListener("storage", storageHandler);

  return () => {
    window.removeEventListener(ACTIVE_RESUME_EVENT, handler);
    window.removeEventListener("storage", storageHandler);
  };
}
