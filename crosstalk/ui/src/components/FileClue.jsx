import { baseName, decodeName } from '../lib/paths'

// Extra detail for two kinds of detection:
// a hidden message shows what its file name says; a decoy gets a blacked-out block.
export default function FileClue({ methods, file, className = '' }) {
  const message = methods.includes('message_filename')
  const decoy = methods.includes('decoy_access')
  if (!file || (!message && !decoy)) return null

  return (
    <div className={`border border-hairline px-4 py-3 ${className}`}>
      <div className="font-mono text-[13px] [overflow-wrap:anywhere]">{baseName(file)}</div>
      {message && (
        <div className="mt-2 flex items-baseline gap-3">
          <span className="stamp text-muted">Decoded</span>
          <span className="min-w-0 font-mono text-[15px] font-bold [overflow-wrap:anywhere]">
            <span className="marker">{decodeName(file)}</span>
          </span>
        </div>
      )}
      {decoy && (
        // Decoration only: it stands for the decoy's contents and shows none of them.
        <div className="mt-3">
          <div className="text-[11px] font-bold tracking-widest text-muted">CONTENTS REDACTED</div>
          <div aria-hidden="true" className="mt-1.5 space-y-1.5">
            {['w-11/12', 'w-3/4', 'w-5/6', 'w-2/5'].map((width) => (
              <span key={width} className={`block h-2 bg-ink ${width}`} />
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
