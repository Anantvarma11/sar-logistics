import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useSearchParams } from 'react-router'
import { teamsQuery } from '@/api/org'
import { Drawer } from '@/components/Drawer'
import { useUnsaved } from '@/components/form'
import { QueryView } from '@/components/QueryView'
import { Table, Td, Th } from '@/components/table'
import { Button, EmptyState } from '@/components/ui'
import { ActiveTag } from '@/features/org/ActiveTag'
import { TeamDrawer } from '@/features/org/TeamDrawer'
import { TeamForm } from '@/features/org/TeamForm'
import { SettingsFrame } from '@/layout/SettingsFrame'
import { formatCount } from '@/lib/format'

export function TeamsPage() {
  const [isAdding, setAdding] = useState(false)
  return (
    <SettingsFrame
      title="Teams"
      purpose="Groups of people. A team can be given projects, and then everyone in it can open them."
      needs={{ permission: 'org.view', to: 'see teams' }}
      manage="org.manage"
      action={
        <Button variant="primary" onClick={() => setAdding(true)}>
          Add team
        </Button>
      }
    >
      <Teams />
      {isAdding && <AddTeam onClose={() => setAdding(false)} />}
    </SettingsFrame>
  )
}

function Teams() {
  const query = useQuery(teamsQuery)
  // The open team is in the address, so a link to one works.
  const [params, setParams] = useSearchParams()
  const openId = params.get('team')
  return (
    <>
      <QueryView query={query}>
        {({ teams }) =>
          teams.length === 0 ? (
            <EmptyState title="No teams yet" />
          ) : (
            <Table label="Teams">
              <thead>
                <tr>
                  <Th>Team</Th>
                  <Th>Business unit</Th>
                  <Th>Owner</Th>
                  <Th numeric>Members</Th>
                  <Th>Status</Th>
                </tr>
              </thead>
              <tbody>
                {teams.map((team) => (
                  <tr key={team.id}>
                    <Td>
                      <button
                        type="button"
                        onClick={() => setParams({ team: team.id })}
                        className="text-left font-medium text-accent underline"
                      >
                        {team.name}
                      </button>
                      {team.description && <span className="block text-muted">{team.description}</span>}
                    </Td>
                    <Td>{team.unit?.name ?? 'Not set'}</Td>
                    <Td>{team.owner?.display_name ?? 'Not set'}</Td>
                    <Td numeric>{formatCount(team.members)}</Td>
                    <Td>
                      <ActiveTag record={team} />
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )
        }
      </QueryView>
      {openId && <TeamDrawer id={openId} onClose={() => setParams({}, { replace: true })} />}
    </>
  )
}

function AddTeam({ onClose }: { onClose: () => void }) {
  const unsaved = useUnsaved()
  return (
    <Drawer title="Add team" unsaved={unsaved} onClose={onClose}>
      <TeamForm unsaved={unsaved} onDone={onClose} />
    </Drawer>
  )
}
