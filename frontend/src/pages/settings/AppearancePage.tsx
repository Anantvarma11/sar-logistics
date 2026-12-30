import { Choice } from '@/components/Choice'
import { Card } from '@/components/ui'
import { SettingsFrame } from '@/layout/SettingsFrame'
import { ThemeSwitch } from '@/layout/ThemeSwitch'
import { tableSpacing } from '@/lib/theme'

const SPACING = [
  { value: 'comfortable', label: 'Comfortable' },
  { value: 'compact', label: 'Compact' },
] as const

export function AppearancePage() {
  return (
    <SettingsFrame title="Appearance" purpose="How the app looks. These choices are saved on this device only.">
      <Card className="max-w-3xl divide-y divide-line py-0">
        <div className="flex flex-wrap items-center justify-between gap-3 py-4">
          <div>
            <h2 className="font-semibold">Theme</h2>
            <p className="text-muted">System follows this device's own light or dark setting.</p>
          </div>
          <ThemeSwitch />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 py-4">
          <div>
            <h2 className="font-semibold">Table spacing</h2>
            <p className="text-muted">Compact fits more rows on the screen.</p>
          </div>
          <Choice label="Table spacing" value={tableSpacing.useValue()} options={SPACING} onChange={tableSpacing.set} />
        </div>
      </Card>
    </SettingsFrame>
  )
}
