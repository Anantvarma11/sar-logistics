import { SampleTag, Tag } from '@/components/ui'

export function ActiveTag({ record }: { record: { is_active: boolean; is_sample?: boolean } }) {
  return (
    <span className="inline-flex flex-wrap gap-1.5">
      {record.is_active ? <Tag look="border-good text-good">Active</Tag> : <Tag>Deactivated</Tag>}
      {record.is_sample && <SampleTag />}
    </span>
  )
}
