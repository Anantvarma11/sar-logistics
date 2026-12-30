import { Link, type RouteObject } from 'react-router'
import { EmptyState } from '@/components/ui'
import { RequireUser } from '@/features/auth/RequireUser'
import { AppLayout } from '@/layout/AppLayout'
import { LoginPage } from '@/pages/LoginPage'
import { PlaceholderPage } from '@/pages/PlaceholderPage'
import { SettingsPage } from '@/pages/SettingsPage'

export const routes: RouteObject[] = [
  { path: '/login', element: <LoginPage /> },
  {
    // Everything else, including unknown addresses, sits behind the guard.
    element: <RequireUser />,
    children: [
      {
        element: <AppLayout />,
        children: [
          { index: true, element: <PlaceholderPage title="Home" /> },
          { path: 'data-hub', element: <PlaceholderPage title="Data Hub" /> },
          { path: 'dashboard', element: <PlaceholderPage title="Dashboard" /> },
          { path: 'crm', element: <PlaceholderPage title="CRM" /> },
          { path: 'settings', element: <SettingsPage /> },
          {
            path: '*',
            element: (
              <EmptyState title="Page not found">
                <Link to="/" className="text-accent underline">
                  Go to Home
                </Link>
              </EmptyState>
            ),
          },
        ],
      },
    ],
  },
]
