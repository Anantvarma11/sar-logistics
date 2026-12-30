import { queryOptions, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from './client'

export type SupportStatus = 'open' | 'in_progress' | 'resolved'
export type SupportCategory = 'data' | 'access' | 'problem' | 'suggestion'

export interface SupportRow {
  id: string
  requester_name: string
  is_mine: boolean
  category: SupportCategory
  subject: string
  status: SupportStatus
  assigned_to: string | null
  created_at: string
  updated_at: string
}

export interface SupportDetail extends SupportRow {
  related_page: string | null
  resolved_at: string | null
  messages: { id: string; author_name: string; body: string; created_at: string }[]
  /** Whether the signed-in user may start and resolve it. */
  can_handle: boolean
}

export interface SupportForm {
  category: string
  subject: string
  description: string
  related_page: string | null
}

export const supportQuery = queryOptions({
  queryKey: ['support'],
  /** `sees_all` is false when these are only the signed-in user's own. */
  queryFn: () => api<{ sees_all: boolean; requests: SupportRow[] }>('/support'),
})

export const supportRequestQuery = (id: string) =>
  queryOptions({
    queryKey: ['support', id],
    queryFn: () => api<SupportDetail>(`/support/${encodeURIComponent(id)}`),
  })

function useSupportChange<Input>(change: (input: Input) => Promise<SupportDetail>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: change,
    // Also after a refusal, because someone else may have changed it first.
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['support'] }),
  })
}

export const useNewSupportRequest = () =>
  useSupportChange((form: SupportForm) => api<SupportDetail>('/support', { method: 'POST', json: form }))

export type SupportAction = { action: 'start' | 'resolve' } | { action: 'messages' | 'reopen'; message: string }

export const useSupportAction = (id: string) =>
  useSupportChange((step: SupportAction) =>
    api<SupportDetail>(`/support/${id}/${step.action}`, {
      method: 'POST',
      json: 'message' in step ? { message: step.message } : undefined,
    }),
  )
