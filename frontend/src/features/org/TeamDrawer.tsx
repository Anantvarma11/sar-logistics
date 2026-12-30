import { useQuery } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useCan } from '@/api/auth'
import { addMember, removeMember, saveTeam, teamQuery, useOrgChange, type Person, type TeamDetail } from '@/api/org'
import { Confirm } from '@/components/Confirm'
import { Drawer } from '@/components/Drawer'
import { Facts } from '@/components/Facts'
import { FormError, SelectField, useUnsaved } from '@/components/form'
import { QueryView } from '@/components/QueryView'
import { Button, Card } from '@/components/ui'
import { ActiveTag } from './ActiveTag'
import { TeamForm } from './TeamForm'

export function TeamDrawer({ id, onClose }: { id: string; onClose: () => void }) {
  const query = useQuery(teamQuery(id))
  const [isEditing, setEditing] = useState(false)
  const unsaved = useUnsaved()
  return (
    <Drawer title={query.data?.name ?? 'Team'} unsaved={unsaved} onClose={onClose}>
      <QueryView query={query}>
        {(team) =>
          isEditing ? (
            <TeamForm team={team} unsaved={unsaved} onDone={() => setEditing(false)} />
          ) : (
            <>
              <Card className="space-y-2">
                <ActiveTag record={team} />
                {team.description && <p className="whitespace-pre-wrap">{team.description}</p>}
                <Facts
                  rows={[
                    ['Business unit', team.unit?.name ?? 'Not set'],
                    ['Owner', team.owner?.display_name ?? 'Not set'],
                    ['Projects it opens', team.projects.join(', ') || 'None'],
                  ]}
                />
              </Card>
              <TeamActions team={team} onEdit={() => setEditing(true)} />
              <Members team={team} />
            </>
          )
        }
      </QueryView>
    </Drawer>
  )
}

function TeamActions({ team, onEdit }: { team: TeamDetail; onEdit: () => void }) {
  const canManage = useCan()('org.manage')
  const [isAsking, setAsking] = useState(false)
  const change = useOrgChange(() =>
    saveTeam(team.id, {
      name: team.name,
      description: team.description,
      business_unit_id: team.unit?.id ?? null,
      owner_user_id: team.owner?.id ?? null,
      is_active: !team.is_active,
    }),
  )
  if (!canManage) return null
  if (isAsking) {
    return (
      <Confirm
        title={team.is_active ? 'Deactivate' : 'Reactivate'}
        effect={
          team.is_active
            ? 'Its members can no longer open projects through this team. The team and its members stay in the list.'
            : 'Its members can open the projects this team has access to again.'
        }
        error={change.error}
        isPending={change.isPending}
        onCancel={() => setAsking(false)}
        onConfirm={() => change.mutate(undefined, { onSuccess: () => setAsking(false) })}
      />
    )
  }
  return (
    <div className="flex gap-2">
      <Button onClick={onEdit}>Edit</Button>
      <Button onClick={() => setAsking(true)}>{team.is_active ? 'Deactivate' : 'Reactivate'}</Button>
    </div>
  )
}

function Members({ team }: { team: TeamDetail }) {
  const [leaving, setLeaving] = useState<Person | null>(null)
  const remove = useOrgChange((userId: string) => removeMember(team.id, userId))
  return (
    <Card className="space-y-3">
      <h3 className="font-semibold">Members ({team.people.length})</h3>
      {team.people.length === 0 && <p className="text-muted">Nobody is in this team yet.</p>}
      <ul aria-label="Members" className="divide-y divide-line">
        {team.people.map((person) => (
          <li key={person.id} className="flex items-center justify-between gap-3 py-1.5">
            <span>
              {person.display_name} <span className="text-muted">{person.username}</span>
              {!person.is_active && <span className="text-muted"> (deactivated)</span>}
            </span>
            {team.can_change_members && (
              <Button compact aria-label={`Remove ${person.display_name}`} onClick={() => setLeaving(person)}>
                Remove
              </Button>
            )}
          </li>
        ))}
      </ul>
      {leaving && (
        <Confirm
          title={`Remove ${leaving.display_name}`}
          effect={
            team.projects.length > 0
              ? `They can no longer open ${team.projects.join(', ')} through this team.`
              : 'This team opens no project, so nothing else changes for them.'
          }
          error={remove.error}
          isPending={remove.isPending}
          onCancel={() => {
            remove.reset()
            setLeaving(null)
          }}
          onConfirm={() => remove.mutate(leaving.id, { onSuccess: () => setLeaving(null) })}
        />
      )}
      {team.can_change_members && team.is_active && <AddMember key={team.people.length} team={team} />}
    </Card>
  )
}

function AddMember({ team }: { team: TeamDetail }) {
  const [chosen, setChosen] = useState('')
  const add = useOrgChange((userId: string) => addMember(team.id, userId))
  const person = team.candidates.find(({ id }) => id === chosen)

  function submit(event: FormEvent) {
    event.preventDefault()
    if (chosen) add.mutate(chosen)
  }

  return (
    <form onSubmit={submit} className="space-y-3 border-t border-line pt-3">
      <SelectField
        name="member"
        label="Add a member"
        required
        value={chosen}
        onChange={(event) => setChosen(event.target.value)}
      >
        <option value="">Choose</option>
        {team.candidates.map(({ id, display_name, username }) => (
          <option key={id} value={id}>
            {display_name} ({username})
          </option>
        ))}
      </SelectField>
      {person && person.gains.length > 0 && (
        <p role="status" className="font-medium text-warn">
          Joining also lets {person.display_name} open {person.gains.join(', ')}.
        </p>
      )}
      <FormError error={add.error} />
      <Button type="submit" disabled={add.isPending}>
        Add to the team
      </Button>
    </form>
  )
}
