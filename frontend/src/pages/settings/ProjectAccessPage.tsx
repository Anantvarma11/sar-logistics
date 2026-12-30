import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useCan } from '@/api/auth'
import { projectsQuery, saveProject, type Project } from '@/api/org'
import { Drawer } from '@/components/Drawer'
import { useUnsaved } from '@/components/form'
import { QueryView } from '@/components/QueryView'
import { Button, Card } from '@/components/ui'
import { ProjectCard } from '@/features/org/ProjectCard'
import { RecordForm } from '@/features/org/RecordForm'
import { SettingsFrame } from '@/layout/SettingsFrame'

export function ProjectAccessPage() {
  const [form, setForm] = useState<{ project?: Project } | null>(null)
  const can = useCan()
  return (
    <SettingsFrame
      title="Project Access"
      purpose="Who can open which datasets."
      needs={can('projects.manage') ? undefined : { permission: 'access.view', to: 'see project access' }}
      manage="projects.manage"
      action={
        <Button variant="primary" onClick={() => setForm({})}>
          Add project
        </Button>
      }
    >
      <Projects onEdit={(project) => setForm({ project })} />
      {form && <ProjectDrawer project={form.project} onClose={() => setForm(null)} />}
    </SettingsFrame>
  )
}

function Projects({ onEdit }: { onEdit: (project: Project) => void }) {
  const query = useQuery(projectsQuery)
  return (
    <div className="space-y-4">
      <Card>
        <p>
          A project is a named group of datasets. A user can open its datasets when they, or a team they belong to, have
          access here. This is needed as well as a role that allows the Dashboard or the Data Hub. A file that someone
          uploads stays private to that account and never joins a project.
        </p>
      </Card>
      <QueryView query={query}>
        {(list) =>
          list.projects.map((project) => (
            <ProjectCard key={project.id} project={project} list={list} onEdit={() => onEdit(project)} />
          ))
        }
      </QueryView>
    </div>
  )
}

function ProjectDrawer({ project, onClose }: { project?: Project; onClose: () => void }) {
  const unsaved = useUnsaved()
  return (
    <Drawer title={project ? `Edit ${project.name}` : 'Add project'} unsaved={unsaved} onClose={onClose}>
      <RecordForm
        fields={[
          { name: 'name', label: 'Name', value: project?.name ?? null, required: true, maxLength: 80 },
          {
            name: 'description',
            label: 'Description',
            value: project?.description ?? null,
            maxLength: 300,
            isLong: true,
          },
        ]}
        extra={{ is_active: project?.is_active ?? true }}
        submitLabel={project ? 'Save changes' : 'Add project'}
        save={(form) => saveProject(project?.id, form)}
        unsaved={unsaved}
        onDone={onClose}
        onCancel={onClose}
      >
        {!project && (
          <p className="text-muted">It starts empty: no datasets, and nobody can open it. Add both afterwards.</p>
        )}
      </RecordForm>
    </Drawer>
  )
}
