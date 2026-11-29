import { describe, expect, it } from 'vitest'
import { extractPdf } from '../src/pdfImport'

// Small real PDF streams exercise PDF.js parsing, not a mocked extraction result.
function documentFile(pages: string[]) {
  const objects = [
    '<< /Type /Catalog /Pages 2 0 R >>',
    `<< /Type /Pages /Kids [${pages.map((_,i)=>`${4+i*2} 0 R`).join(' ')}] /Count ${pages.length} >>`,
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
  ]
  for (let i=0;i<pages.length;i++) {
    objects.push(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents ${5+i*2} 0 R >>`)
    const content=`BT /F1 12 Tf 40 700 Td (${pages[i]}) Tj ET`
    objects.push(`<< /Length ${content.length} >>\nstream\n${content}\nendstream`)
  }
  let raw='%PDF-1.4\n', offsets=[0]
  objects.forEach((object,index)=>{offsets.push(raw.length);raw+=`${index+1} 0 obj\n${object}\nendobj\n`})
  const start=raw.length
  raw+=`xref\n0 ${objects.length+1}\n0000000000 65535 f \n`+offsets.slice(1).map(offset=>`${String(offset).padStart(10,'0')} 00000 n \n`).join('')
  raw+=`trailer\n<< /Size ${objects.length+1} /Root 1 0 R >>\nstartxref\n${start}\n%%EOF\n`
  return new Blob([raw], {type:'application/pdf'})
}

describe('local PDF extraction',()=>{
  it('extracts every real page, preserving an empty page between text pages',async()=>{
    const result=await extractPdf(documentFile(['Calibration uses reference weights.','','Check power before experiments.']))
    expect(result.pages).toEqual(['Calibration uses reference weights.','','Check power before experiments.'])
    expect(result.emptyPages).toEqual([2])
    expect(result.body).toContain('Check power')
  })
  it('rejects an image-only/empty document rather than saving an empty knowledge source',async()=>{
    await expect(extractPdf(documentFile(['']))).rejects.toThrow('PDF_NO_TEXT')
  })
  it('rejects documents exceeding the page limit before extracting all pages',async()=>{
    await expect(extractPdf(documentFile(Array.from({length:301},()=>'')))).rejects.toThrow('PDF_TOO_MANY_PAGES')
  })
  it('rejects corrupt files and oversized imports and honours cancellation',async()=>{
    await expect(extractPdf(new Blob(['not a PDF']))).rejects.toThrow('PDF_INVALID')
    await expect(extractPdf({size:21*1024*1024,arrayBuffer:async()=>new ArrayBuffer(0)})).rejects.toThrow('PDF_TOO_LARGE')
    const control=new AbortController();control.abort()
    await expect(extractPdf(documentFile(['text']),{signal:control.signal})).rejects.toThrow('IMPORT_CANCELLED')
  })
})
