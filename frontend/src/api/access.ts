import { queryOptions, useMutation, useQueryClient } from '@tanstack/react-query'
import type { Permission } from './auth'
import { api } from './client'

export interface UserRow {
  id: string
  username: string
  display_name: string
  job_title: string | null
  roles: { id: string; name: string }[]
  is_active: boolean
  is_shared: boolean
  is_sample: boolean
  last_sign_in_at: string | null
}

export interface HistoryEvent {
  id: string
  occurred_at: string
  actor_label: string
  action: string
  target_type: string
  target_label: string
  details: Record<string, unknown> | null
}

export interface HeldPermission {
  key: Permission
  area: string
  label: string
  from_roles: string[]
}

export interface UserDetail extends UserRow {
  created_at: string
  must_change_password: boolean
  permissions: HeldPermission[]
  active_sessions: number
  events: HistoryEvent[]
  contact_email: string | null
  can_see_email: boolean
  business_unit: { id: string; name: string } | null
  /** Whose datasets this user can open. */
  projects: string[]
  /** Why the signed-in user can't change this account, or null when they can. */
  locked_because: string | null
}

export interface TemporaryPassword {
  user_id: string
  username: string
  password: string
  must_change: boolean
}

export interface Role {
  id: string
  name: string
  description: string
  is_system: boolean
  permissions: Permission[]
  users: number
}

export interface PermissionInfo {
  key: Permission
  area: string
  label: string
  /** An account shared by several people can never hold it. */
  administrative: boolean
}

export interface RoleList {
  roles: Role[]
  permissions: PermissionInfo[]
}

export interface RoleForm {
  name: string
  description: string
  permissions: Permission[]
}

export interface RoleEffect {
  people: number
  gained: Partial<Record<Permission, number>>
  lost: Partial<Record<Permission, number>>
}

export const usersQuery = queryOptions({
  queryKey: ['access', 'users'],
  queryFn: () => api<{ users: UserRow[] }>('/access/users'),
})

export const userQuery = (id: string) =>
  queryOptions({ queryKey: ['access', 'users', id], queryFn: () => api<UserDetail>(`/access/users/${id}`) })

export const rolesQuery = queryOptions({
  queryKey: ['access', 'roles'],
  queryFn: () => api<RoleList>('/access/roles'),
})

/** Any change to a user or role can show in both lists. */
export function useAccessChange<Input, Output>(change: (input: Input) => Promise<Output>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: change,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['access'] }),
    // An answer can hold a temporary password, so it isn't kept after the screen that shows it closes.
    gcTime: 0,
  })
}

const send = <T>(method: string, path: string, json?: unknown) => api<T>(`/access${path}`, { method, json })

export const addUser = (form: { display_name: string; username: string; job_title: string; role_ids: string[] }) =>
  send<TemporaryPassword>('POST', '/users', form)

export interface UserEdit {
  display_name: string
  job_title: string
  contact_email: string
  /** Only sent by the administrator's form. */
  business_unit_id?: string
}

export const editUser = (id: string, form: UserEdit) => send<UserDetail>('PATCH', `/users/${id}`, form)

export const setUserRoles = (id: string, role_ids: string[]) =>
  send<UserDetail>('PUT', `/users/${id}/roles`, { role_ids })

export const resetPassword = (id: string) => send<TemporaryPassword>('POST', `/users/${id}/password`)
export const signOutEverywhere = (id: string) => send<{ ended: number }>('POST', `/users/${id}/sign-out`)
export const setActive = (id: string, isActive: boolean) =>
  send<void>('POST', `/users/${id}/${isActive ? 'reactivate' : 'deactivate'}`)

export const addRole = (form: RoleForm) => send<RoleList>('POST', '/roles', form)
export const editRole = (id: string, form: RoleForm) => send<RoleList>('PUT', `/roles/${id}`, form)
export const deleteRole = (id: string) => send<RoleList>('DELETE', `/roles/${id}`)
export const previewRole = (id: string, permissions: Permission[]) =>
  send<RoleEffect>('POST', `/roles/${id}/preview`, { permissions })
