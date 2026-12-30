import { Card } from '@/components/ui'
import { SettingsFrame } from '@/layout/SettingsFrame'

export function HelpCenterPage() {
  return (
    <SettingsFrame title="Help Center" purpose="Where to start, and what the words on screen mean.">
      <Card className="max-w-3xl">
        <p>
          Start with Dashboard for the figures, and Data Hub to see how they were cleaned. "Unavailable" means the
          source file doesn't have the columns needed. It never means zero. Use CRM to try out enquiries and follow-ups,
          with test details only.
        </p>
      </Card>
    </SettingsFrame>
  )
}
