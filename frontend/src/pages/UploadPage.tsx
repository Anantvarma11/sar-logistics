import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { previewFile, processFile, type DateBasis, type Preview } from '@/api/batches'
import { ApiError } from '@/api/client'
import { Button, Card, ErrorMessage, Loading, PageHeader } from '@/components/ui'
import { Table, Td, Th } from '@/components/table'
import { formatCount } from '@/lib/format'

const field = 'h-9 w-full rounded-md border border-field bg-card px-2.5'

export function UploadPage() {
  const [file, setFile] = useState<File | null>(null)
  const preview = useMutation({ mutationFn: previewFile })

  return (
    <>
      <PageHeader title="Upload a file">
        <Link to="/data-hub" className="text-accent underline">
          Back to Data Hub
        </Link>
      </PageHeader>
      <div className="space-y-4">
        <Card>
          <h2 className="font-semibold">1. Choose a file</h2>
          <p className="mb-3 text-muted">
            Excel (.xlsx) or CSV, up to 2 MB and 5,000 rows. Your upload is separate and never replaces the SAR dataset.
          </p>
          <label htmlFor="file" className="sr-only">
            File
          </label>
          <input
            id="file"
            type="file"
            accept=".xlsx,.csv"
            className="max-w-full rounded-md border border-field p-2 file:mr-3 file:rounded file:border-0 file:bg-subtle file:px-3 file:py-1.5 file:text-ink"
            onChange={(event) => {
              const chosen = event.target.files?.[0]
              if (!chosen) return
              setFile(chosen)
              preview.mutate({ file: chosen })
            }}
          />
        </Card>
        {preview.isPending && <Loading label="Reading the file" />}
        {preview.isError && <ErrorMessage message={preview.error.message} />}
        {preview.data && file && !preview.isPending && (
          // The key starts the form again when another file or sheet is read.
          <MappingForm
            key={preview.submittedAt}
            file={file}
            preview={preview.data}
            onSheet={(sheet) => preview.mutate({ file, sheet })}
          />
        )}
      </div>
    </>
  )
}

interface MappingFormProps {
  file: File
  preview: Preview
  onSheet: (sheet: string) => void
}

function MappingForm({ file, preview, onSheet }: MappingFormProps) {
  const [mapping, setMapping] = useState(preview.suggested_mapping)
  const [dateBasis, setDateBasis] = useState<DateBasis | null>(preview.suggested_date_basis)
  const [amountsAreInr, setAmountsAreInr] = useState(false)
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const process = useMutation({
    mutationFn: processFile,
    onSuccess: async ({ batch, reused }) => {
      await Promise.all(['batches', 'home'].map((key) => queryClient.invalidateQueries({ queryKey: [key] })))
      const notice = reused
        ? 'This file was already processed with the same choices, so the earlier result is shown.'
        : 'Your file was processed.'
      void navigate(`/data-hub?batch=${batch.id}`, { state: { notice } })
    },
  })

  const problem = process.error instanceof ApiError ? process.error : null
  const problemFields = [problem?.details.fields, problem?.details.field].flat()
  // The server decides whether a currency is named. The question also appears if it asks for it.
  const askCurrency = !preview.currency_is_named || problem?.code === 'currency_unconfirmed' || amountsAreInr
  const used = new Set(Object.values(mapping))
  const unused = preview.headings.filter((heading) => !used.has(heading))

  function choose(name: string, heading: string) {
    const { [name]: _, ...rest } = mapping
    setMapping(heading ? { ...rest, [name]: heading } : rest)
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    process.mutate({ file, sheet: preview.sheet, mapping, dateBasis, amountsAreInr })
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <Card>
        <h2 className="font-semibold">2. Check the columns</h2>
        <p className="mb-4 text-muted">
          {formatCount(preview.rows_found)} rows found.{' '}
          {preview.uses_last_confirmed_mapping
            ? 'These are the choices you confirmed last time for a file with the same columns.'
            : 'These matches are suggestions. Change any that are wrong.'}
        </p>
        {preview.sheets.length > 1 && (
          <label className="mb-4 block max-w-xs">
            <span className="mb-1 block font-medium">Sheet</span>
            <select className={field} value={preview.sheet ?? ''} onChange={(e) => onSheet(e.target.value)}>
              {preview.sheets.map((sheet) => (
                <option key={sheet}>{sheet}</option>
              ))}
            </select>
          </label>
        )}
        <div className="grid gap-x-5 gap-y-3 sm:grid-cols-2 xl:grid-cols-4">
          {preview.fields.map(({ name, label, required }) => (
            <div key={name}>
              <label htmlFor={`field-${name}`} className="mb-1 block font-medium">
                {label} {required && <span className="font-normal text-muted">(required)</span>}
              </label>
              <select
                id={`field-${name}`}
                className={field}
                value={mapping[name] ?? ''}
                aria-invalid={problemFields.includes(name)}
                onChange={(e) => choose(name, e.target.value)}
              >
                <option value="">Not in this file</option>
                {preview.headings.map((heading) => (
                  <option key={heading}>{heading}</option>
                ))}
              </select>
              {problemFields.includes(name) && <span className="font-medium text-bad">Check this field</span>}
            </div>
          ))}
        </div>
        <p className="mt-4 text-muted">
          {unused.length ? `Not used, but kept with the raw data: ${unused.join(', ')}.` : 'Every column is used.'}
        </p>
      </Card>
      <Card>
        <h2 className="mb-3 font-semibold">3. Confirm what the file doesn't say</h2>
        <fieldset>
          <legend className="mb-1 font-medium">What is the job date?</legend>
          {(
            [
              ['shipment_date', 'The shipment date'],
              ['booking_date', 'The booking date'],
            ] as const
          ).map(([value, label]) => (
            <label key={value} className="mr-5 inline-flex items-center gap-2">
              <input
                type="radio"
                name="date_basis"
                required
                checked={dateBasis === value}
                onChange={() => setDateBasis(value)}
              />
              {label}
            </label>
          ))}
        </fieldset>
        {askCurrency && (
          <label className="mt-3 flex items-center gap-2">
            <input type="checkbox" checked={amountsAreInr} onChange={(e) => setAmountsAreInr(e.target.checked)} />
            The file doesn't name a currency. I confirm that every amount is in INR.
          </label>
        )}
      </Card>
      {process.isError && <ErrorMessage message={process.error.message} />}
      <Button type="submit" variant="primary" disabled={process.isPending}>
        {process.isPending ? 'Processing…' : 'Process this file'}
      </Button>
      <Card>
        <h2 className="mb-3 font-semibold">First {preview.sample_rows.length} rows, as they are in the file</h2>
        <Table label="First rows of the file">
          <thead>
            <tr>
              <Th numeric>Row</Th>
              {preview.headings.map((heading) => (
                <Th key={heading}>{heading}</Th>
              ))}
            </tr>
          </thead>
          <tbody>
            {preview.sample_rows.map((row) => (
              <tr key={row.row_number}>
                <Td numeric>{row.row_number}</Td>
                {row.values.map((value, index) => (
                  <Td key={index} className="whitespace-nowrap">
                    {value ?? <span className="text-muted italic">Empty</span>}
                  </Td>
                ))}
              </tr>
            ))}
          </tbody>
        </Table>
      </Card>
    </form>
  )
}
