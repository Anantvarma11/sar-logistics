import { useMutation } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import {
  addRole,
  editRole,
  previewRole,
  useAccessChange,
  type PermissionInfo,
  type Role,
  type RoleEffect,
  type RoleForm,
  type RoleList,
} from '@/api/access'
import type { Permission } from '@/api/auth'
import { Drawer } from '@/components/Drawer'
import { Field, fieldProblems, FormError, inputLook, TextField, useLeaveWarning } from '@/components/form'
import { Button, Card, Tag } from '@/components/ui'
import { plural } from '@/lib/format'

export function byArea(permissions: PermissionInfo[]): [string, PermissionInfo[]][] {
  const areas = new Map<string, PermissionInfo[]>()
  for (const permission of permissions) areas.set(permission.area, [...(areas.get(permission.area) ?? []), permission])
  return [...areas]
}

/** Creates a role, or edits one. An edit shows who gains or loses what before it is saved. */
export function RoleDrawer({ list, role, onClose }: { list: RoleList; role?: Role; onClose: () => void }) {
  const [name, setName] = useState(role?.name ?? '')
  const [description, setDescription] = useState(role?.description ?? '')
  const [chosen, setChosen] = useState<Permission[]>(role?.permissions ?? [])
  const [hasChanges, setChanges] = useState(false)
  const [problem, setProblem] = useState('')
  const preview = useMutation({ mutationFn: (permissions: Permission[]) => previewRole(role!.id, permissions) })
  const save = useAccessChange((form: RoleForm) => (role ? editRole(role.id, form) : addRole(form)))
  const problems = fieldProblems(save.error)
  useLeaveWarning(hasChanges)

  function changed() {
    setChanges(true)
    setProblem('')
    // An effect worked out for other permissions must not stay on screen.
    preview.reset()
    save.reset()
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    if (chosen.length === 0) return setProblem('Choose at least one permission.')
    if (role && !preview.data) return preview.mutate(chosen)
    save.mutate(
      { name, description, permissions: chosen },
      {
        onSuccess: () => {
          setChanges(false)
          onClose()
        },
      },
    )
  }

  const isPending = preview.isPending || save.isPending
  const next = !role ? 'Create role' : preview.data ? 'Save role' : 'Check the effect'
  return (
    <Drawer title={role ? `Edit ${role.name}` : 'Create role'} hasChanges={hasChanges} onClose={onClose}>
      <form onSubmit={submit} onChange={changed} className="space-y-4">
        <TextField
          name="name"
          label="Name"
          problem={problems.name}
          required
          maxLength={80}
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
        <TextField
          name="description"
          label="Description (optional)"
          problem={problems.description}
          maxLength={200}
          value={description}
          onChange={(event) => setDescription(event.target.value)}
        />
        {!role && (
          <Field name="start" label="Start from">
            <select
              id="start"
              defaultValue=""
              onChange={(event) => setChosen(list.roles.find(({ id }) => id === event.target.value)?.permissions ?? [])}
              className={inputLook}
            >
              <option value="">Blank</option>
              {list.roles.map(({ id, name }) => (
                <option key={id} value={id}>
                  {name}
                </option>
              ))}
            </select>
          </Field>
        )}
        <PermissionChoice permissions={list.permissions} chosen={chosen} onChoose={setChosen} />
        {preview.data && <Effect effect={preview.data} permissions={list.permissions} />}
        <FormError error={problem ? new Error(problem) : (preview.error ?? save.error)} />
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>Cancel</Button>
          <Button type="submit" variant="primary" disabled={isPending}>
            {isPending ? 'Working…' : next}
          </Button>
        </div>
      </form>
    </Drawer>
  )
}

interface PermissionChoiceProps {
  permissions: PermissionInfo[]
  chosen: Permission[]
  onChoose: (chosen: Permission[]) => void
}

function PermissionChoice({ permissions, chosen, onChoose }: PermissionChoiceProps) {
  return byArea(permissions).map(([area, group]) => (
    <fieldset key={area}>
      <legend className="mb-1 font-medium">{area}</legend>
      <div className="divide-y divide-line rounded-md border border-line bg-card">
        {group.map(({ key, label, administrative }) => (
          <label key={key} className="flex items-start gap-3 px-3 py-2">
            <input
              type="checkbox"
              checked={chosen.includes(key)}
              onChange={(event) =>
                onChoose(event.target.checked ? [...chosen, key] : chosen.filter((other) => other !== key))
              }
              className="mt-1 accent-(--accent)"
            />
            <span className="flex-1">{label}</span>
            {administrative && <Tag>Not for shared accounts</Tag>}
          </label>
        ))}
      </div>
    </fieldset>
  ))
}

function Effect({ effect, permissions }: { effect: RoleEffect; permissions: PermissionInfo[] }) {
  const lines = (verb: [string, string], counts: RoleEffect['gained']) =>
    permissions
      .filter(({ key }) => counts[key])
      .map(({ key, label }) => (
        <li key={`${verb[0]}-${key}`}>
          {plural(counts[key]!, 'person', 'people')} {verb[counts[key] === 1 ? 0 : 1]}: {label}
        </li>
      ))
  const changes = [...lines(['gains', 'gain'], effect.gained), ...lines(['loses', 'lose'], effect.lost)]
  return (
    <Card role="status" className="border-warn">
      <h3 className="font-semibold">
        {effect.people === 0
          ? 'Nobody holds this role yet'
          : `${plural(effect.people, 'person holds', 'people hold')} this role`}
      </h3>
      {changes.length > 0 ? (
        <ul className="mt-1 list-disc pl-5">{changes}</ul>
      ) : (
        <p className="mt-1">Saving doesn't change what anyone can do.</p>
      )}
    </Card>
  )
}
