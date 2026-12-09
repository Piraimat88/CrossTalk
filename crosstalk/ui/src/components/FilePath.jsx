import { baseName, dirName } from '../lib/paths'

// A path on one line, cut in the middle: the folders shrink, the file name stays.
// The full path is in the tooltip.
export default function FilePath({ path, className = '' }) {
  const dir = dirName(path)
  const name = baseName(path)
  return (
    <span className={`flex min-w-0 font-mono ${className}`} title={path}>
      {dir && <span className="min-w-[6ch] shrink-[999] truncate">{dir.slice(0, -1)}</span>}
      <span className="min-w-0 truncate">{dir.slice(-1) + name}</span>
    </span>
  )
}
