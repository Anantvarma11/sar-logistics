import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useSearchParams } from 'react-router'
import { meQuery, useCan } from '@/api/auth'
import { enquiriesQuery, FOLLOW_UPS, STAGES, useAddSamples, type EnquiryList } from '@/api/enquiries'
import { Drawer } from '@/components/Drawer'
import { QueryView } from '@/components/QueryView'
import { Button, EmptyState, PageHeader } from '@/components/ui'
import { EnquiryDrawer } from '@/features/crm/EnquiryDrawer'
import { EnquiryFields } from '@/features/crm/EnquiryFields'
import { EnquiryTable, Pipeline } from '@/features/crm/EnquiryViews'
import { FOLLOW_UP_LABEL } from '@/features/crm/labels'
import { withParams } from '@/features/dataset/useDataset'
import { formatCount, formatDate, plural } from '@/lib/format'

export function CrmPage() {
  const [params, setParams] = useSearchParams()
  const { data: user } = useQuery(meQuery)
  const view = FOLLOW_UPS.find((name) => name === params.get('view'))
  const stage = STAGES.find((name) => name === params.get('stage'))
  const query = useQuery({
    ...enquiriesQuery({ ...(view && { view }), ...(stage && { stage }) }),
    placeholderData: keepPreviousData,
  })
  // Closing the form replaces its address, so that Back doesn't open it again.
  const change = (changes: Record<string, string | null>) =>
    setParams(withParams(params, changes), { replace: changes.new === null })
  return (
    <>
      <PageHeader title="CRM" />
      <p className="mb-4 text-muted">
        Enquiries and their follow-ups.{' '}
        {user?.is_shared
          ? 'Enter test details only: this account is shared, so everyone who uses it sees the same enquiries.'
          : 'You see only the enquiries that you add.'}
      </p>
      <QueryView query={query}>
        {(data) => (
          <div aria-busy={query.isPlaceholderData} className={query.isPlaceholderData ? 'opacity-50' : ''}>
            <Enquiries
              data={data}
              view={view}
              stage={stage}
              asPipeline={params.get('layout') === 'pipeline'}
              isAdding={params.has('new')}
              change={change}
            />
            {params.get('enquiry') && (
              <EnquiryDrawer id={params.get('enquiry')!} today={data.today} onClose={() => change({ enquiry: null })} />
            )}
          </div>
        )}
      </QueryView>
    </>
  )
}

interface EnquiriesProps {
  data: EnquiryList
  view?: string
  stage?: string
  asPipeline: boolean
  isAdding: boolean
  change: (changes: Record<string, string | null>) => void
}

function Enquiries({ data, view, stage, asPipeline, isAdding, change }: EnquiriesProps) {
  const closeForm = () => change({ new: null })
  const [notice, setNotice] = useState('')
  const samples = useAddSamples()
  const { counts, enquiries } = data
  const canEdit = useCan()('crm.edit')
  const addSamples = canEdit && counts.samples === 0 && (
    <Button
      disabled={samples.isPending}
      onClick={() =>
        samples.mutate(undefined, { onSuccess: ({ added }) => setNotice(`${plural(added, 'sample')} added.`) })
      }
    >
      Add sample enquiries
    </Button>
  )
  const open = (id: string) => change({ enquiry: id })

  return (
    <>
      <div role="group" aria-label={`Follow-ups on ${formatDate(data.today)}`} className="mb-4 grid grid-cols-3 gap-3">
        {FOLLOW_UPS.map((name) => (
          <button
            key={name}
            type="button"
            aria-pressed={view === name}
            onClick={() => change({ view: view === name ? null : name, stage: null })}
            className="rounded-lg border border-line bg-card px-3 py-2.5 text-left hover:bg-subtle aria-pressed:border-accent aria-pressed:ring-1 aria-pressed:ring-accent"
          >
            <span className="block text-muted">{FOLLOW_UP_LABEL[name]}</span>
            <span className="text-2xl font-semibold">{formatCount(counts.follow_ups[name])}</span>
          </button>
        ))}
      </div>
      <div className="mb-4 flex flex-wrap items-end gap-3">
        <div role="group" aria-label="Layout" className="inline-flex rounded-md border border-line bg-card p-0.5">
          {[
            { label: 'List', on: !asPipeline, layout: null },
            { label: 'Pipeline', on: asPipeline, layout: 'pipeline' },
          ].map(({ label, on, layout }) => (
            <button
              key={label}
              type="button"
              aria-pressed={on}
              onClick={() => change({ layout })}
              className="rounded px-3 py-1.5 text-muted aria-pressed:bg-subtle aria-pressed:font-medium aria-pressed:text-ink"
            >
              {label}
            </button>
          ))}
        </div>
        <label className="flex items-center gap-2">
          <span className="text-muted">Stage</span>
          <select
            value={stage ?? ''}
            onChange={(event) => change({ stage: event.target.value || null })}
            className="h-9 rounded-md border border-field bg-card px-2"
          >
            <option value="">All ({formatCount(counts.total)})</option>
            {STAGES.map((name) => (
              <option key={name} value={name}>
                {name} ({formatCount(counts.stages[name])})
              </option>
            ))}
          </select>
        </label>
        {(view || stage) && <Button onClick={() => change({ view: null, stage: null })}>Show all</Button>}
        <span className="ml-auto flex flex-wrap gap-2">
          {counts.total > 0 && addSamples}
          {canEdit && (
            <Button variant="primary" onClick={() => change({ new: '1' })}>
              Add enquiry
            </Button>
          )}
        </span>
      </div>
      {samples.isError && (
        <p role="alert" className="mb-4 text-bad">
          {samples.error.message}
        </p>
      )}
      {notice && (
        <p role="status" className="mb-4 rounded-md border border-line bg-subtle px-3 py-2">
          {notice}
        </p>
      )}

      {counts.total === 0 ? (
        <EmptyState title="No enquiries yet">
          <p className="mb-3">Add your own, or start with fictional ones that carry a "Sample" label.</p>
          {addSamples}
        </EmptyState>
      ) : enquiries.length === 0 ? (
        <EmptyState title="No enquiries match" />
      ) : asPipeline ? (
        <Pipeline enquiries={enquiries} onOpen={open} />
      ) : (
        <EnquiryTable enquiries={enquiries} onOpen={open} />
      )}
      {counts.total > 0 && (
        <p className="mt-3 text-muted">
          Today is {formatDate(data.today)} in India. Won and lost enquiries need no follow-up.
        </p>
      )}

      {isAdding && canEdit && (
        <Drawer title="Add enquiry" subtitle="It starts in the New stage" onClose={closeForm}>
          <EnquiryFields
            today={data.today}
            onCancel={closeForm}
            onSaved={(saved) => {
              closeForm()
              setNotice(`${saved.customer} was added.`)
            }}
          />
        </Drawer>
      )}
    </>
  )
}
