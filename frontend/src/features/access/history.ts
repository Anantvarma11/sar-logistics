import type { HistoryEvent } from '@/api/access'

const ACTIONS: Record<string, string> = {
  'auth.signed_in': 'Signed in',
  'auth.signed_out': 'Signed out',
  'auth.sign_in_failed': 'Sign-in failed',
  'auth.password_changed': 'Changed their password',
  'auth.other_sessions_ended': 'Other sessions signed out',
  'user.created': 'Account added',
  'user.updated': 'Details changed',
  'user.roles_changed': 'Roles changed',
  'user.password_reset': 'Password reset',
  'user.signed_out_everywhere': 'Signed out everywhere',
  'user.deactivated': 'Account deactivated',
  'user.reactivated': 'Account reactivated',
  'request.created': 'Access requested',
  'request.in_progress': 'Access request: review started',
  'request.approved': 'Access request approved',
  'request.rejected': 'Access request rejected',
  'support.created': 'Support requested',
  'support.replied': 'Support message added',
  'support.in_progress': 'Support request started',
  'support.resolved': 'Support request resolved',
  'support.open': 'Support request opened again',
  'role.created': 'Role created',
  'role.updated': 'Role changed',
  'role.deleted': 'Role deleted',
  'organization.updated': 'Organization profile changed',
  'unit.created': 'Business unit added',
  'unit.updated': 'Business unit changed',
  'team.created': 'Team added',
  'team.updated': 'Team changed',
  'team.member_added': 'Team member added',
  'team.member_removed': 'Team member removed',
  'project.created': 'Project added',
  'project.updated': 'Project changed',
  'project.access_given': 'Project access given',
  'project.access_removed': 'Project access removed',
  'project.dataset_moved': 'Dataset moved to another project',
  'samples.added': 'Sample records added',
  'samples.removed': 'Sample records removed',
  'data.uploaded': 'File uploaded',
  'enquiry.created': 'Enquiry added',
  'enquiry.moved': 'Enquiry moved',
  'enquiry.samples_added': 'Sample enquiries added',
}

const list = (value: unknown) => (Array.isArray(value) ? value.join(', ') : '')

/** One line, such as "Roles changed: added Analyst". */
export function eventText({ action, target_label, details }: HistoryEvent): string {
  const text = ACTIONS[action] ?? action
  const who = details?.member ?? details?.to ?? details?.from
  if (typeof who === 'string') return `${text}: ${who}, ${target_label}`
  if (action !== 'user.roles_changed') return text
  const parts = [
    list(details?.added) && `added ${list(details?.added)}`,
    list(details?.removed) && `removed ${list(details?.removed)}`,
  ].filter(Boolean)
  return `${text}: ${parts.join(', ')}`
}
