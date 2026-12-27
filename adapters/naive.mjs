// Shared parts of the Node adapters: a thin loader around a YAML parse function.
// It checks no field rules, so run it with --level load. The delimiter code is
// ours, not the YAML library's.
import { readFileSync } from 'node:fs'

// Same pattern as in pyyaml_adapter.py.
const FRONTMATTER = /^---\r?\n(?:([\s\S]*?)\r?\n)??---[ \t]*(?:\r?\n([\s\S]*))?$/

export const isMapping = (v) => v !== null && typeof v === 'object' && !Array.isArray(v)

export function splitAndParse(text, parse) {
  const match = FRONTMATTER.exec(text)
  if (!match) return { verdict: 'invalid', reason: 'no-frontmatter' }
  let data
  try {
    data = parse(match[1] ?? '')
  } catch (error) {
    return { verdict: 'invalid', reason: 'invalid-yaml', message: String(error.message) }
  }
  if (!isMapping(data)) return { verdict: 'invalid', reason: 'not-a-mapping' }
  return { verdict: 'valid', fields: data, body: match[2] ?? '' }
}

// Dates have no JSON form. JSON.stringify would call toJSON first, so look at
// the original value on the holder.
function native(key, value) {
  return this[key] instanceof Date ? { $native: 'date' } : value
}

export function answer(load) {
  const request = JSON.parse(readFileSync(0, 'utf8'))
  // Like readFile(path, 'utf8'), this replaces bad bytes with U+FFFD and keeps a BOM.
  const text = Buffer.from(request.skill_md_base64, 'base64').toString('utf8')
  process.stdout.write(JSON.stringify(load(text), native))
}
