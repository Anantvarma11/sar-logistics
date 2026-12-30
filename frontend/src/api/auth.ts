import { queryOptions, useQuery } from '@tanstack/react-query'
import { api } from './client'

export type Permission =
  | 'data.view'
  | 'data.upload'
  | 'dashboard.view'
  | 'crm.view'
  | 'crm.edit'
  | 'org.view'
  | 'org.manage'
  | 'access.view'
  | 'users.manage'
  | 'roles.manage'
  | 'projects.manage'
  | 'requests.decide'
  | 'reviews.manage'
  | 'security.manage'
  | 'support.manage'

export interface SignedInUser {
  username: string
  display_name: string
  roles: { id: string; name: string }[]
  permissions: Permission[]
  /** Several people use this account. */
  is_shared: boolean
  must_change_password: boolean
  /** The shared SAR dataset, or null before it is loaded. */
  default_batch_id: string | null
}

export const meQuery = queryOptions({
  queryKey: ['me'],
  queryFn: () => api<SignedInUser>('/auth/me'),
})

/** Whether to show a button or page. This is only for convenience: the API checks every request. */
export function useCan(): (permission: Permission) => boolean {
  const { data: user } = useQuery(meQuery)
  return (permission) => user?.permissions.includes(permission) ?? false
}

export const logIn = (credentials: { username: string; password: string }) =>
  api<SignedInUser>('/auth/login', { method: 'POST', json: credentials })

export const logOut = () => api<void>('/auth/logout', { method: 'POST' })

export const changePassword = (json: { current_password: string; new_password: string }) =>
  api<SignedInUser>('/auth/password', { method: 'POST', json })
