// Display-only helpers for file paths. The data itself is never changed.

// Paths can use / or \ (Windows).
export const baseName = (path) => path.split(/[\\/]/).pop()

// The folder part, with its trailing separator ('' for a bare file name).
export const dirName = (path) => path.slice(0, path.length - baseName(path).length)

// A title such as "Canary read: C:\a\b\plan.txt" becomes "Canary read: plan.txt".
const FOLDERS = /(^|\s)(?:[A-Za-z]:[\\/]|\\\\|\/)(?:[^\\/:*?"<>|\r\n]*[\\/])*/g
export const shortenPaths = (text) => text.replace(FOLDERS, '$1')

// A message hidden in a file name: no extension, dashes and underscores read as spaces.
export const decodeName = (path) =>
  baseName(path)
    .replace(/\.[^.]+$/, '')
    .replace(/[-_]+/g, ' ')
    .trim()
