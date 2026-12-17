export const formatINR = (n) => `₹${Number(n).toLocaleString('en-IN')}`

// 0–100 score -> Tailwind colour classes + map colour
export function scoreTone(score) {
  if (score >= 70) return { text: 'text-emerald-700', bg: 'bg-emerald-100', hex: '#059669' }
  if (score >= 45) return { text: 'text-amber-700', bg: 'bg-amber-100', hex: '#d97706' }
  return { text: 'text-rose-700', bg: 'bg-rose-100', hex: '#e11d48' }
}
