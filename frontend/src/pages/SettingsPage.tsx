import { Card, PageHeader } from '@/components/ui'
import { ThemeSwitch } from '@/layout/ThemeSwitch'

const planned = ['Organization', 'Team', 'Roles and permissions', 'Access review', 'Company sign-in', 'Notifications']

export function SettingsPage() {
  return (
    <>
      <PageHeader title="Settings" />
      <div className="grid max-w-3xl gap-4">
        <Card>
          <h2 className="mb-3 font-semibold">Appearance</h2>
          <ThemeSwitch />
        </Card>
        <Card id="help">
          <h2 className="mb-2 font-semibold">Help</h2>
          <p className="text-muted">
            Start with Dashboard for the figures, and Data Hub to see how they were cleaned. "Unavailable" means the
            source file doesn't have the columns needed. It never means zero.
            Use CRM to try out enquiries and follow-ups, with test details only.
          </p>
        </Card>
        <Card>
          <h2 className="mb-2 font-semibold">Planned</h2>
          <ul className="divide-y divide-line">
            {planned.map((name) => (
              <li key={name} className="flex justify-between py-2">
                {name} <span className="text-muted">Planned</span>
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </>
  )
}
