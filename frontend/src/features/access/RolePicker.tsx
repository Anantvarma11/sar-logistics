import { useQuery } from '@tanstack/react-query'
import { rolesQuery } from '@/api/access'
import { QueryView } from '@/components/QueryView'

/** Checkboxes named "role". The form that holds them reads which ones are ticked. */
export function RolePicker({ held = [] }: { held?: string[] }) {
  const query = useQuery(rolesQuery)
  return (
    <fieldset>
      <legend className="mb-1 font-medium">Roles</legend>
      <QueryView query={query}>
        {({ roles }) => (
          <div className="divide-y divide-line rounded-md border border-line bg-card">
            {roles.map((role) => (
              <label key={role.id} className="flex items-start gap-3 px-3 py-2">
                <input
                  type="checkbox"
                  name="role"
                  value={role.id}
                  defaultChecked={held.includes(role.id)}
                  className="mt-1 accent-(--accent)"
                />
                <span>
                  {role.name}
                  <span className="block text-muted">{role.description}</span>
                </span>
              </label>
            ))}
          </div>
        )}
      </QueryView>
    </fieldset>
  )
}

export const chosenRoles = (form: FormData) => form.getAll('role').map(String)
