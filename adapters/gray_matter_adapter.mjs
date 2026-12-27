// Thin loader on gray-matter with default options. gray-matter finds the
// delimiters itself. It returns empty data both for a file without frontmatter
// and for empty frontmatter; this adapter calls both invalid.
import matter from 'gray-matter'
import { answer, isMapping } from './naive.mjs'

answer((text) => {
  let file
  try {
    file = matter(text)
  } catch (error) {
    return { verdict: 'invalid', reason: 'invalid-yaml', message: String(error.message) }
  }
  if (!isMapping(file.data)) return { verdict: 'invalid', reason: 'not-a-mapping' }
  if (Object.keys(file.data).length === 0) return { verdict: 'invalid', reason: 'no-frontmatter' }
  return { verdict: 'valid', fields: file.data, body: file.content }
})
