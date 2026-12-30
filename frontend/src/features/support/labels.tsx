import type { SupportCategory, SupportStatus } from '@/api/support'
import { Tag } from '@/components/ui'

export const CATEGORY: Record<SupportCategory, string> = {
  data: 'Data question',
  access: 'Access',
  problem: 'Problem',
  suggestion: 'Suggestion',
}

export const SUPPORT_STATUS: Record<SupportStatus, string> = {
  open: 'Open',
  in_progress: 'In Progress',
  resolved: 'Resolved',
}

const LOOK: Record<SupportStatus, string> = {
  open: 'border-field',
  in_progress: 'border-accent text-accent',
  resolved: 'border-good text-good',
}

export const SupportTag = ({ status }: { status: SupportStatus }) => (
  <Tag look={LOOK[status]}>{SUPPORT_STATUS[status]}</Tag>
)
