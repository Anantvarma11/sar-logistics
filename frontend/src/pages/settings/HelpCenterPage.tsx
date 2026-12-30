import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useCan } from '@/api/auth'
import { inputLook } from '@/components/form'
import { Card, EmptyState, linkButton, Tag } from '@/components/ui'
import { ACTION } from '@/features/data-hub/labels'
import { GUIDES, type Guide, type Part } from '@/features/help/guides'
import rules from '@/features/help/rules.json'
import { SettingsFrame } from '@/layout/SettingsFrame'

export function HelpCenterPage() {
  const [params] = useSearchParams()
  const [search, setSearch] = useState('')
  const words = search.trim().toLowerCase()
  const found = GUIDES.filter((guide) => fullText(guide).includes(words))
  const guide = GUIDES.find(({ key }) => key === params.get('guide'))
  return (
    <SettingsFrame title="Help Center" purpose="Short guides to this app, in its own words.">
      {guide ? (
        <GuideView guide={guide} />
      ) : (
        <div className="max-w-3xl space-y-3">
          <input
            type="search"
            aria-label="Search the guides"
            placeholder="Search, for example: overdue, R07, password"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            className={inputLook}
          />
          {found.length === 0 ? (
            <EmptyState title="No guide matches">
              Try another word, or{' '}
              <Link to="/settings/support?new=1" className="text-accent underline">
                ask for support
              </Link>
              .
            </EmptyState>
          ) : (
            <ul aria-label="Guides" className="divide-y divide-line rounded-lg border border-line bg-card">
              {found.map(({ key, title, summary }) => (
                <li key={key} className="px-4 py-3">
                  <Link to={{ search: `?guide=${key}` }} className="font-medium text-accent underline">
                    {title}
                  </Link>
                  <span className="block text-muted">{summary}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </SettingsFrame>
  )
}

function fullText(guide: Guide): string {
  const parts = guide.parts.flatMap((part) => [
    part.title,
    ...part.text,
    ...(part.showsRules ? rules.map((rule) => `${rule.code} ${rule.title} ${rule.why}`) : []),
  ])
  return [guide.title, guide.summary, ...parts].join(' ').toLowerCase()
}

function GuideView({ guide }: { guide: Guide }) {
  return (
    <div className="max-w-3xl space-y-3">
      <Link to={{ search: '' }} className="text-accent underline">
        All guides
      </Link>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold">{guide.title}</h2>
        <Link to={guide.page.to} className={linkButton('secondary')}>
          Open {guide.page.label}
        </Link>
      </div>
      {guide.parts.map((part) => (
        <PartView key={part.title} part={part} />
      ))}
    </div>
  )
}

function PartView({ part }: { part: Part }) {
  const can = useCan()
  return (
    <Card>
      <h3 className="mb-2 flex flex-wrap items-center gap-2 font-semibold">
        {part.title}
        {part.needs && !can(part.needs) && <Tag look="border-warn text-warn">Your account can't do this</Tag>}
      </h3>
      <ul className="list-disc space-y-1.5 pl-5">
        {part.text.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
      {part.showsRules && (
        <dl aria-label="Rules" className="mt-3 divide-y divide-line">
          {rules.map(({ code, title, action, why }) => (
            <div key={code} className="py-2">
              <dt className="font-medium">
                {code} {title} <Tag>{ACTION[action as keyof typeof ACTION]}</Tag>
              </dt>
              <dd className="text-muted">{why}</dd>
            </div>
          ))}
        </dl>
      )}
    </Card>
  )
}
