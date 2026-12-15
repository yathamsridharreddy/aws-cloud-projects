const MONTHS_AFTER_DONATION = 3; // people are usually eligible again roughly 3 months later

/** Distance in km → "350 m", "4.2 km", "18 km". */
export function formatDistance(km) {
  if (km === null || km === undefined || Number.isNaN(Number(km))) return '—';
  const value = Number(km);
  if (value < 1) return `${Math.round(value * 1000)} m`;
  return `${value.toFixed(value < 10 ? 1 : 0)} km`;
}

/** The API returns SQLite timestamps in UTC without a timezone marker. */
export function parseServerDate(value) {
  if (!value) return null;
  const iso = value.includes('T') ? value : `${value.replace(' ', 'T')}Z`;
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? null : date;
}

export function timeAgo(value) {
  const date = parseServerDate(value);
  if (!date) return '';
  const seconds = Math.round((Date.now() - date.getTime()) / 1000);
  const units = [
    ['year', 31536000],
    ['month', 2592000],
    ['week', 604800],
    ['day', 86400],
    ['hour', 3600],
    ['minute', 60],
  ];
  for (const [unit, size] of units) {
    if (Math.abs(seconds) >= size) {
      const amount = Math.floor(seconds / size);
      return new Intl.RelativeTimeFormat('en', { numeric: 'auto' }).format(-amount, unit);
    }
  }
  return 'just now';
}

/** "2025-06" → "Jun 2025". */
export function formatMonth(yearMonth) {
  if (!yearMonth) return 'Not recorded';
  const [year, month] = yearMonth.split('-').map(Number);
  return new Date(year, month - 1, 1).toLocaleDateString('en-IN', { month: 'short', year: 'numeric' });
}

/** Whole months between "YYYY-MM" and today, or null when unknown. */
export function monthsSince(yearMonth) {
  if (!yearMonth) return null;
  const [year, month] = yearMonth.split('-').map(Number);
  const now = new Date();
  return (now.getFullYear() - year) * 12 + (now.getMonth() + 1 - month);
}

/** Human-friendly donor availability, based on the last donation month. */
export function donationEligibility(yearMonth) {
  const months = monthsSince(yearMonth);
  if (months === null) return { ready: true, text: 'No donation recorded yet' };
  if (months >= MONTHS_AFTER_DONATION) return { ready: true, text: 'Ready to donate again' };
  const [year, month] = yearMonth.split('-').map(Number);
  const next = new Date(year, month - 1 + MONTHS_AFTER_DONATION, 1);
  return {
    ready: false,
    text: `Usually eligible again from ${next.toLocaleDateString('en-IN', { month: 'short', year: 'numeric' })}`,
  };
}

export function statusLabel(status) {
  return { pending: 'Pending', accepted: 'Accepted', rejected: 'Declined', open: 'Open',
    fulfilled: 'Fulfilled', cancelled: 'Cancelled' }[status] || status;
}

export function facilityLabel(type) {
  return type === 'blood_bank' ? 'Blood bank' : 'Hospital';
}

export const URGENCY_LABEL = { normal: 'Normal', urgent: 'Urgent', critical: 'Critical' };

/** Today as YYYY-MM-DD in local time (for date inputs' min value). */
export function todayIso() {
  const now = new Date();
  const pad = (n) => String(n).padStart(2, '0');
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

export function formatDay(value) {
  if (!value) return 'Any day';
  const [year, month, day] = value.split('-').map(Number);
  return new Date(year, month - 1, day).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
}
