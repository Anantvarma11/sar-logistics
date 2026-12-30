import { queryOptions, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from './client'

export type RequestStatus = 'pending' | 'in_progress' | 'approved' | 'rejected'

export interface AccessRequest {
  id: string
  requester_name: string
  is_mine: boolean
  is_sample: boolean
  kind: 'role' | 'project'
  target_name: string
  reason: string
  status: RequestStatus
  handled_by: string | null
  decision_note: string | null
  created_at: string
  started_at: string | null
  decided_at: string | null
  /** Nobody has taken it yet, or the signed-in user has. */
  waits_for_me: boolean
  can_decide: boolean
}

export interface AccessRequestList {
  /** False when these are only the signed-in user's own. */
  sees_all: boolean
  requests: AccessRequest[]
}

export interface RequestableRole {
  id: string
  name: string
  description: string
  allows: string[]
  blocked_because: string | null
}

export const requestsQuery = (onlyMine: boolean) =>
  queryOptions({
    queryKey: ['requests', { onlyMine }],
    queryFn: () => api<AccessRequestList>(`/access/requests?mine=${onlyMine}`),
  })

export const requestableRolesQuery = queryOptions({
  queryKey: ['requests', 'roles'],
  queryFn: () => api<RequestableRole[]>('/access/requests/roles'),
})

/** A decision can change the lists here, the count on Home and what a user may do. */
function useRequestChange<Input, Output>(change: (input: Input) => Promise<Output>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: change,
    // Also after a refusal, because someone else may have decided first.
    onSettled: () =>
      Promise.all(['requests', 'access', 'home'].map((key) => queryClient.invalidateQueries({ queryKey: [key] }))),
  })
}

export const useNewRequest = () =>
  useRequestChange((form: { role_id: string; reason: string }) =>
    api<AccessRequestList>('/access/requests', { method: 'POST', json: form }),
  )

export type Decision = { action: 'start' } | { action: 'approve' | 'reject'; note: string }

export const useDecide = (id: string) =>
  useRequestChange((decision: Decision) =>
    api<void>(`/access/requests/${id}/${decision.action}`, {
      method: 'POST',
      json: 'note' in decision ? { note: decision.note } : undefined,
    }),
  )
