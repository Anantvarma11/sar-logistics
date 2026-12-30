import { useQuery } from '@tanstack/react-query'
import { useCan } from '@/api/auth'
import { securityQuery } from '@/api/security'
import { QueryView } from '@/components/QueryView'
import { Tabs, useTab } from '@/components/Tabs'
import { AuditHistory } from '@/features/security/AuditHistory'
import { LimitsForm } from '@/features/security/LimitsForm'
import { SsoDraftForm } from '@/features/security/SsoDraftForm'
import { SettingsFrame } from '@/layout/SettingsFrame'

const TABS = [
  { key: 'limits', label: 'Session limits' },
  { key: 'draft', label: 'SSO setup draft' },
  { key: 'history', label: 'Audit history' },
] as const

export function SecurityPage() {
  const can = useCan()
  return (
    <SettingsFrame
      title="SSO & Security"
      purpose="How long people stay signed in, notes for a later company sign-in, and what happened in the app."
      needs={can('security.manage') ? undefined : { permission: 'access.view', to: 'see security settings' }}
      manage="security.manage"
    >
      <Security />
    </SettingsFrame>
  )
}

function Security() {
  const can = useCan()
  const tabs = TABS.filter(({ key }) => key !== 'history' || can('access.view'))
  const current = useTab(tabs)
  const query = useQuery(securityQuery)
  return (
    <>
      <Tabs label="Security sections" tabs={tabs} current={current} />
      {current === 'history' ? (
        <AuditHistory />
      ) : (
        <QueryView query={query}>
          {({ limits, draft }) =>
            current === 'limits' ? <LimitsForm limits={limits} /> : <SsoDraftForm draft={draft} />
          }
        </QueryView>
      )}
    </>
  )
}
