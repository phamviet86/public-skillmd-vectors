// Thin loader on the npm package "yaml" with default options.
import { parse } from 'yaml'
import { answer, splitAndParse } from './naive.mjs'

answer((text) => splitAndParse(text, (source) => parse(source)))
