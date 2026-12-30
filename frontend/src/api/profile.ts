import { queryOptions, useMutation, useQueryClient } from '@tanstack/react-query'
import type { HeldPermission, HistoryEvent } from './access'
import { api } from './client'

export interface Profile {
  username: string
  display_name: string
  job_title: string | null
  contact_email: string | null
  roles: { id: string; name: string }[]
  is_shared: boolean
  created_at: string
  last_sign_in_at: string | null
  other_sessions: number
  permissions: HeldPermission[]
}

export interface ActivityPage {
  total: number
  page: number
  page_size: number
  /** Nothing before this was recorded. */
  recorded_since: string | null
  events: HistoryEvent[]
}

export const profileQuery = queryOptions({ queryKey: ['profile'], queryFn: () => api<Profile>('/profile') })

export const activityQuery = (page: number) =>
  queryOptions({
    queryKey: ['profile', 'activity', page],
    queryFn: () => api<ActivityPage>(`/profile/activity?page=${page}`),
  })

export function useProfileChange<Input, Output>(change: (input: Input) => Promise<Output>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: change,
    onSuccess: () =>
      Promise.all(['profile', 'me', 'access'].map((key) => queryClient.invalidateQueries({ queryKey: [key] }))),
  })
}

export const editProfile = (form: { display_name: string; job_title: string; contact_email: string }) =>
  api<Profile>('/profile', { method: 'PATCH', json: form })

export const signOutOthers = () => api<{ ended: number }>('/profile/sign-out-others', { method: 'POST' })
