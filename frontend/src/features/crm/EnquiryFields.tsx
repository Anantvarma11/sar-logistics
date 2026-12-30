import { useQuery } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { meQuery } from '@/api/auth'
import { useSaveEnquiry, type Enquiry, type EnquiryDetail, type EnquiryForm } from '@/api/enquiries'
import { Field, fieldProblems, FormError, inputLook, TextField } from '@/components/form'
import { Button } from '@/components/ui'

interface EnquiryFieldsProps {
  /** Today in India, from the server. */
  today: string
  enquiry?: Enquiry
  onSaved: (saved: EnquiryDetail) => void
  onCancel: () => void
}

/** The browser checks for blanks first. The server checks everything again and has the last word. */
export function EnquiryFields({ today, enquiry, onSaved, onCancel }: EnquiryFieldsProps) {
  const [date, setDate] = useState(enquiry?.follow_up_date ?? '')
  const { data: user } = useQuery(meQuery)
  const save = useSaveEnquiry(enquiry?.id)
  const problems = fieldProblems(save.error)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = Object.fromEntries(new FormData(event.currentTarget)) as unknown as EnquiryForm
    save.mutate(form, { onSuccess: onSaved })
  }

  const text = (name: keyof EnquiryForm, label: string, more: Record<string, unknown> = {}) => (
    <TextField
      name={name}
      label={label}
      problem={problems[name]}
      required
      maxLength={120}
      defaultValue={enquiry?.[name]}
      {...more}
    />
  )
  const choice = (name: 'mode' | 'volume_unit', label: string, options: string[]) => (
    <Field name={name} label={label} problem={problems[name]}>
      <select id={name} name={name} required defaultValue={enquiry?.[name] ?? ''} className={inputLook}>
        <option value="" disabled>
          Choose
        </option>
        {options.map((option) => (
          <option key={option}>{option}</option>
        ))}
      </select>
    </Field>
  )

  return (
    <form onSubmit={submit} className="space-y-4">
      <p className="rounded-md border border-line bg-subtle px-3 py-2">
        {user?.is_shared
          ? 'Enter test details only. This account is shared, so everyone who uses it can read this.'
          : 'Only you can read this enquiry.'}
      </p>
      <div className="grid gap-4 sm:grid-cols-2">
        {text('customer', 'Customer')}
        {text('contact', 'Contact (name, email or phone)')}
        {text('origin', 'Origin')}
        {text('destination', 'Destination')}
        {choice('mode', 'Mode', ['Air', 'Sea'])}
        {text('owner_name', 'Owner')}
        {text('expected_volume', 'Expected volume', {
          type: 'number',
          min: '0.01',
          step: '0.01',
          max: '9999999999.99',
          maxLength: undefined,
        })}
        {choice('volume_unit', 'Unit', ['kg', 'tonnes', 'CBM', 'containers'])}
        <Field name="follow_up_date" label="Follow-up date" problem={problems.follow_up_date}>
          <input
            id="follow_up_date"
            name="follow_up_date"
            type="date"
            required
            max="9999-12-31"
            value={date}
            onChange={(event) => setDate(event.target.value)}
            className={inputLook}
          />
        </Field>
      </div>
      {date && date < today && (
        <p role="status" className="font-medium text-warn">
          This date is in the past, so the enquiry will be listed as overdue.
        </p>
      )}
      <FormError error={save.error} />
      <div className="flex justify-end gap-2">
        <Button onClick={onCancel}>Cancel</Button>
        <Button type="submit" variant="primary" disabled={save.isPending}>
          {save.isPending ? 'Saving…' : enquiry ? 'Save changes' : 'Add enquiry'}
        </Button>
      </div>
    </form>
  )
}
