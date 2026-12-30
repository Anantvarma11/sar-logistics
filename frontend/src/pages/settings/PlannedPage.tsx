import { EmptyState } from '@/components/ui'
import { SettingsFrame } from '@/layout/SettingsFrame'

export function PlannedPage({ title }: { title: string }) {
  return (
    <SettingsFrame title={title} purpose="Planned">
      <EmptyState title="This page isn't built yet">Nothing is set up or saved here.</EmptyState>
    </SettingsFrame>
  )
}
