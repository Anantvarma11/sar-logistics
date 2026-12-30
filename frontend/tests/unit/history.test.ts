import { expect, test } from 'vitest'
import type { HistoryEvent } from '@/api/access'
import { eventText } from '@/features/access/history'

const event = (action: string, target_label: string, details: HistoryEvent['details']): HistoryEvent => ({
  id: '1',
  occurred_at: '2026-01-08T19:00:00Z',
  actor_label: 'Someone',
  target_type: 'any',
  action,
  target_label,
  details,
})

test('history lines name a person only where there is one', () => {
  expect(eventText(event('team.member_added', 'Sea', { member: 'Asha' }))).toBe('Team member added: Asha, Sea')
  expect(eventText(event('project.access_given', 'Review', { to: 'Asha' }))).toBe('Project access given: Asha, Review')
  expect(eventText(event('project.access_removed', 'Review', { from: 'Sea' }))).toBe(
    'Project access removed: Sea, Review',
  )
  // Here "to" is the new status, not a person.
  expect(eventText(event('request.approved', 'Analyst', { from: 'in_progress', to: 'approved' }))).toBe(
    'Access request approved',
  )
  expect(eventText(event('enquiry.moved', 'Enquiry', { from: 'New', to: 'Quoted' }))).toBe('Enquiry moved')
  expect(eventText(event('user.roles_changed', 'Asha', { added: ['Analyst'], removed: [] }))).toBe(
    'Roles changed: added Analyst',
  )
})
