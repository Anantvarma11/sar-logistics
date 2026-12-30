import { Link, useSearchParams } from 'react-router'
import type { Bridge, QualityReport } from '@/api/batches'
import { Card } from '@/components/ui'
import { Table, Td, Th } from '@/components/table'
import { withParams } from '@/features/dataset/useDataset'
import { formatChange, formatCount, formatRupees, formatShort, plural } from '@/lib/format'
import { ACTION, RuleTag, STEP } from './labels'
import { LeftOutJobs } from './LeftOutJobs'

export function OverviewTab({ report }: { report: QualityReport }) {
  return (
    <div className="space-y-4">
      <BridgeCard bridge={report.bridge} />
      <LeftOutJobs batch={report.batch} />
      <div className="grid gap-4 lg:grid-cols-2">
        <IssueSummary report={report} />
        <div className="space-y-4">
          <Questions report={report} />
          <MissingColumns report={report} />
        </div>
      </div>
    </div>
  )
}

function BridgeCard({ bridge }: { bridge: Bridge }) {
  const measures = [
    { label: 'Revenue', key: 'revenue_paise' },
    { label: 'Gross profit', key: 'gp_paise' },
  ] as const
  return (
    <Card>
      <h2 className="font-semibold">How cleaning changed the totals</h2>
      {!bridge.has_supplied_gp && (
        <p className="mt-1 text-muted">
          The file has no gross profit column, so its plain total is revenue minus cost.
        </p>
      )}
      <div className="my-3 grid gap-3 md:grid-cols-2">
        {measures.map(({ label, key }) => (
          <dl key={key} className="grid grid-cols-3 gap-3 rounded-md bg-subtle p-3">
            <div>
              <dt className="text-muted">{label} before</dt>
              <dd className="text-lg font-semibold" title={formatRupees(bridge.before[key])}>
                {formatShort(bridge.before[key])}
              </dd>
            </div>
            <div>
              <dt className="text-muted">After</dt>
              <dd className="text-lg font-semibold" title={formatRupees(bridge.after[key])}>
                {formatShort(bridge.after[key])}
              </dd>
            </div>
            <div>
              <dt className="text-muted">Change</dt>
              <dd className="text-lg font-semibold" title={formatChange(bridge.change[key])}>
                {bridge.change[key] > 0 && '+'}
                {formatShort(bridge.change[key])}
              </dd>
            </div>
          </dl>
        ))}
      </div>
      <Table label="Step by step">
        <thead>
          <tr>
            <Th>Step</Th>
            <Th numeric>Rows</Th>
            <Th numeric>Revenue</Th>
            <Th numeric>Gross profit</Th>
          </tr>
        </thead>
        <tbody>
          {bridge.steps.map((step, index) => {
            const isTotal = index === 0 || index === bridge.steps.length - 1
            const format = isTotal ? formatRupees : formatChange
            return (
              <tr key={step.key} className={isTotal ? 'font-semibold' : ''}>
                <Td className="min-w-52">
                  {STEP[step.key]?.label ?? step.key}
                  <span className="block text-xs font-normal text-muted">{STEP[step.key]?.note}</span>
                </Td>
                <Td numeric>{formatCount(step.rows)}</Td>
                <Td numeric>{format(step.revenue_paise)}</Td>
                <Td numeric>{format(step.gp_paise)}</Td>
              </tr>
            )
          })}
        </tbody>
      </Table>
    </Card>
  )
}

function IssueSummary({ report }: { report: QualityReport }) {
  const [params] = useSearchParams()
  return (
    <Card>
      <h2 className="mb-2 font-semibold">Issues by rule</h2>
      {report.issues.length === 0 && <p className="text-muted">No issues were found.</p>}
      <ul className="divide-y divide-line">
        {report.issues.map((group) => (
          <li key={group.rule_code} className="flex items-baseline gap-3 py-2">
            <RuleTag code={group.rule_code} />
            <Link
              to={withParams(params, { tab: 'issues', rule: group.rule_code })}
              className="flex-1 hover:underline"
            >
              {group.title}
            </Link>
            <span className="text-muted">
              {Object.keys(group.actions)
                .map((action) => ACTION[action as keyof typeof ACTION])
                .join(', ')}
            </span>
            <span className="w-10 text-right font-semibold tabular-nums">{formatCount(group.count)}</span>
          </li>
        ))}
      </ul>
    </Card>
  )
}

function Questions({ report }: { report: QualityReport }) {
  return (
    <Card>
      <h2 className="mb-2 font-semibold">Questions for SAR</h2>
      <ul className="space-y-2">
        {report.open_questions.map((item) => (
          <li key={item.question}>
            {item.question}
            {item.count !== null && (
              <span className="text-muted">
                {' '}
                ({item.rule_code ? `${item.rule_code}, ${formatCount(item.count)} found` : plural(item.count, 'job')})
              </span>
            )}
          </li>
        ))}
      </ul>
    </Card>
  )
}

const CURRENCY_SOURCE = {
  column: 'read from the currency column. Only INR is counted.',
  headings: 'INR, named in the column headings.',
  confirmed: 'INR, confirmed by the person who uploaded the file.',
}

function MissingColumns({ report }: { report: QualityReport }) {
  const { unavailable_fields: missing, combined_fields: combined, unmapped_columns: unused } = report.batch
  const notes = [
    ...combined.map((field) => ({ ...field, note: `Combined in ${field.column}` })),
    ...missing.map((field) => ({ ...field, note: 'Unavailable' })),
  ]
  return (
    <Card>
      <h2 className="mb-2 font-semibold">Columns</h2>
      <p className="mb-2">Currency: {CURRENCY_SOURCE[report.batch.currency_source]}</p>
      {notes.length === 0 ? (
        <p>The file has every column this app can use.</p>
      ) : (
        <ul className="divide-y divide-line">
          {notes.map((field) => (
            <li key={field.name} className="flex justify-between py-1.5">
              {field.label} <span className="text-muted">{field.note}</span>
            </li>
          ))}
        </ul>
      )}
      <p className="mt-2 text-muted">
        {unused.length ? `In the file but not used: ${unused.join(', ')}.` : 'Every column in the file is used.'}
      </p>
    </Card>
  )
}
