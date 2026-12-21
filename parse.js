// Local file readers. Never resolve a document-supplied name as a network URL.
const MB = 1024 ** 2
const text = new TextDecoder()
const supported = /\.(pdf|pptx)$/i
const fail = msg => { throw Error(msg) }
export async function digest(bytes) {
  const value = await crypto.subtle.digest('SHA-256', bytes)
  return Array.from(new Uint8Array(value), v => v.toString(16).padStart(2, '0')).join('')
}

function archive(bytes) {
  const data = new DataView(bytes.buffer, bytes.byteOffset, bytes.length)
  const u16 = i => data.getUint16(i, true)
  const u32 = i => data.getUint32(i, true)
  let end = bytes.length - 22
  while (end >= Math.max(0, bytes.length - 65557) && u32(end) !== 0x06054b50) end--
  if (end < 0 || u32(end) !== 0x06054b50 || u16(end+4) || u16(end+6))
    fail('无法识别 ZIP，请重新打包为普通 ZIP。')
  const count = u16(end+10)
  if (count > 4000) fail('压缩包内文件过多，请按章拆分。')
  const entries = new Map()
  let offset = u32(end+16), total = 0, budget = 100*MB
  for (let i = 0; i < count; i++) {
    if (offset+46 > end || u32(offset) !== 0x02014b50) fail('压缩目录损坏。')
    const flags = u16(offset+8), method = u16(offset+10)
    const size = u32(offset+24), packed = u32(offset+20), start = u32(offset+42)
    const len = u16(offset+28), nameBytes = bytes.subarray(offset+46, offset+46+len)
    let name = text.decode(nameBytes).replaceAll('\\','/')
    if (!(flags & 2048) && name.includes('�')) name = new TextDecoder('gb18030').decode(nameBytes)
    offset += 46 + len + u16(offset+30) + u16(offset+32)
    total += size
    if (total > 100*MB || start+30 > end || u32(start) !== 0x04034b50) fail('压缩包损坏或解压后过大。')
    if (name.startsWith('/') || name.split('/').includes('..') || name.includes('\0')) fail('压缩包内文件名无效。')
    if (name.endsWith('/') || name.startsWith('__MACOSX/')) continue
    if (entries.has(name)) fail('压缩包存在同名条目。')
    entries.set(name, async limit => {
      if (flags & 1) fail('请先解密压缩包。')
      const at = start+30+u16(start+26)+u16(start+28)
      if (size > limit || size > budget || at+packed > end) fail('解压后超过限制，请拆分资料。')
      budget -= size
      const block = bytes.subarray(at,at+packed)
      if (method === 0 && size === packed) return block.slice()
      if (method !== 8 || !window.DecompressionStream) fail('请先解压文件，或升级浏览器。')
      const reader = new Blob([block]).stream().pipeThrough(new DecompressionStream('deflate-raw')).getReader()
      const out = new Uint8Array(size)
      let n = 0
      try {
        for (;;) {
          const {done, value} = await reader.read()
          if (done) break
          if (n + value.length > size) fail('解压长度异常。')
          out.set(value,n)
          n += value.length
        }
      } finally { await reader.cancel().catch(() => {}) }
      if (n !== size) fail('压缩包不完整。')
      return out
    })
  }
  return entries
}

async function slides(bytes, add) {
  const zip = archive(bytes)
  const tags = (node, key) => Array.from(node.getElementsByTagNameNS('*',key))
  async function xml(name) {
    const entry = zip.get(name)
    if (!entry) fail('缺少幻灯片内容，请重新另存为 PPTX。')
    const source = text.decode(await entry(6*MB))
    if (/<!DOCTYPE|<!ENTITY/i.test(source)) fail('课件包含不支持的 XML。')
    const doc = new DOMParser().parseFromString(source,'application/xml')
    if (tags(doc,'parsererror').length) fail('幻灯片内容损坏。')
    return doc
  }
  const paths = new Map()
  const rels = await xml('ppt/_rels/presentation.xml.rels')
  for (const rel of tags(rels,'Relationship')) {
    if (!rel.getAttribute('Type')?.endsWith('/slide') || rel.getAttribute('TargetMode') === 'External') continue
    const target = rel.getAttribute('Target').replace(/^\/ppt\//,'').replace(/^\.\//,'')
    paths.set(rel.getAttribute('Id'), 'ppt/' + target)
  }
  const order = tags(await xml('ppt/presentation.xml'),'sldId')
  for (const [i,slide] of order.entries()) {
    const rid = Array.from(slide.attributes).find(v => v.localName === 'id' && v.prefix)
    const page = await xml(paths.get(rid?.value))
    add(i+1, tags(page,'p').map(p => tags(p,'t').map(t => t.textContent).join('')).join('\n'))
  }
}

// Keep all character maps in one local bundle, including when the device is offline.
let maps
class LocalMaps {
  async fetch({kind, filename}) {
    if (kind !== 'cMapUrl') throw Error('字体资源不可用')
    maps ||= fetch('./cmaps.json').then(r => r.json())
    const data = (await maps)[filename]
    if (typeof data !== 'string') throw Error('缺少字符映射表')
    return Uint8Array.from(atob(data), c => c.charCodeAt(0))
  }
}

async function pdf(bytes, add) {
  const lib = await import('./pdf.mjs')
  lib.GlobalWorkerOptions.workerSrc = new URL('./pdf.worker.mjs',import.meta.url).href
  const task = lib.getDocument({data:bytes, useWorkerFetch:false, BinaryDataFactory:LocalMaps,
    cMapUrl:'./', cMapPacked:true, useWasm:false, isEvalSupported:false, disableFontFace:true,
    enableXfa:false, useSystemFonts:false})
  try {
    const doc = await task.promise
    if (doc.numPages > 600) fail('最多 600 页，请分章导入。')
    for (let n=1; n<=doc.numPages; n++) {
      const p = await doc.getPage(n)
      const {items} = await p.getTextContent()
      let content = ''
      for (const v of items) {
        if (typeof v.str === 'string') content += v.str + (v.hasEOL ? '\n' : '')
      }
      add(n,content)
      p.cleanup()
    }
  } finally { await task.destroy() }
}

export async function parseFiles(files) {
  const pages = [], warnings = [], seen = new Set()
  let remaining=32*MB, docs=0, chars=0, scanned=0
  async function read(name, bytes) {
    if (++docs > 80 || (remaining-=bytes.length) < 0) fail('每批最多 80 份资料、展开后 32 MB。')
    const hash = await digest(bytes)
    if (seen.has(hash)) { warnings.push(name + ' 与其他文件重复，已合并。'); return }
    seen.add(hash)
    let chapter = name.split('/').pop().replace(/\.[^.]+$/,'').slice(0,50)
    const add = (page,raw) => {
      if (++scanned>600) fail('总计超过 600 页，请分批导入。')
      const lines = raw.split(/\r?\n/).map(s => s.replace(/\s+/g,' ').trim()).filter(Boolean)
      if (!lines.length) { warnings.push(name+' 第 '+page+' 页无文字，已跳过。'); return }
      if (/^(第.{1,8}[章讲节]|chapter\s|[IVX]+\.|\d+\.\d+\s)/i.test(lines[0])) chapter = lines[0].slice(0,48)
      const text = lines.join('\n').slice(0,12000)
      if ((chars+=text.length)>1800000) fail('超过 180 万字符，请分批导入。')
      pages.push({id:hash.slice(0,20)+'-'+page, file:name.slice(-240), page, text, chapter})
    }
    if (/\.pdf$/i.test(name)) await pdf(bytes,add)
    else await slides(bytes,add)
  }
  for (const [i,file] of files.entries()) {
    const name = file.webkitRelativePath || file.name
    document.getElementById('task').textContent = '正在读取 '+(i+1)+' / '+files.length+' · '+file.name
    try {
      const bytes = new Uint8Array(await file.arrayBuffer())
      if (supported.test(name)) await read(name,bytes)
      else if (/\.zip$/i.test(name)) {
        for (const [member,unpack] of archive(bytes)) {
          if (supported.test(member) && !/(^|\/)~\$/.test(member)) await read(name+'/'+member, await unpack(remaining))
          else if (/\.ppt$/i.test(member)) warnings.push(member+' 请先转为 PPTX。')
        }
      } else warnings.push(name+' 请先转为 PPTX。')
    } catch (err) {
      if (/^[\u4e00-\u9fff]/.test(err.message)) throw err
      fail(file.name+' 读取失败。请检查格式、加密状态，或升级到最新版浏览器后重试。')
    }
  }
  if (!pages.length) fail('没有可用文字。请选择带文字的 PDF、PPTX 或 ZIP。旧 PPT 请先转换，扫描件请先识别文字。')
  return {pages,warnings,corpus:await digest(new TextEncoder().encode([...seen].sort().join('')))}
}
