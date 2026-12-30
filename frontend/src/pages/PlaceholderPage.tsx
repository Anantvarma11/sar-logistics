import { EmptyState, PageHeader } from '@/components/ui'

export function PlaceholderPage({ title }: { title: string }) {
  return (
    <>
      <PageHeader title={title} />
      <EmptyState title="This page is being built" />
    </>
  )
}
