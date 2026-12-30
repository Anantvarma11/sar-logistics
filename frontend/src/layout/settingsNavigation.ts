export interface SettingsLink {
  /** The address after /settings/ */
  to: string
  label: string
}

export const settingsGroups: { name: string; links: SettingsLink[] }[] = [
  {
    name: 'Personal',
    links: [
      { to: 'appearance', label: 'Appearance' },
      { to: 'notifications', label: 'Notifications' },
    ],
  },
  {
    name: 'Organization',
    links: [
      { to: 'organization/profile', label: 'Organization Profile' },
      { to: 'organization/business-units', label: 'Business Units' },
      { to: 'organization/teams', label: 'Teams' },
    ],
  },
  {
    name: 'Users & Access',
    links: [
      { to: 'access/users', label: 'Users' },
      { to: 'access/roles', label: 'Roles & Permissions' },
      { to: 'access/requests', label: 'Access Requests' },
      { to: 'access/projects', label: 'Project Access' },
    ],
  },
  {
    name: 'Access & Security',
    links: [
      { to: 'security/reviews', label: 'Access Reviews' },
      { to: 'security/company-sign-in', label: 'Company Sign-in' },
      { to: 'security/sso', label: 'SSO & Security' },
    ],
  },
  {
    name: 'Help & Support',
    links: [
      { to: 'help', label: 'Help Center' },
      { to: 'support', label: 'Support' },
    ],
  },
]
