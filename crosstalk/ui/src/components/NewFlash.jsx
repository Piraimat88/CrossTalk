// A yellow wash that fades out over a newly arrived row. The row must be `relative`.
export default function NewFlash() {
  return (
    <span aria-hidden="true" className="pointer-events-none absolute inset-0 animate-new-row" />
  )
}
