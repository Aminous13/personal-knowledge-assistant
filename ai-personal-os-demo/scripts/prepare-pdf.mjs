import { cpSync, mkdirSync } from 'node:fs'
// Ship character maps and fonts locally so Chinese PDFs work offline in both shells.
for (const name of ['cmaps', 'standard_fonts', 'wasm']) {
  const target = new URL('../public/assets/pdfjs/' + name, import.meta.url)
  mkdirSync(target, {recursive:true})
  cpSync(new URL('../node_modules/pdfjs-dist/' + name, import.meta.url), target, {recursive:true})
}
