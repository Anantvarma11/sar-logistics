import { useQuery } from '@tanstack/react-query'
import { saveTeam, teamsQuery, unitsQuery, type Team } from '@/api/org'
import type { Unsaved } from '@/components/form'
import { QueryView } from '@/components/QueryView'
import { RecordForm } from './RecordForm'

/** What the team already has stays in the list, even when it was deactivated since. */
function withCurrent(options: { id: string; name: string }[], current: { id: string; name: string } | null) {
  return !current || options.some(({ id }) => id === current.id) ? options : [...options, current]
}

export function TeamForm({ team, unsaved, onDone }: { team?: Team; unsaved: Unsaved; onDone: () => void }) {
  const units = useQuery(unitsQuery)
  const teams = useQuery(teamsQuery)
  const owner = team?.owner ? { id: team.owner.id, name: team.owner.display_name } : null
  return (
    <QueryView query={units}>
      {(units) => (
        <QueryView query={teams}>
          {({ owners }) => (
            <RecordForm
              fields={[
                { name: 'name', label: 'Name', value: team?.name ?? null, required: true, maxLength: 80 },
                {
                  name: 'description',
                  label: 'Description',
                  value: team?.description ?? null,
                  maxLength: 300,
                  isLong: true,
                },
                {
                  name: 'business_unit_id',
                  label: 'Business unit',
                  value: team?.unit?.id ?? null,
                  options: withCurrent(
                    units.filter((unit) => unit.is_active),
                    team?.unit ?? null,
                  ),
                },
                {
                  name: 'owner_user_id',
                  label: 'Owner',
                  value: owner?.id ?? null,
                  options: withCurrent(
                    owners.map((user) => ({ id: user.id, name: `${user.display_name} (${user.username})` })),
                    owner,
                  ),
                },
              ]}
              extra={{ is_active: team?.is_active ?? true }}
              submitLabel={team ? 'Save changes' : 'Add team'}
              save={(form) => saveTeam(team?.id, form)}
              unsaved={unsaved}
              onDone={onDone}
              onCancel={onDone}
            >
              <p className="text-muted">The owner can add and remove members, but not themselves.</p>
            </RecordForm>
          )}
        </QueryView>
      )}
    </QueryView>
  )
}
