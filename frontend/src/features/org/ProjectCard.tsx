import { useState, type FormEvent } from 'react'
import { useCan } from '@/api/auth'
import {
  giveProjectAccess,
  moveDataset,
  removeProjectAccess,
  saveProject,
  useOrgChange,
  type Project,
  type ProjectList,
} from '@/api/org'
import { Confirm } from '@/components/Confirm'
import { FormError, SelectField } from '@/components/form'
import { Table, Td, Th } from '@/components/table'
import { Button, Card, Tag } from '@/components/ui'
import { formatTime, plural } from '@/lib/format'
import { ActiveTag } from './ActiveTag'

interface Question {
  title: string
  effect: string
  run: () => Promise<unknown>
}

interface ProjectCardProps {
  project: Project
  list: ProjectList
  onEdit: () => void
}

export function ProjectCard({ project, list, onEdit }: ProjectCardProps) {
  const canManage = useCan()('projects.manage')
  const [question, setQuestion] = useState<Question | null>(null)
  const change = useOrgChange((run: () => Promise<unknown>) => run())
  const others = list.projects.filter(({ id }) => id !== project.id)

  function ask(question: Question) {
    change.reset()
    setQuestion(question)
  }

  const askActive = () =>
    ask({
      title: `${project.is_active ? 'Deactivate' : 'Reactivate'} ${project.name}`,
      effect: project.is_active
        ? 'Nobody can open its datasets until it is reactivated. That includes you.'
        : 'Everyone listed below can open its datasets again.',
      run: () =>
        saveProject(project.id, {
          name: project.name,
          description: project.description,
          is_active: !project.is_active,
        }),
    })

  return (
    <Card role="region" aria-label={project.name} className="space-y-4">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="flex flex-wrap items-center gap-2 font-semibold">
            {project.name} <ActiveTag record={project} />
          </h2>
          {project.description && <p className="whitespace-pre-wrap text-muted">{project.description}</p>}
          <p className="text-muted">
            {plural(project.dataset_count, 'dataset')}.{' '}
            {project.can_open ? 'You can open this project.' : "You can't open this project."}
          </p>
        </div>
        {canManage && (
          <span className="flex gap-2">
            <Button onClick={onEdit}>Edit</Button>
            <Button onClick={askActive}>{project.is_active ? 'Deactivate' : 'Reactivate'}</Button>
          </span>
        )}
      </header>

      {question && (
        <Confirm
          title={question.title}
          effect={question.effect}
          error={change.error}
          isPending={change.isPending}
          onCancel={() => setQuestion(null)}
          onConfirm={() => change.mutate(question.run, { onSuccess: () => setQuestion(null) })}
        />
      )}

      {project.datasets.length > 0 && (
        <ul aria-label="Datasets" className="divide-y divide-line">
          {project.datasets.map((dataset) => (
            <li key={dataset.id} className="flex flex-wrap items-center justify-between gap-3 py-1.5">
              <span className="break-all">
                {dataset.file_name} <span className="text-muted">loaded {formatTime(dataset.created_at)}</span>
              </span>
              {canManage && others.length > 0 && (
                <select
                  aria-label={`Move ${dataset.file_name}`}
                  value=""
                  onChange={(event) => {
                    const target = others.find(({ id }) => id === event.target.value)!
                    ask({
                      title: `Move this dataset to ${target.name}`,
                      effect: `Only people with access to ${target.name} can open it after that.`,
                      run: () => moveDataset(target.id, dataset.id),
                    })
                  }}
                  className="h-8 rounded-md border border-field bg-card px-2"
                >
                  <option value="">Move to…</option>
                  {others.map(({ id, name }) => (
                    <option key={id} value={id}>
                      {name}
                    </option>
                  ))}
                </select>
              )}
            </li>
          ))}
        </ul>
      )}

      {project.access.length === 0 ? (
        <p className="text-muted">Nobody has access yet.</p>
      ) : (
        <Table label={`Access to ${project.name}`}>
          <thead>
            <tr>
              <Th>Who</Th>
              <Th>Kind</Th>
              <Th>Since</Th>
              {canManage && <Th>Actions</Th>}
            </tr>
          </thead>
          <tbody>
            {project.access.map((access) => (
              <tr key={access.id}>
                <Td>
                  {access.name} <span className="text-muted">{access.detail}</span>{' '}
                  {!access.is_active && <Tag>Deactivated</Tag>}
                </Td>
                <Td>{access.kind === 'user' ? 'User' : 'Team'}</Td>
                <Td className="whitespace-nowrap">{formatTime(access.granted_at)}</Td>
                {canManage && (
                  <Td>
                    <Button
                      compact
                      aria-label={`Remove ${access.name}, ${access.detail}`}
                      onClick={() =>
                        ask({
                          title: `Remove ${access.name}`,
                          effect: `${access.kind === 'user' ? 'They' : 'Its members'} lose this access to ${project.name} at once. Access through another team stays.`,
                          run: () => removeProjectAccess(project.id, access.id),
                        })
                      }
                    >
                      Remove
                    </Button>
                  </Td>
                )}
              </tr>
            ))}
          </tbody>
        </Table>
      )}
      {canManage && <GiveAccess key={project.access.length} project={project} list={list} />}
    </Card>
  )
}

function GiveAccess({ project, list }: { project: Project; list: ProjectList }) {
  const give = useOrgChange((target: { user_id: string } | { team_id: string }) =>
    giveProjectAccess(project.id, target),
  )
  const has = (kind: string, name: string, detail?: string) =>
    project.access.some((a) => a.kind === kind && a.name === name && (!detail || a.detail === detail))

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const [kind, id] = String(new FormData(event.currentTarget).get('who')).split(':') as [string, string]
    give.mutate(kind === 'team' ? { team_id: id } : { user_id: id })
  }

  return (
    <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
      <div className="min-w-60 flex-1">
        <SelectField name="who" id={`who-${project.id}`} label="Give access to" required defaultValue="">
          <option value="">Choose</option>
          <optgroup label="Teams">
            {list.teams
              .filter(({ name }) => !has('team', name))
              .map(({ id, name }) => (
                <option key={id} value={`team:${id}`}>
                  {name}
                </option>
              ))}
          </optgroup>
          <optgroup label="Users">
            {list.users
              .filter(({ display_name, username }) => !has('user', display_name, username))
              .map(({ id, display_name, username }) => (
                <option key={id} value={`user:${id}`}>
                  {display_name} ({username})
                </option>
              ))}
          </optgroup>
        </SelectField>
      </div>
      <Button type="submit" className="min-h-10" disabled={give.isPending}>
        Give access
      </Button>
      <FormError error={give.error} />
    </form>
  )
}
