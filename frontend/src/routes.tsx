import { Link, type RouteObject } from 'react-router'
import { EmptyState } from '@/components/ui'
import { Needs } from '@/features/auth/Needs'
import { RequireUser } from '@/features/auth/RequireUser'
import { AppLayout } from '@/layout/AppLayout'
import { CrmPage } from '@/pages/CrmPage'
import { DashboardPage } from '@/pages/DashboardPage'
import { DataHubPage } from '@/pages/DataHubPage'
import { HomePage } from '@/pages/HomePage'
import { LoginPage } from '@/pages/LoginPage'
import { SettingsPage } from '@/pages/SettingsPage'
import { UploadPage } from '@/pages/UploadPage'

export const routes: RouteObject[] = [
  { path: '/login', element: <LoginPage /> },
  {
    // Everything else, including unknown addresses, sits behind the guard.
    element: <RequireUser />,
    children: [
      {
        element: <AppLayout />,
        children: [
          { index: true, element: <HomePage /> },
          {
            path: 'data-hub',
            element: (
              <Needs permission="data.view" to="see the Data Hub">
                <DataHubPage />
              </Needs>
            ),
          },
          {
            path: 'data-hub/upload',
            element: (
              <Needs permission="data.upload" to="upload files">
                <UploadPage />
              </Needs>
            ),
          },
          {
            path: 'dashboard',
            element: (
              <Needs permission="dashboard.view" to="see the Dashboard">
                <DashboardPage />
              </Needs>
            ),
          },
          {
            path: 'crm',
            element: (
              <Needs permission="crm.view" to="see enquiries">
                <CrmPage />
              </Needs>
            ),
          },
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
