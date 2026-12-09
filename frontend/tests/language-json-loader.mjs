import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

export async function resolve(specifier, context, nextResolve) {
  if (specifier === './en.json' && context.parentURL?.includes('block=en')) {
    return {
      url: 'data:text/javascript,throw new Error("Simulated English chunk failure")',
      shortCircuit: true,
    }
  }
  return nextResolve(specifier, context)
}

export async function load(url, context, nextLoad) {
  if (!url.endsWith('.json')) return nextLoad(url, context)
  const value = JSON.parse(await readFile(fileURLToPath(url), 'utf8'))
  return { format: 'module', shortCircuit: true, source: `export default ${JSON.stringify(value)}` }
}
