import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { signOutEverywhere, useAccessChange } from '@/api/access'
import { meQuery, useCan } from '@/api/auth'
import { signInQuery, type SignInFacts, type SignInUser } from '@/api/security'
import { Confirm } from '@/components/Confirm'
import { Facts } from '@/components/Facts'
import { QueryView } from '@/components/QueryView'
import { Table, Td, Th } from '@/components/table'
import { Button, Card, Tag } from '@/components/ui'
import { UserTags } from '@/features/access/UserTags'
import { limitText } from '@/features/security/limits'
import { SettingsFrame } from '@/layout/SettingsFrame'
import { formatCount, formatTime, plural } from '@/lib/format'

export function CompanySignInPage() {
  return (
    <SettingsFrame
      title="Company Sign-in"
      purpose="How people sign in today, and what is missing to use their company account instead."
      needs={{ permission: 'access.view', to: 'see how people sign in' }}
      manage="users.manage"
    >
      <SignIn />
    </SettingsFrame>
  )
}

function SignIn() {
  const query = useQuery(signInQuery)
  return (
    <QueryView query={query}>
      {(facts) => (
        <div className="space-y-4">
          <Card>
            <h2 className="mb-2 font-semibold">What is true now</h2>
            <Facts rows={factRows(facts)} />
          </Card>
          <WhatIsNeeded />
          <Sessions users={facts.users} />
        </div>
      )}
    </QueryView>
  )
}

function factRows(facts: SignInFacts): [string, string][] {
  return [
    ['Username and password', facts.password_sign_in ? 'On' : 'Off'],
    ['Company sign-in', facts.company_sign_in ? 'On' : 'Not connected'],
    [
      'Passwords',
      `${facts.shortest_password} to ${facts.longest_password} characters, not a very common one, and not the username`,
    ],
    [
      'Wrong passwords',
      `After ${facts.failures_allowed} within ${facts.failure_minutes} minutes, the next try has to wait`,
    ],
    ['Sessions', limitText(facts.limits)],
  ]
}

function WhatIsNeeded() {
  return (
    <Card className="space-y-2">
      <h2 className="font-semibold">What SAR's IT team would need to provide</h2>
      <ul className="list-disc space-y-1 pl-5">
        <li>Which service holds the company accounts, and whether it offers OpenID Connect or SAML.</li>
        <li>An app registration there, with its issuer address and client ID.</li>
        <li>Its secret, given to whoever runs the hosting. It must never be typed into this app.</li>
        <li>The email domain of the company accounts, and who should get which role.</li>
      </ul>
      <p className="text-muted">
        The sign-in code also has to be written and tested. You can keep what you learn as a draft under{' '}
        <Link to="/settings/security/sso?tab=draft" className="text-accent underline">
          SSO & Security
        </Link>
        .
      </p>
    </Card>
  )
}

function Sessions({ users }: { users: SignInUser[] }) {
  const canManage = useCan()('users.manage')
  const { data: me } = useQuery(meQuery)
  const [asking, setAsking] = useState<SignInUser | null>(null)
  const [done, setDone] = useState('')
  const end = useAccessChange((user: SignInUser) => signOutEverywhere(user.id))

  function confirm() {
    if (!asking) return
    end.mutate(asking, {
      onSuccess: ({ ended }) => {
        setDone(`${asking.display_name}: ${plural(ended, 'session')} ended.`)
        setAsking(null)
      },
    })
  }

  return (
    <section aria-label="Who is signed in" className="space-y-3">
      <h2 className="font-semibold">Who is signed in</h2>
      {asking && (
        <Confirm
          title={`Sign out ${asking.display_name} everywhere`}
          effect={`${plural(asking.active_sessions, 'session')} will end at once. They can sign in again with the same password.`}
          error={end.error}
          isPending={end.isPending}
          onCancel={() => setAsking(null)}
          onConfirm={confirm}
        />
      )}
      {done && <p role="status">{done}</p>}
      <Table label="Users and sessions">
        <thead>
          <tr>
            <Th>User</Th>
            <Th>Last sign-in</Th>
            <Th numeric>Active sessions</Th>
            {canManage && <Th>Actions</Th>}
          </tr>
        </thead>
        <tbody>
          {users.map((user) => (
            <tr key={user.id}>
              <Td>
                <span className="font-medium">{user.display_name}</span>{' '}
                <span className="text-muted">{user.username}</span> <UserTags user={user} />
              </Td>
              <Td className="whitespace-nowrap">{user.last_sign_in_at ? formatTime(user.last_sign_in_at) : 'Never'}</Td>
              <Td numeric>{formatCount(user.active_sessions)}</Td>
              {canManage && (
                <Td className="whitespace-nowrap">
                  {user.username === me?.username ? (
                    <Tag>You</Tag>
                  ) : (
                    user.active_sessions > 0 && (
                      <Button
                        compact
                        aria-label={`Sign out ${user.display_name}, ${user.username}, everywhere`}
                        onClick={() => {
                          end.reset()
                          setDone('')
                          setAsking(user)
                        }}
                      >
                        Sign out everywhere
                      </Button>
                    )
                  )}
                </Td>
              )}
            </tr>
          ))}
        </tbody>
      </Table>
    </section>
  )
}
