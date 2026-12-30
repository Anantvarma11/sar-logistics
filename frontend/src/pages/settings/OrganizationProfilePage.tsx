import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { orgProfileQuery, saveOrgProfile, type OrgProfile } from '@/api/org'
import { Facts } from '@/components/Facts'
import { useUnsaved } from '@/components/form'
import { QueryView } from '@/components/QueryView'
import { Button, Card } from '@/components/ui'
import { RecordForm } from '@/features/org/RecordForm'
import { SettingsFrame } from '@/layout/SettingsFrame'
import { formatTime } from '@/lib/format'

const FIELDS = [
  { name: 'display_name', label: 'Display name', required: true, maxLength: 80 },
  { name: 'legal_name', label: 'Legal name', maxLength: 120 },
  { name: 'industry', label: 'Industry', maxLength: 120 },
  { name: 'address', label: 'Address', maxLength: 300, isLong: true },
  { name: 'website', label: 'Website', maxLength: 200 },
  { name: 'contact_email', label: 'Contact email', maxLength: 200 },
  { name: 'contact_phone', label: 'Contact phone', maxLength: 120 },
] as const

export function OrganizationProfilePage() {
  const [isEditing, setEditing] = useState(false)
  return (
    <SettingsFrame
      title="Organization Profile"
      purpose="What people typed in about the organization. It is text only, and nobody has checked it against company records."
      needs={{ permission: 'org.view', to: 'see the organization profile' }}
      manage="org.manage"
      action={
        !isEditing && (
          <Button variant="primary" onClick={() => setEditing(true)}>
            Edit
          </Button>
        )
      }
    >
      <Profile isEditing={isEditing} onDone={() => setEditing(false)} />
    </SettingsFrame>
  )
}

function Profile({ isEditing, onDone }: { isEditing: boolean; onDone: () => void }) {
  const query = useQuery(orgProfileQuery)
  return (
    <QueryView query={query}>
      {(profile) => (
        <Card className="max-w-3xl">
          {isEditing ? <EditProfile profile={profile} onDone={onDone} /> : <Details profile={profile} />}
        </Card>
      )}
    </QueryView>
  )
}

function Details({ profile }: { profile: OrgProfile }) {
  return (
    <>
      <Facts rows={FIELDS.map(({ name, label }) => [label, profile[name] ?? 'Not set'])} />
      {profile.updated_by && (
        <p className="mt-3 text-muted">
          Last changed on {formatTime(profile.updated_at)} by {profile.updated_by}.
        </p>
      )}
    </>
  )
}

function EditProfile({ profile, onDone }: { profile: OrgProfile; onDone: () => void }) {
  return (
    <RecordForm
      fields={FIELDS.map((field) => ({ ...field, value: profile[field.name] }))}
      submitLabel="Save changes"
      save={saveOrgProfile}
      unsaved={useUnsaved()}
      onDone={onDone}
      onCancel={onDone}
    />
  )
}
