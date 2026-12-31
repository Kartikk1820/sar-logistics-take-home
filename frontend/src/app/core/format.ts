/** Formatting in the way Indian business readers expect: lakh / crore, en-IN digit grouping. */

const fullFmt = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 });
const intFmt = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 });
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/** ₹35.75 Cr / ₹41.1 L / ₹12,345 */
export function inrShort(v: number | null | undefined): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '–';
  const sign = v < 0 ? '−' : '';
  const a = Math.abs(v);
  if (a >= 1e7) return `${sign}₹${(a / 1e7).toFixed(2)} Cr`;
  if (a >= 1e5) return `${sign}₹${(a / 1e5).toFixed(1)} L`;
  return `${sign}₹${intFmt.format(a)}`;
}

/** ₹3,57,51,908 */
export function inrFull(v: number | null | undefined): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '–';
  return fullFmt.format(v).replace('-', '−');
}

export function int(v: number | null | undefined): string {
  return v === null || v === undefined ? '–' : intFmt.format(v);
}

export function pct(v: number | null | undefined, digits = 1): string {
  return v === null || v === undefined ? '–' : `${v.toFixed(digits)}%`;
}

/** '2026-11' -> 'Nov 2026' */
export function monthLabel(m: string | null | undefined): string {
  if (!m) return '';
  const [y, mm] = m.split('-');
  return `${MONTHS[Number(mm) - 1]} ${y}`;
}

/** '2026-11-03' -> '03 Nov 2026'. Parsed from the string: no Date object, so no timezone shift. */
export function dateLabel(d: string | null | undefined, withYear = true): string {
  if (!d) return '–';
  const [y, m, day] = d.slice(0, 10).split('-');
  return `${day} ${MONTHS[Number(m) - 1]}${withYear ? ' ' + y : ''}`;
}

/** % change, or null when there is no base. */
export function change(cur: number | null | undefined, prev: number | null | undefined): number | null {
  if (cur === null || cur === undefined || !prev) return null;
  return ((cur - prev) / Math.abs(prev)) * 100;
}

export function toCsvUrl(base: string, params: Record<string, string | undefined>): string {
  const q = Object.entries(params).filter(([, v]) => v).map(([k, v]) => `${k}=${encodeURIComponent(v as string)}`).join('&');
  return q ? `${base}?${q}` : base;
}

/** Add days to an ISO date string using UTC arithmetic (no local-timezone drift). */
export function addDays(iso: string, days: number): string {
  const [y, m, d] = iso.split('-').map(Number);
  const t = new Date(Date.UTC(y, m - 1, d + days));
  return t.toISOString().slice(0, 10);
}
