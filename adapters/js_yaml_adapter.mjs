// Thin loader on js-yaml with default options.
import { load } from 'js-yaml'
import { answer, splitAndParse } from './naive.mjs'

answer((text) => splitAndParse(text, (source) => load(source)))
