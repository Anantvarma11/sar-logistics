/** Money arrives as whole paise and is converted only here, for display. */

const MINUS = '−'
const sign = (value: number) => (value < 0 ? MINUS : '')

/** The exact amount with Indian grouping, such as ₹1,23,45,678.90 */
export function formatRupees(paise: number): string {
  const positive = Math.abs(paise)
  const rupees = Math.floor(positive / 100).toLocaleString('en-IN')
  return `${sign(paise)}₹${rupees}.${String(positive % 100).padStart(2, '0')}`
}

/** A short amount for cards, such as ₹1.23 Cr */
export function formatShort(paise: number): string {
  const rupees = Math.abs(paise) / 100
  if (rupees >= 1e7) return `${sign(paise)}₹${(rupees / 1e7).toFixed(2)} Cr`
  if (rupees >= 1e5) return `${sign(paise)}₹${(rupees / 1e5).toFixed(2)} L`
  return formatRupees(paise)
}

export function formatChange(paise: number): string {
  return paise > 0 ? `+${formatRupees(paise)}` : formatRupees(paise)
}

/** An amount that may not be in rupees. It is never converted. */
export function formatAmount(minorUnits: number, currency: string | null): string {
  if (currency === 'INR') return formatRupees(minorUnits)
  const amount = `${sign(minorUnits)}${(Math.abs(minorUnits) / 100).toLocaleString('en-US', { minimumFractionDigits: 2 })}`
  return currency ? `${currency} ${amount}` : `${amount} (currency not given)`
}

export const formatCount = (count: number) => count.toLocaleString('en-IN')

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

/** A calendar date, which has no time zone: 2025-08-13 becomes 13 Aug 2025. */
export function formatDate(iso: string): string {
  const [year, month, day] = iso.slice(0, 10).split('-').map(Number)
  return `${day} ${MONTHS[month! - 1]} ${year}`
}

/** A moment in time, always shown in India time, which is five and a half hours ahead of UTC. */
export function formatTime(iso: string): string {
  const india = new Date(new Date(iso).getTime() + 5.5 * 60 * 60 * 1000).toISOString()
  return `${formatDate(india)}, ${india.slice(11, 16)}`
}

export const plural = (count: number, one: string, many = `${one}s`) =>
  `${formatCount(count)} ${count === 1 ? one : many}`
