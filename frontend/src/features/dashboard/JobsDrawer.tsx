import { useQuery } from '@tanstack/react-query'
import { X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { shipmentsQuery, type ExceptionKey, type Selection, type Shipment, type ShipmentPage } from '@/api/dashboard'
import { QueryView } from '@/components/QueryView'
import { Pages, Table, Td, Th } from '@/components/table'
import { Button, EmptyState } from '@/components/ui'
import { formatCount, formatDate, formatPercent, formatRupees, formatShort } from '@/lib/format'
import { FILTER_LABEL, valueLabel } from './selection'

export interface Drill {
  title: string
  /** The page's other filters. */
  within: Selection
  clicked?: Selection
  exception?: ExceptionKey
}

const SORTS = [
  ['-revenue_paise', 'Highest revenue'],
  ['-gp_paise', 'Highest GP'],
  ['gp_pct', 'Lowest GP %'],
  ['-job_date', 'Newest'],
  ['job_date', 'Oldest'],
] as const

/** The browser's own dialog keeps the focus inside, closes on Escape and returns the focus. */
export function JobsDrawer({ batchId, drill, onClose }: { batchId: string; drill: Drill; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [sort, setSort] = useState<string>(drill.exception === 'negative_margin' ? 'gp_pct' : '-revenue_paise')
  const [page, setPage] = useState(1)
  const query = useQuery(
    shipmentsQuery(batchId, { ...drill.within, ...drill.clicked }, {
      sort,
      page: String(page),
      ...(drill.exception && { exception: drill.exception }),
    }),
  )
  useEffect(() => dialog.current?.showModal(), [])

  const within = Object.entries(drill.within)
    .map(([name, values]) => {
      const filter = name as keyof typeof FILTER_LABEL
      return `${FILTER_LABEL[filter]}: ${values.map((value) => valueLabel(filter, value)).join(', ')}`
    })
    .join(' · ')

  return (
    <dialog
      ref={dialog}
      aria-labelledby="drawer-title"
      onClose={onClose}
      onClick={(event) => event.target === event.currentTarget && dialog.current?.close()}
      className="m-0 ml-auto h-dvh max-h-none w-full max-w-6xl overflow-y-auto bg-page text-ink shadow-xl backdrop:bg-black/40"
    >
      <div className="min-h-full space-y-4 p-4 lg:p-6">
        <header className="flex items-start justify-between gap-3">
          <div>
            <h2 id="drawer-title" className="text-lg font-semibold">
              {drill.title}
            </h2>
            <p className="text-muted">{within ? `Within ${within}` : 'No other filters'}</p>
          </div>
          <Button aria-label="Close" onClick={() => dialog.current?.close()}>
            <X size={18} aria-hidden />
          </Button>
        </header>
        <QueryView query={query}>
          {(data) => (
            <>
              <Totals totals={data.totals} />
              {data.totals.jobs === 0 ? (
                <EmptyState title="No jobs match" />
              ) : (
                <>
                  <label className="inline-flex items-center gap-2">
                    <span className="text-muted">Sort by</span>
                    <select
                      value={sort}
                      onChange={(event) => {
                        setSort(event.target.value)
                        setPage(1)
                      }}
                      className="h-9 rounded-md border border-field bg-card px-2"
                    >
                      {SORTS.map(([value, label]) => (
                        <option key={value} value={value}>
                          {label}
                        </option>
                      ))}
                    </select>
                  </label>
                  <JobsTable data={data} />
                  <Pages page={data.page} pageSize={data.page_size} total={data.totals.jobs} onChange={setPage} />
                </>
              )}
            </>
          )}
        </QueryView>
      </div>
    </dialog>
  )
}

function Totals({ totals }: { totals: ShipmentPage['totals'] }) {
  const items = [
    { label: 'Jobs', value: formatCount(totals.jobs) },
    { label: 'Revenue', value: formatShort(totals.revenue_paise), exact: formatRupees(totals.revenue_paise) },
    { label: 'Gross profit', value: formatShort(totals.gp_paise), exact: formatRupees(totals.gp_paise) },
    { label: 'GP %', value: formatPercent(totals.gp_pct) },
  ]
  return (
    <dl aria-label="Total of these jobs" className="grid grid-cols-2 gap-3 rounded-lg border border-line bg-card p-3 md:grid-cols-4">
      {items.map(({ label, value, exact }) => (
        <div key={label}>
          <dt className="text-muted">{label}</dt>
          <dd className="text-lg font-semibold">
            {value}
            {exact && <span className="block text-xs font-normal text-muted">{exact}</span>}
          </dd>
        </div>
      ))}
    </dl>
  )
}

const text = (value: string | null, blank: string) => value ?? <span className="text-muted italic">{blank}</span>
const rupees = (value: number | null) => (value === null ? text(null, 'Missing') : formatRupees(value))
const day = (value: string | null, blank: string) => (value ? formatDate(value) : text(null, blank))

/** Columns that only some files have. */
const EXTRA: { field: string; label: string; show: (job: Shipment) => React.ReactNode }[] = [
  { field: 'branch', label: 'Branch', show: (job) => text(job.branch, 'Not given') },
  { field: 'status', label: 'Status', show: (job) => text(job.status, 'Not given') },
  { field: 'invoice_date', label: 'Invoiced', show: (job) => day(job.invoice_date, 'No date') },
  { field: 'payment_date', label: 'Paid', show: (job) => day(job.payment_date, 'No date') },
]

function JobsTable({ data }: { data: ShipmentPage }) {
  const extra = EXTRA.filter(({ field }) => data.available_fields.includes(field))
  return (
    <Table label="Jobs">
      <thead>
        <tr>
          <Th>Job</Th>
          <Th>Date</Th>
          <Th numeric>Revenue</Th>
          <Th numeric>GP</Th>
          <Th numeric>GP %</Th>
          <Th>Zone</Th>
          <Th>Salesperson</Th>
          <Th>Customer</Th>
          {data.available_fields.includes('trade_lane') && <Th>Trade lane</Th>}
          {extra.map(({ field, label }) => (
            <Th key={field}>{label}</Th>
          ))}
        </tr>
      </thead>
      <tbody className="whitespace-nowrap">
        {data.rows.map((job) => (
          <tr key={job.row_number}>
            <Td>{text(job.job_no, `Row ${job.row_number}`)}</Td>
            <Td>{day(job.job_date, 'No date')}</Td>
            <Td numeric>{rupees(job.revenue_paise)}</Td>
            <Td numeric>{rupees(job.gp_paise)}</Td>
            <Td numeric>{formatPercent(job.gp_pct)}</Td>
            <Td>
              {text(job.zone, 'Not given')} <span className="text-xs text-muted">{job.zone_code}</span>
            </Td>
            <Td>{text(job.salesperson, 'Unassigned')}</Td>
            <Td>{text(job.customer, 'Unknown customer')}</Td>
            {data.available_fields.includes('trade_lane') && <Td>{text(job.trade_lane, 'Not given')}</Td>}
            {extra.map(({ field, show }) => (
              <Td key={field}>{show(job)}</Td>
            ))}
          </tr>
        ))}
      </tbody>
    </Table>
  )
}
