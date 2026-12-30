import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useCan } from '@/api/auth'
import { saveUnit, unitsQuery, useOrgChange, type BusinessUnit } from '@/api/org'
import { Drawer } from '@/components/Drawer'
import { FormError, useUnsaved } from '@/components/form'
import { QueryView } from '@/components/QueryView'
import { Table, Td, Th } from '@/components/table'
import { Button, EmptyState } from '@/components/ui'
import { ActiveTag } from '@/features/org/ActiveTag'
import { RecordForm } from '@/features/org/RecordForm'
import { SettingsFrame } from '@/layout/SettingsFrame'
import { formatCount } from '@/lib/format'

export function BusinessUnitsPage() {
  const [form, setForm] = useState<{ unit?: BusinessUnit } | null>(null)
  return (
    <SettingsFrame
      title="Business Units"
      purpose="Parts of the organization that teams and users can belong to. They are labels, and don't change what anyone can open."
      needs={{ permission: 'org.view', to: 'see business units' }}
      manage="org.manage"
      action={
        <Button variant="primary" onClick={() => setForm({})}>
          Add business unit
        </Button>
      }
    >
      <Units onEdit={(unit) => setForm({ unit })} />
      {form && <UnitDrawer unit={form.unit} onClose={() => setForm(null)} />}
    </SettingsFrame>
  )
}

function Units({ onEdit }: { onEdit: (unit: BusinessUnit) => void }) {
  const query = useQuery(unitsQuery)
  const canManage = useCan()('org.manage')
  const change = useOrgChange((unit: BusinessUnit) =>
    saveUnit(unit.id, {
      name: unit.name,
      code: unit.code,
      description: unit.description,
      is_active: !unit.is_active,
    }),
  )
  return (
    <QueryView query={query}>
      {(units) =>
        units.length === 0 ? (
          <EmptyState title="No business units yet">
            The zones in the SAR data are not business units, because SAR hasn't said that they are.
          </EmptyState>
        ) : (
          <div className="space-y-3">
            <FormError error={change.error} />
            <Table label="Business units">
              <thead>
                <tr>
                  <Th>Name</Th>
                  <Th>Code</Th>
                  <Th numeric>Teams</Th>
                  <Th numeric>Users</Th>
                  <Th>Status</Th>
                  {canManage && <Th>Actions</Th>}
                </tr>
              </thead>
              <tbody>
                {units.map((unit) => (
                  <tr key={unit.id}>
                    <Td>
                      <span className="font-medium">{unit.name}</span>
                      {unit.description && <span className="block text-muted">{unit.description}</span>}
                    </Td>
                    <Td>{unit.code ?? 'Not set'}</Td>
                    <Td numeric>{formatCount(unit.teams)}</Td>
                    <Td numeric>{formatCount(unit.users)}</Td>
                    <Td>
                      <ActiveTag record={unit} />
                    </Td>
                    {canManage && (
                      <Td className="whitespace-nowrap">
                        <span className="flex gap-2">
                          <Button compact aria-label={`Edit ${unit.name}`} onClick={() => onEdit(unit)}>
                            Edit
                          </Button>
                          <Button
                            compact
                            aria-label={`${unit.is_active ? 'Deactivate' : 'Reactivate'} ${unit.name}`}
                            disabled={change.isPending}
                            onClick={() => change.mutate(unit)}
                          >
                            {unit.is_active ? 'Deactivate' : 'Reactivate'}
                          </Button>
                        </span>
                      </Td>
                    )}
                  </tr>
                ))}
              </tbody>
            </Table>
            <p className="text-muted">
              A deactivated unit can't be chosen for more teams or users. Those that have it keep it.
            </p>
          </div>
        )
      }
    </QueryView>
  )
}

function UnitDrawer({ unit, onClose }: { unit?: BusinessUnit; onClose: () => void }) {
  const unsaved = useUnsaved()
  return (
    <Drawer title={unit ? `Edit ${unit.name}` : 'Add business unit'} unsaved={unsaved} onClose={onClose}>
      <RecordForm
        fields={[
          { name: 'name', label: 'Name', value: unit?.name ?? null, required: true, maxLength: 80 },
          { name: 'code', label: 'Code', value: unit?.code ?? null, maxLength: 20 },
          {
            name: 'description',
            label: 'Description',
            value: unit?.description ?? null,
            maxLength: 300,
            isLong: true,
          },
        ]}
        extra={{ is_active: unit?.is_active ?? true }}
        submitLabel={unit ? 'Save changes' : 'Add business unit'}
        save={(form) => saveUnit(unit?.id, form)}
        unsaved={unsaved}
        onDone={onClose}
        onCancel={onClose}
      />
    </Drawer>
  )
}
