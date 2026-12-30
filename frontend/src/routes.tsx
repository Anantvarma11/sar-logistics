import { Link, Navigate, type RouteObject } from 'react-router'
import { EmptyState } from '@/components/ui'
import { Needs } from '@/features/auth/Needs'
import { RequireUser } from '@/features/auth/RequireUser'
import { AppLayout } from '@/layout/AppLayout'
import { SettingsLayout } from '@/layout/SettingsLayout'
import { CrmPage } from '@/pages/CrmPage'
import { DashboardPage } from '@/pages/DashboardPage'
import { DataHubPage } from '@/pages/DataHubPage'
import { HomePage } from '@/pages/HomePage'
import { LoginPage } from '@/pages/LoginPage'
import { AccessReviewsPage } from '@/pages/settings/AccessReviewsPage'
import { AppearancePage } from '@/pages/settings/AppearancePage'
import { BusinessUnitsPage } from '@/pages/settings/BusinessUnitsPage'
import { CompanySignInPage } from '@/pages/settings/CompanySignInPage'
import { HelpCenterPage } from '@/pages/settings/HelpCenterPage'
import { NotificationsPage } from '@/pages/settings/NotificationsPage'
import { OrganizationProfilePage } from '@/pages/settings/OrganizationProfilePage'
import { ProjectAccessPage } from '@/pages/settings/ProjectAccessPage'
import { RolesPage } from '@/pages/settings/RolesPage'
import { SecurityPage } from '@/pages/settings/SecurityPage'
import { TeamsPage } from '@/pages/settings/TeamsPage'
import { UsersPage } from '@/pages/settings/UsersPage'
import { ProfilePage } from '@/pages/ProfilePage'
import { AccessRequestsPage } from '@/pages/settings/AccessRequestsPage'
import { SupportPage } from '@/pages/settings/SupportPage'
import { UploadPage } from '@/pages/UploadPage'

const notFound = {
  path: '*',
  element: (
    <EmptyState title="Page not found">
      <Link to="/" className="text-accent underline">
        Go to Home
      </Link>
    </EmptyState>
  ),
}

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
          { path: 'profile', element: <ProfilePage /> },
          {
            path: 'settings',
            element: <SettingsLayout />,
            children: [
              { index: true, element: <Navigate to="/settings/appearance" replace /> },
              { path: 'appearance', element: <AppearancePage /> },
              { path: 'notifications', element: <NotificationsPage /> },
              { path: 'organization/profile', element: <OrganizationProfilePage /> },
              { path: 'organization/business-units', element: <BusinessUnitsPage /> },
              { path: 'organization/teams', element: <TeamsPage /> },
              { path: 'access/users', element: <UsersPage /> },
              { path: 'access/roles', element: <RolesPage /> },
              { path: 'access/requests', element: <AccessRequestsPage /> },
              { path: 'access/projects', element: <ProjectAccessPage /> },
              { path: 'security/reviews', element: <AccessReviewsPage /> },
              { path: 'security/company-sign-in', element: <CompanySignInPage /> },
              { path: 'security/sso', element: <SecurityPage /> },
              { path: 'help', element: <HelpCenterPage /> },
              { path: 'support', element: <SupportPage /> },
              notFound,
            ],
          },
          notFound,
        ],
      },
    ],
  },
]
