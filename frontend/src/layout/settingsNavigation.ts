export interface SettingsLink {
  /** The address after /settings/ */
  to: string
  label: string
  /** Not built yet. The page says so. */
  planned?: boolean
}

export const settingsGroups: { name: string; links: SettingsLink[] }[] = [
  {
    name: 'Personal',
    links: [
      { to: 'appearance', label: 'Appearance' },
      { to: 'notifications', label: 'Notifications', planned: true },
    ],
  },
  {
    name: 'Organization',
    links: [
      { to: 'organization/profile', label: 'Organization Profile', planned: true },
      { to: 'organization/business-units', label: 'Business Units', planned: true },
      { to: 'organization/teams', label: 'Teams', planned: true },
    ],
  },
  {
    name: 'Users & Access',
    links: [
      { to: 'access/users', label: 'Users' },
      { to: 'access/roles', label: 'Roles & Permissions' },
      { to: 'access/requests', label: 'Access Requests', planned: true },
      { to: 'access/projects', label: 'Project Access', planned: true },
    ],
  },
  {
    name: 'Access & Security',
    links: [
      { to: 'security/reviews', label: 'Access Reviews', planned: true },
      { to: 'security/company-sign-in', label: 'Company Sign-in', planned: true },
      { to: 'security/sso', label: 'SSO & Security', planned: true },
    ],
  },
  {
    name: 'Help & Support',
    links: [
      { to: 'help/center', label: 'Help Center' },
      { to: 'help/support', label: 'Support', planned: true },
    ],
  },
]

export const settingsLinks = settingsGroups.flatMap((group) => group.links)
