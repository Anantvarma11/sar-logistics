import type { Limits } from '@/api/security'

/** The server accepts exactly these. The highest are the ones the app started with. */
export const IDLE_CHOICES = [15, 30, 60, 120]
export const TOTAL_CHOICES = [4, 8, 12]

export const limitText = ({ idle_minutes, total_hours }: Limits) =>
  `End after ${idle_minutes} minutes without use, and after ${total_hours} hours in any case`
