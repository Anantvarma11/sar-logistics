import { queryOptions, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from './client'

export interface OrgProfile {
  display_name: string
  legal_name: string | null
  industry: string | null
  address: string | null
  website: string | null
  contact_email: string | null
  contact_phone: string | null
  updated_at: string
  updated_by: string | null
}

export interface BusinessUnit {
  id: string
  name: string
  code: string | null
  description: string | null
  is_active: boolean
  is_sample: boolean
  teams: number
  users: number
}

export interface Person {
  id: string
  display_name: string
  username: string
  is_active: boolean
  is_sample: boolean
}

export interface Team {
  id: string
  name: string
  description: string | null
  is_active: boolean
  is_sample: boolean
  unit: { id: string; name: string } | null
  owner: Person | null
  members: number
}

export interface TeamDetail extends Team {
  people: Person[]
  /** What its members can open through the team. */
  projects: string[]
  can_change_members: boolean
  is_own_team: boolean
  /** Who can join, and the projects each one would gain. */
  candidates: (Person & { gains: string[] })[]
}

export interface ProjectAccess {
  id: string
  kind: 'user' | 'team'
  name: string
  detail: string
  is_active: boolean
  granted_at: string
}

export interface Project {
  id: string
  name: string
  description: string | null
  is_active: boolean
  can_open: boolean
  dataset_count: number
  /** Only when the signed-in user can open them. */
  datasets: { id: string; file_name: string; created_at: string }[]
  access: ProjectAccess[]
}

export interface ProjectList {
  projects: Project[]
  users: Person[]
  teams: { id: string; name: string }[]
}

export const orgProfileQuery = queryOptions({
  queryKey: ['org', 'profile'],
  queryFn: () => api<OrgProfile>('/org/profile'),
})
export const unitsQuery = queryOptions({ queryKey: ['org', 'units'], queryFn: () => api<BusinessUnit[]>('/org/units') })
export const teamsQuery = queryOptions({
  queryKey: ['org', 'teams'],
  /** `owners` is who can be chosen as owner. */
  queryFn: () => api<{ teams: Team[]; owners: Person[] }>('/org/teams'),
})
export const teamQuery = (id: string) =>
  queryOptions({ queryKey: ['org', 'teams', id], queryFn: () => api<TeamDetail>(`/org/teams/${id}`) })
export const projectsQuery = queryOptions({
  queryKey: ['org', 'projects'],
  queryFn: () => api<ProjectList>('/projects'),
})

/** A change here can decide which datasets anyone sees, so everything is loaded again. */
export function useOrgChange<Input, Output>(change: (input: Input) => Promise<Output>) {
  const queryClient = useQueryClient()
  return useMutation({ mutationFn: change, onSuccess: () => queryClient.invalidateQueries() })
}

type Form = Record<string, string | boolean | null>

export const saveOrgProfile = (json: Form) => api<OrgProfile>('/org/profile', { method: 'PUT', json })

/** Adds when there is no ID, and changes otherwise. */
const save = (path: string, id: string | undefined, json: Form) =>
  api<unknown>(id ? `${path}/${id}` : path, { method: id ? 'PUT' : 'POST', json })
export const saveUnit = (id: string | undefined, json: Form) => save('/org/units', id, json)
export const saveTeam = (id: string | undefined, json: Form) => save('/org/teams', id, json)
export const saveProject = (id: string | undefined, json: Form) => save('/projects', id, json)

export const addMember = (teamId: string, user_id: string) =>
  api<TeamDetail>(`/org/teams/${teamId}/members`, { method: 'POST', json: { user_id } })
export const removeMember = (teamId: string, userId: string) =>
  api<TeamDetail>(`/org/teams/${teamId}/members/${userId}`, { method: 'DELETE' })

export const giveProjectAccess = (projectId: string, json: { user_id: string } | { team_id: string }) =>
  api<ProjectList>(`/projects/${projectId}/access`, { method: 'POST', json })
export const removeProjectAccess = (projectId: string, accessId: string) =>
  api<ProjectList>(`/projects/${projectId}/access/${accessId}`, { method: 'DELETE' })
export const moveDataset = (projectId: string, batchId: string) =>
  api<ProjectList>(`/projects/${projectId}/datasets/${batchId}`, { method: 'PUT' })
