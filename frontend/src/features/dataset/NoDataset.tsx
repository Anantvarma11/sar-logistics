import { Link } from 'react-router'
import { useCan } from '@/api/auth'
import { EmptyState } from '@/components/ui'

/** Either no shared dataset was loaded, or this account can't open its project. */
export function NoDataset() {
  const can = useCan()
  return (
    <EmptyState title="No dataset available">
      Your account can't open any project that has a dataset.
      <span className="mt-3 flex justify-center gap-4">
        <Link to="/settings/access/requests?new=1" className="text-accent underline">
          Request access
        </Link>
        {can('data.upload') && (
          <Link to="/data-hub/upload" className="text-accent underline">
            Upload your own file
          </Link>
        )}
      </span>
    </EmptyState>
  )
}
