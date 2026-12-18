/**
 * Formats a backend UTC ISO-8601 timestamp string into the user's local timezone consistently.
 * Backfills missing trailing 'Z' when older records omitted timezone suffix.
 */
export function normalizeUtcIso(isoStr) {
  if (!isoStr || typeof isoStr !== 'string') return isoStr;
  const trimmed = isoStr.trim();
  if (!trimmed) return null;
  if (trimmed.endsWith('Z') || /[+-]\d{2}:\d{2}$/.test(trimmed)) {
    return trimmed;
  }
  return `${trimmed}Z`;
}

export function formatLocalDateTime(isoStr, fallback = '—') {
  if (!isoStr) return fallback;
  const normalized = normalizeUtcIso(isoStr);
  const d = new Date(normalized);
  if (Number.isNaN(d.getTime())) return fallback;
  return d.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

export function formatLocalDate(isoStr, fallback = '—') {
  if (!isoStr) return fallback;
  const normalized = normalizeUtcIso(isoStr);
  const d = new Date(normalized);
  if (Number.isNaN(d.getTime())) return fallback;
  return d.toLocaleDateString();
}
