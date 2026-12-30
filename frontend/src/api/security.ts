import { queryOptions, useMutation, useQueryClient } from '@tanstack/react-query'
import type { HistoryEvent } from './access'
import { api } from './client'

interface Changed {
  updated_at: string | null
  updated_by: string | null
}

export interface Limits extends Changed {
  idle_minutes: number
  total_hours: number
}

export interface SsoDraft extends Changed {
  protocol: 'oidc' | 'saml' | null
  issuer: string | null
  client_id: string | null
  email_domain: string | null
  notes: string | null
}

export interface SecuritySettings {
  limits: Limits
  draft: SsoDraft
}

export interface SignInUser {
  id: string
  display_name: string
  username: string
  is_active: boolean
  is_shared: boolean
  is_sample: boolean
  last_sign_in_at: string | null
  active_sessions: number
}

export interface SignInFacts {
  password_sign_in: boolean
  company_sign_in: boolean
  shortest_password: number
  longest_password: number
  failures_allowed: number
  failure_minutes: number
  limits: Limits
  users: SignInUser[]
}

export interface HistoryFilters {
  person: string
  action: string
  first_day: string
  last_day: string
}

export interface HistoryPage {
  total: number
  page: number
  page_size: number
  /** Nothing before this was recorded. */
  recorded_since: string | null
  events: HistoryEvent[]
  people: { id: string; name: string }[]
  actions: string[]
}

export const signInQuery = queryOptions({
  queryKey: ['access', 'sign-in'],
  queryFn: () => api<SignInFacts>('/security/sign-in'),
})

export const securityQuery = queryOptions({
  queryKey: ['security'],
  queryFn: () => api<SecuritySettings>('/security/settings'),
})

export const historyQuery = (filters: HistoryFilters, page: number) => {
  const chosen = Object.entries(filters).filter(([, value]) => value)
  const search = new URLSearchParams([...chosen, ['page', String(page)]])
  return queryOptions({
    queryKey: ['access', 'history', search.toString()],
    queryFn: () => api<HistoryPage>(`/security/history?${search}`),
  })
}

export function useSecurityChange<Input>(change: (input: Input) => Promise<SecuritySettings>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: change,
    onSuccess: () => {
      // The history shows the change too.
      void queryClient.invalidateQueries({ queryKey: ['access'] })
      return queryClient.invalidateQueries({ queryKey: ['security'] })
    },
  })
}

export const saveLimits = (json: { idle_minutes: number; total_hours: number }) =>
  api<SecuritySettings>('/security/limits', { method: 'PUT', json })
export const saveDraft = (json: Record<string, unknown>) =>
  api<SecuritySettings>('/security/sso-draft', { method: 'PUT', json })
