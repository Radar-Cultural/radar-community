import { readFile } from 'node:fs/promises'
import { extname } from 'node:path'
import { fileURLToPath, URL } from 'node:url'
import { compileScript, parse } from 'vue/compiler-sfc'
import ts from 'typescript'

export async function resolve(specifier, context, nextResolve) {
  if (specifier.startsWith('.') && !extname(new URL(specifier, context.parentURL).pathname)) {
    for (const candidate of [`${specifier}.ts`, `${specifier}/index.ts`]) {
      try {
        return await nextResolve(candidate, context)
      } catch (error) {
        if (error.code !== 'ERR_MODULE_NOT_FOUND' && error.code !== 'ERR_UNSUPPORTED_DIR_IMPORT')
          throw error
      }
    }
  }
  return nextResolve(specifier, context)
}

export async function load(url, context, nextLoad) {
  if (!url.endsWith('.vue') && !url.endsWith('.ts')) return nextLoad(url, context)
  const filename = fileURLToPath(url)
  const source = await readFile(filename, 'utf8')
  const script = url.endsWith('.vue')
    ? compileScript(parse(source, { filename }).descriptor, {
        id: 'schedule-marker-ssr-test',
        inlineTemplate: true,
      }).content
    : source
  const { outputText } = ts.transpileModule(script, {
    fileName: filename,
    compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
  })
  return {
    format: 'module',
    shortCircuit: true,
    source: `import.meta.env ||= {};\n${outputText}`,
  }
}
