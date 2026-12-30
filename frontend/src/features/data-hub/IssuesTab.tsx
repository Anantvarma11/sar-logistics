import { Link, useSearchParams } from 'react-router'
import type { IssueGroup, QualityReport } from '@/api/batches'
import { Card } from '@/components/ui'
import { Table, Td, Th } from '@/components/table'
import { withParams } from '@/features/dataset/useDataset'
import { formatCount } from '@/lib/format'
import { ACTION, cleanValue, RuleTag } from './labels'

export function IssuesTab({ report }: { report: QualityReport }) {
  const [params] = useSearchParams()
  const noneFound = report.other_rules.filter((rule) => rule.status === 'none_found')
  const cannotRun = report.other_rules.filter((rule) => rule.status === 'unavailable')
  return (
    <div className="space-y-3">
      {report.issues.map((group) => (
        <Issue key={group.rule_code} group={group} startsOpen={params.get('rule') === group.rule_code} />
      ))}
      <div className="grid gap-3 md:grid-cols-2">
        <Card>
          <h2 className="mb-2 font-semibold">Checked, none found</h2>
          <ul className="space-y-1.5">
            {noneFound.map((rule) => (
              <li key={rule.rule_code}>
                <RuleTag code={rule.rule_code} /> {rule.title}
              </li>
            ))}
            {noneFound.length === 0 && <li className="text-muted">Every rule that ran found something.</li>}
          </ul>
        </Card>
        <Card>
          <h2 className="mb-2 font-semibold">Cannot be checked</h2>
          <ul className="space-y-1.5">
            {cannotRun.map((rule) => (
              <li key={rule.rule_code}>
                <RuleTag code={rule.rule_code} /> {rule.title}
                <span className="block text-muted">
                  Unavailable. The file has no {rule.missing_fields.map((f) => f.label.toLowerCase()).join(' or ')}{' '}
                  column.
                </span>
              </li>
            ))}
            {cannotRun.length === 0 && <li className="text-muted">Every rule could run.</li>}
          </ul>
        </Card>
      </div>
    </div>
  )
}

/** A link to one rule lands on that rule, not at the top of a long list. */
const showOnce = (element: HTMLElement | null) => element?.scrollIntoView({ block: 'nearest' })

function Issue({ group, startsOpen }: { group: IssueGroup; startsOpen: boolean }) {
  const [params] = useSearchParams()
  return (
    <details
      open={startsOpen}
      ref={startsOpen ? showOnce : undefined}
      className="group rounded-lg border border-line bg-card"
    >
      <summary className="flex flex-wrap items-baseline gap-x-3 gap-y-1 p-4">
        <span aria-hidden className="text-muted transition-transform group-open:rotate-90 motion-reduce:transition-none">
          ›
        </span>
        <RuleTag code={group.rule_code} />
        <span className="min-w-40 flex-1 font-medium">{group.title}</span>
        <span className="text-muted">
          {Object.entries(group.actions)
            .map(([action, rows]) => `${ACTION[action as keyof typeof ACTION]}: ${formatCount(rows)}`)
            .join(', ')}
        </span>
        <span className="text-lg font-semibold tabular-nums">{formatCount(group.count)}</span>
      </summary>
      <div className="space-y-3 border-t border-line p-4">
        <p>{group.why}</p>
        <p className="text-muted">
          {group.needs_source_fix ? 'On the list to send to branches.' : 'A question for SAR, not for branches.'}{' '}
          {group.lowers_score ? 'Lowers the quality score.' : 'Does not lower the quality score.'}
        </p>
        <Table label={`Examples of ${group.title}`}>
          <thead>
            <tr>
              <Th numeric>Row</Th>
              <Th>Job</Th>
              <Th>Column</Th>
              <Th>In the file</Th>
              <Th>After cleaning</Th>
              <Th>Reason</Th>
            </tr>
          </thead>
          <tbody>
            {group.examples.map((example, index) => (
              <tr key={index}>
                <Td numeric>{example.row_number ?? 'Whole file'}</Td>
                <Td>{example.job_no ?? (example.row_number ? 'Missing' : 'None')}</Td>
                <Td>{example.field}</Td>
                <Td className="font-medium">{example.raw_value ?? 'Empty'}</Td>
                <Td className="font-medium">{cleanValue(group.rule_code, example)}</Td>
                <Td className="min-w-64 text-muted">{example.reason}</Td>
              </tr>
            ))}
          </tbody>
        </Table>
        {!group.about_whole_file && (
          <Link
            to={withParams(params, { tab: 'records', rule: group.rule_code, row_status: null, page: null })}
            className="inline-block text-accent underline"
          >
            See {group.count === 1 ? 'this row' : `all ${formatCount(group.count)} rows`} in Records
          </Link>
        )}
      </div>
    </details>
  )
}
