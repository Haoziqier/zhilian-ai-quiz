'use strict'
const $ = id => document.getElementById(id)
const escapeHTML = x => String(x ?? '').replace(/[&<>"']/g, c => ({
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;'
} [c]))
const e = escapeHTML,
  uid = () => crypto.randomUUID?.() || Array.from(crypto.getRandomValues(new Uint32Array(4)), n => n.toString(16).padStart(8, '0')).join(''),
  letters = '甲乙丙丁'
const modes = {
  rules: '规则演示',
  sample: '示例演示',
  model: '模型生成'
}
const icons = {
  file: 'M5 3h9l5 5v13H5z M14 3v6h5M9 13h6M9 17h5',
  upload: 'M4 16v4h16v-4 M12 16V4m-6 6 6-6 6 6',
  book: 'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',
  check: 'M4 12l5 5L20 6',
  folder: 'M2 6h7l2 3h11v11H2z',
  arrow: 'M4 12h16m-6-6 6 6-6 6',
  star: 'M12 2l3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1z'
}

function icon(k) {
  return '<svg aria-hidden="true" width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="' +
    icons[k] + '"/></svg>'
}
const btn = (key, label, cl = '', i = '') => '<button class="' + cl + '" data-do="' + key + '" data-id="' + e(
  i) + '">' + label + '</button>'
let db, config = {},
  books = [],
  draft, active, pos = 0,
  fresh = false,
  view = 'home',
  timer

function notify(msg) {
  $('toast').textContent = msg
  $('toast').hidden = false
  clearTimeout(timer)
  timer = setTimeout(() => $('toast').hidden = true, 5200)
}

function modal(title, body) {
  $('dialog').innerHTML = '<div class="row spread"><h2>' + e(title) + '</h2>' + btn('close', '关闭', 'ghost') +
    '</div>' + body
  $('dialog').showModal()
  $('dialog').scrollTop = 0
}
const mobile = !!window.Zhilian
const onlineApp = window.ZhilianWeb
const jobs = new Map()
let nextJob = 0, connection, revision, saved = Promise.resolve(), failed = false
window.receive = async id => {
  const job = jobs.get(id)
  if (!job) return
  jobs.delete(id)
  try {
    const r = await fetch('/reply/' + id)
    const result = await r.json()
    if (result.error) throw Error(result.error)
    job.resolve(result)
  } catch (err) { job.reject(err) }
}
async function request(path, data) {
  if (onlineApp) return onlineApp.request(path, data)
  if (mobile) return new Promise((resolve, reject) => {
    const id = ++nextJob
    jobs.set(id, {resolve, reject})
    window.Zhilian.send(id, path, JSON.stringify(data || {}))
  })
  const r = await fetch('/api/' + path, data ? {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    },
    body: JSON.stringify(data)
  } : {})
  const result = await r.json()
  if (!r.ok) throw Error(result.error || '本机服务暂不可用。')
  return result
}
async function load() {
  if (config.storage !== 'browser') {
    const doc = await request('library')
    for (const b of doc.books) check(b)
    books = doc.books
    revision = doc.revision
    return
  }
  await new Promise((resolve, reject) => {
    const r = indexedDB.open(onlineApp ? 'zhilian-quiz-pwa' : 'zhilian-quiz', 1)
    r.onupgradeneeded = () => r.result.createObjectStore('library')
    r.onsuccess = () => {
      db = r.result;
      resolve()
    }
    r.onerror = () => reject(r.error)
  })
  books = await new Promise((resolve, reject) => {
    const store = db.transaction('library').objectStore('library')
    const r = store.get('books')
    const version = store.get('version')
    version.onsuccess = () => {
      revision = version.result || 0
      resolve(r.result || [])
    }
    r.onerror = () => reject(r.error)
  })
}
// Persist the complete library in one IndexedDB transaction.
async function save() {
  if (config.storage !== 'browser') {
    const snapshot = structuredClone(books)
    saved = saved.then(async () => {
      try {
        const doc = await request('save', {revision, books: snapshot})
        revision = doc.revision
        failed = false
        $('saveError').hidden = true
      } catch (err) {
        failed = true
        $('saveError').textContent = '未保存 · ' + err.message
        $('saveError').hidden = false
      }
    })
    return saved
  }
  if (!db) return notify('浏览器存储不可用，退出前请导出错题。')
  const snapshot = structuredClone(books)
  saved = saved.then(() => new Promise((resolve, reject) => {
      const tx = db.transaction('library', 'readwrite')
      const store = tx.objectStore('library')
      const current = store.get('version')
      current.onsuccess = () => {
        if ((current.result || 0) !== revision) {
          tx.abort()
          return
        }
        store.put(snapshot, 'books')
        store.put(revision + 1, 'version')
      }
      tx.oncomplete = () => {
        revision++
        $('saveError').hidden = true
        resolve()
      }
      tx.onabort = reject
    })).catch(() => {
      $('saveError').textContent = '未保存。其他窗口可能已更新记录或空间不足。请先导出本页错题，再刷新页面。'
      $('saveError').hidden = false
    })
  return saved
}
const attempts = (b, q) => b.events.filter(x => x.id === q.id)
// First attempts contribute to the score. Later attempts only affect review status.
function stats(b) {
  const rows = b.questions.map(q => attempts(b, q))
  return {
    total: b.questions.length,
    done: rows.filter(a => a.length).length,
    score: b.questions.reduce((s, q, i) => s + (rows[i][0]?.pick === q.answer ? q.level : 0), 0),
    max: b.questions.reduce((s, q) => s + q.level, 0)
  }
}

function misses(b) {
  return b.questions.flatMap((q, i) => {
    const h = attempts(b, q),
      w = h.filter(x => x.pick !== q.answer)
    if (!w.length) return []
    const last = w.at(-1).pick
    return [{
      b,
      q,
      i,
      misses: w.length,
      pending: h.at(-1).pick !== q.answer,
      last,
      first: h[0].pick
    }]
  })
}

function stage(name, html) {
  view = name
  $('main').innerHTML = html
  document.querySelectorAll('nav button').forEach(k => k.classList.toggle('active', k.dataset.do === (name ===
    'wrong' ? 'wrong' : 'home')))
  $('num').textContent = books.flatMap(misses).length
  if (name !== 'quiz') window.scrollTo(0, 0)
}

function home() {
  stage('home',
    '<section class="hero"><div><span class="eyebrow">知练　/　个人学习空间</span><h1>把手边的资料，变成练习</h1><p>导入讲义，逐题回看原文。下一轮，专练曾经选错的地方。</p>' +
    btn('demo', '体验示例练习 ' + icon('arrow'), 'mint') +
    '<small>6 道物理题 · 无需密钥</small></div><img src="./book.svg" alt=""></section>' +
    '<div class="columns"><section class="panel"><div class="row spread"><h2>导入学习资料</h2><span class="muted">每批最多 32 MB</span></div>' +
    '<div id="drop"><div class="symbol">' + icon('upload') +
    '</div><h3>' + (onlineApp ? '选择或拖入课件</h3><p>支持 PDF、PPTX 和 ZIP，旧版 PPT 请先转换' :
      mobile ? '从手机选择资料</h3><p>支持 PDF、PPTX 和 ZIP，旧版 PPT 请先转换' :
      '拖放文件到这里</h3><p>支持 PDF、PPT、PPTX 和 ZIP 压缩包') + '</p><div class="row center">' + btn('files', icon(
      'file') + '选择文件', 'primary') + btn('folder', icon('folder') + '选择文件夹', 'outline') + '</div></div>' +
    '<p class="fine">仅导入可信资料。解析在本机进行，调用模型前会请你确认。</p></section>' +
    '<section class="panel"><div class="row spread"><h2>最近练习</h2>' + btn('wrong', '查看错题本', 'link') +
    '</div>' +
    (books.length ? '<div class="history">' + books.map((b, i) => {
        const t = stats(b)
        return '<div class="entry">' + btn('resume', '<b>' + e(b.name) + '</b><small>' + modes[b.mode] +
          ' · 已答 ' + t.done + ' / ' + t.total + ' 题　' + t.score + ' 分</small>', 'resume', i) + btn(
          'delete', '删除', 'ghost', i) + '</div>'
      }).join('') + '</div>' : '<div class="empty"><div class="symbol">' + icon('book') +
      '</div><h3>开始第一轮练习</h3><p>答题后，可在这里继续上次进度。</p>' + btn('logs', '导入已有错题', 'link') + '</div>') +
    '</section></div>')
  const d = $('drop')
  if (onlineApp) onlineApp.decorate()
  d.ondragover = ev => {
    ev.preventDefault();
    d.classList.add('over')
  }
  d.ondragleave = () => d.classList.remove('over')
  d.ondrop = ev => {
    ev.preventDefault();
    d.classList.remove('over');
    guard(() => upload([...ev.dataTransfer.files]))
  }
}

function storageName() {
  return {android: '本机 · 应用私有空间', windows: '本机 · 程序旁的 data 文件夹',
    browser: '本机 · 当前浏览器'}[config.storage]
}

function settings() {
  modal('设置', '<div class="note"><b>学习记录 · ' + storageName() + '</b><p>已保存 ' +
    books.length + ' 套练习，历史错题 ' + books.flatMap(misses).length +
    ' 道。题目、原文片段和作答自动保存。换设备或卸载前请先导出错题。</p>' +
    btn('wrong','打开错题本','link') + '</div><h3>模型接口</h3><p>' +
    (config.ready ? e(config.host) + ' · ' + e(config.model) : '未配置时可使用内置示例和原文填空。') +
    '</p><div class="fields"><label>接口前缀<input id="endpoint" type="url" autocomplete="off" placeholder="https://…/v1"></label>' +
    '<label>模型名称<input id="modelName" autocomplete="off"></label>' +
    '<label>API Key（按需）<input id="key" type="password" autocomplete="off" placeholder="仅本次使用"></label></div>' +
    '<p class="fine">兼容 Chat Completions，地址省略 /chat/completions。仅本次打开有效，密钥不写入学习记录。模型出题前会确认发送范围。</p>' +
    (onlineApp ? '<p class="fine">网页版由浏览器直连，仅支持允许跨域请求的 HTTPS 接口。请使用可信地址和限额临时密钥，勿在公用设备输入。</p>' : '') +
    '<p id="formError" role="alert"></p><div class="row">' + btn('connect','应用设置','primary') +
    (connection ? btn('resetModel','恢复默认','outline') : '') + '</div>')
  $('endpoint').value = connection?.BASE_URL || ''
  $('modelName').value = connection?.MODEL || ''
}

async function configure(reset) {
  const next = reset ? undefined : {BASE_URL: $('endpoint').value.trim(), MODEL: $('modelName').value.trim(),
    API_KEY: $('key').value || (connection?.BASE_URL === $('endpoint').value.trim() ? connection.API_KEY : '')}
  try {
    config = await request('configure', {connection:next})
    connection = next
    $('state').textContent = config.ready ? '模型已配置' : '本地演示'
    $('dialog').close()
    if (view === 'preview') {
      const item = $('mode').querySelector('[value="model"]')
      item.disabled = !config.ready
      item.textContent = config.ready ? '大模型生成' : '大模型生成（未配置）'
      $('mode').value = config.ready ? 'model' : draft.sample ? 'sample' : 'rules'
      $('mode').onchange()
    }
    if (view === 'wrong' && rows.length) updateSelection()
    notify(reset ? '已恢复默认设置' : '已应用，生成时将连接模型。')
  } catch (error) { $('formError').textContent = error.message }
}

async function busy(text, fn) {
  $('task').textContent = text;
  $('busy').showModal()
  try {
    return await fn()
  } finally {
    $('busy').close()
  }
}

function encode(file) {
  return new Promise((resolve, reject) => {
    const r = new FileReader()
    r.onload = () => resolve({
      name: file.webkitRelativePath || file.name,
      data: r.result.split(',')[1]
    })
    r.onerror = () => reject(Error('文件读取失败，请重新选择。'))
    r.readAsDataURL(file)
  })
}
async function upload(files) {
  files = files.filter(f => /\.(pdf|pptx?|zip)$/i.test(f.name) && !f.name.startsWith('~$'))
  if (!files.length) throw Error('请选择含 PDF、PPT 或 PPTX 的资料。')
  if (files.length > 80 || files.reduce((s, f) => s + f.size, 0) > 32 * 1024 * 1024) throw Error(
    '每批最多 80 个文件、合计 32 MB。')
  draft = await busy('正在按页解析资料', async () => request('parse', {
    files: onlineApp ? files : await Promise.all(files.map(encode))
  }))
  draft.name = files.length === 1 ? files[0].name : files[0].name + ' 等 ' + files.length + ' 份资料'
  preview()
}

function preview() {
  stage('preview', btn('home', '‹　学习空间', 'back') +
    '<h1>确认出题范围</h1><div class="columns"><section class="panel"><h2>' + e(draft.name) + '</h2><p>' + draft
    .pages.length + ' 页可用文字 · 取消勾选可排除封面或目录</p>' +
    (draft.warnings?.length ? '<details><summary>解析提示（' + draft.warnings.length + '）</summary><p>' + draft
      .warnings.map(e).join('<br>') + '</p></details>' : '') +
    '<div class="row">' + btn('all', '全选', 'link') + btn('none', '清空选择', 'link') +
    '</div><div class="pages">' + draft.pages.map((p, i) => '<div class="page"><input aria-label="选中第 ' + (
      i + 1) + ' 项" type="checkbox" checked value="' + i + '">' + btn('previewPage', '<b>' + e(p.file) +
      ' · 第 ' + p.page + ' 页</b><small>' + e(p.text.slice(0, 95)) + '</small>', 'resume', i) + '</div>')
    .join('') + '</div></section>' +
    '<section class="panel setup"><h2>练习设置</h2><label>出题方式<select id="mode"><option value="' + (draft
      .sample ? 'sample' : 'rules') + '">' + (draft.sample ? '内置示例 · 演示' : '按原文填空 · 规则演示') +
    '</option><option value="model" ' + (config.ready ? '' : 'disabled') + '>大模型生成' + (config.ready ? '' :
      '（未配置）') + '</option></select></label>' +
    '<label>题目数量<select id="count"><option>6</option><option>3</option>' + (draft.sample ? '' :
      '<option>10</option><option>12</option>') + '</select></label><p id="desc"></p>' + btn('generate',
      '生成练习 ' + icon('arrow'), 'primary full') + btn('settings', '模型设置', 'link full') + '</section></div>')
  $('mode').onchange = () => {
    $('desc').textContent = $('mode').value === 'model' ? '模型根据候选原文出题，生成后请结合原页核对。' : draft.sample ?
      '使用自编物理题和对应变式，全部在本机运行。' : '从选定页原句中挖空，仅训练原文识别。可用题量取决于文本长度。'
  }
  $('mode').onchange()
}
async function generate(base, mode, count, wrong = []) {
  if (mode === 'model' && !confirm('将向 ' + config.host + ' 发送所选资料中最多 12 段文字' + (wrong.length ? '及错题内容和错因' :
      '') + '。请确认有权使用这些内容。继续吗？')) return
  const mistakes = wrong.map(({
    q,
    misses,
    pending,
    last
  }) => ({
    source: q.source,
    topic: q.topic,
    q: q.q,
    quote: q.quote,
    misses,
    pending,
    selected: q.choices[last],
    reason: q.why[last]
  }))
  const exclude = wrong.length ? base.questions.map(q => q.q) : []
  const result = await busy(wrong.length ? '正在生成专项练习' : '正在准备题目', () => request('generate', {
    pages: base.pages,
    mode,
    count,
    connection: mode === 'model' ? connection : undefined,
    mistakes,
    exclude
  }))
  const b = {
    id: uid(),
    name: wrong.length ? '专项复练 · ' + base.name.replace(/^专项复练 · /, '') : base.name,
    review: !!wrong.length,
    mode,
    corpus: base.corpus,
    pages: base.pages.filter(p => result.questions.some(q => q.source === p.id)),
    questions: result.questions,
    events: [],
    pos: 0
  }
  books.unshift(b);
  await save();
  openBook(b, 0)
  if (result.warning) notify(result.warning)
}

function openBook(book, n = book.pos, reset = false) {
  active = book;
  pos = n;
  fresh = reset
  active.pos = n;
  draw();
  window.scrollTo(0, 0);
  const selected = document.querySelector('aside .at');
  if (selected) selected.scrollIntoView({
    block: 'nearest',
    inline: 'nearest'
  })
}

function draw() {
  const b = active,
    q = b.questions[pos],
    s = stats(b),
    src = b.pages.find(p => p.id === q.source)
  const last = fresh ? null : attempts(b, q).at(-1)
  const ok = last?.pick === q.answer
  const sections = [...new Set(b.questions.map(v => v.topic))]
  stage('quiz', '<div class="heading">' + btn('home', '‹　学习空间', 'back') + '<b>' + e(b.name) +
    '</b><span class="pill">' + modes[b.mode] + '</span></div>' +
    '<div class="progress"><b>已答 ' + s.done + ' / ' + s.total + ' 题</b><progress value="' + s.done +
    '" max="' + s.total + '"></progress><b>首答得分 ' + s.score + ' / ' + s.max + ' 分</b></div>' +
    '<div class="quiz"><aside class="panel"><h3>知识点目录</h3>' + sections.map(t => {
      const group = b.questions.filter(a => a.topic === t)
      return '<div class="topic"><b>' + e(t) + '</b><div class="row">' + group.map(a => {
        const h = attempts(b, a).at(-1),
          i = b.questions.indexOf(a)
        return btn('goto', String(i + 1).padStart(2, '0') + (h ? (h.pick === a.answer ? ' ✓' : ' ×') :
          ''), 'index ' + (i === pos ? 'at' : h ? (h.pick === a.answer ? 'ok' : 'bad') : ''), i)
      }).join('') + '</div></div>'
    }).join('') + '</aside><section class="panel paper"><div class="row spread"><b>第 ' + (pos + 1) + ' / ' +
    s.total + ' 题</b><div class="row">' +
    btn('basis', '重点 ' + '★'.repeat(q.stars), 'stars') + btn('basis', '难度 ' + q.level + ' / 5　' + q.level +
      ' 分', 'level') + '</div></div>' +
    '<p class="tag">' + e(q.topic) + '</p><h2>' + e(q.q) + '</h2><div id="options">' + q.choices.map((c,
      i) => {
        const state = !last ? '' : i === q.answer ? 'yes' : i === last.pick ? 'no' : ''
        return '<button class="choice ' + state + '" data-do="pick" data-id="' + i + '" ' + (last ?
          'disabled' : '') + '><strong>' + letters[i] + '</strong><span>' + e(c) + '</span><b>' + (
          state === 'yes' ? '✓' : state === 'no' ? '×' : '') + '</b></button>'
      }).join('') + '</div>' +
    (last ? '<div class="feedback ' + (ok ? 'yes' : 'no') + '"><b>' + (ok ? '回答正确' : '正确答案为' + letters[q
        .answer] + '，已记入错题本') + '</b><p>' + e(q.why[last.pick]) + '</p>' + (!ok ? '<p>' + e(q.why[q
        .answer]) + '</p>' : '') +
      '<details><summary>查看逐项解析</summary>' + q.why.map((w, i) => '<p><b>' + letters[i] + '　' + e(q.choices[
        i]) + '</b><br>' + e(w) + '</p>').join('') + '</details></div>' : '') +
    '<div class="ref">' + btn('source', icon('book') + '查看原文', 'link') + '<span>' + e(src.file) + ' · 第 ' +
    src.page + ' 页</span></div><div class="row spread actions"><div class="row">' +
    (pos > 0 ? btn('goto', '上一题', 'outline', pos - 1) : '') + (last ? btn('retry', '重答本题', 'ghost') : btn(
      'skip', '稍后再答', 'ghost')) + '</div>' +
    btn('next', pos === s.total - 1 ? (s.done === s.total ? '查看结果' : '查找未答题') : '下一题 ' + icon('arrow'),
      'primary') + '</div>' +
    '<div class="hint">按 1 至 4 选择，回车继续　·　' + btn('done', '学习小结', 'link') + '</div></section></div>')
}
async function pick(i) {
  const q = active.questions[pos]
  if (!fresh && attempts(active, q).length) return
  active.events.push({
    uid: uid(),
    id: q.id,
    pick: i,
    time: Date.now()
  })
  fresh = false;
  draw()
  document.querySelector('.feedback').scrollIntoView({
    block: 'nearest'
  })
  await save()
}
// Sequential navigation, then wrap to the first unseen question.
function move(skip) {
  if (!skip && pos < active.questions.length - 1) return openBook(active, pos + 1)
  for (let j = 1; j < active.questions.length; j++) {
    const k = (pos + j) % active.questions.length
    if (!attempts(active, active.questions[k]).length) return openBook(active, k)
  }
  summary()
}

function summary() {
  const a = stats(active),
    w = misses(active)
  modal('学习小结', '<p>已答 ' + a.done + ' / ' + a.total + ' 题　·　首答得分 ' + a.score + ' / ' + a.max +
    ' 分</p><p>历史错题 ' + w.length + ' 道，其中 ' + w.filter(r => r.pending).length +
    ' 道待重答。首答分保留不变。</p><div class="row">' + btn('home', '学习空间', 'outline') + btn('wrong', '错题本',
    'primary') + '</div>')
}

function source(p, quote) {
  const at = quote ? p.text.indexOf(quote) : -1
  const txt = at < 0 ? e(p.text) : e(p.text.slice(0, at)) + '<mark>' + e(quote) + '</mark>' + e(p.text.slice(
    at + quote.length))
  modal('资料原文', '<p>' + e(p.file) + ' · 第 ' + p.page + ' 页</p><div class="source">' + txt + '</div>')
  $('dialog').querySelector('mark')?.scrollIntoView({
    block: 'center'
  })
}

function basis() {
  const q = active.questions[pos]
  modal('评分依据', '<p class="stars">重点 ' + '★'.repeat(q.stars) +
    '</p><p>按来源页可识别的独立习题估算。一星起，每条加一星，最多五星。相同题干合并，最多列四条。</p>' +
    (q.evidence.length ? q.evidence.map(s => '<p class="note">' + e(s) + '</p>').join('') :
      '<p>此页未识别到独立习题。</p>') +
    '<h3>预计难度 ' + q.level + ' / 5</h3><p>基础 1 分' + (q.factors.length ? '，另计' + q.factors.map(e).join('、') +
      '，每项 1 分' : '，直接识别原文或概念') + '。</p>')
}

let rows = [], topics = []
function wrong() {
  rows = books.flatMap((b, j) => misses(b).map(x => ({...x, j})))
  topics = [...new Set(rows.map(x => x.q.topic))]
  const pending = rows.filter(x => x.pending).length
  stage('wrong', '<div class="row spread title"><h1>错题本</h1><div class="row">' + btn('logs', '导入记录',
      'outline') + (rows.length ? btn('export', '导出错题', 'outline') : '') + '</div></div>' +
    '<p class="fine">' + storageName() + '　·　自动保存，去「设置」查看存储说明</p>' +
    (!rows.length ? '<div class="empty panel"><h2>还没有错题</h2><p>答错的题目和解析会保存在这里。</p>' +
      btn('home', '开始练习', 'primary') + '</div>' :
      '<section class="panel focus"><div class="row spread"><h2>按知识点巩固</h2><b>待复练 ' + pending +
      '　·　已改对 ' + (rows.length - pending) + '</b></div><p>勾选错题，用对应的原文和错因生成新题。每轮最多 12 道。</p>' +
      '<div class="row filters"><select aria-label="知识点" id="topic"><option value="-1">全部知识点（' +
      topics.length + '）</option>' + topics.map((t,i) => '<option value="' + i + '">' + e(t) + '</option>').join('') +
      '</select><select aria-label="作答状态" id="scope"><option value="any">全部状态</option><option value="pending">待复练</option><option value="fixed">已改对</option></select>' +
      btn('selectVisible','勾选当前列表','link') + btn('unselect','清空勾选','ghost') + '</div></section>' +
      '<section class="panel mistakes">' + rows.map((x,n) => {
        const {q,b} = x, key = x.j + '-' + x.i
        const page = b.pages.find(p => p.id === q.source)
        return '<article><label class="checkline"><input class="choose" type="checkbox" value="' + n +
          '"><span class="pill">' + (x.pending ? '待复练' : '已改对') + '</span><b>' + e(q.topic) +
          '</b><small>错 ' + x.misses + ' 次</small></label><h3>' + e(q.q) + '</h3><small>' +
          (b.name === page.file ? '' : e(b.name) + ' · ') + e(page.file) + ' · 第 ' + page.page + ' 页</small><p>首答 ' +
          letters[x.first] + '　最近错选 ' + letters[x.last] + '　正确答案 ' + letters[q.answer] + '</p>' +
          '<details><summary>回顾错因和作答历史</summary><p>' + e(q.choices[x.last]) + ' · ' + e(q.why[x.last]) +
          '</p><p>' + e(q.choices[q.answer]) + ' · ' + e(q.why[q.answer]) + '</p>' +
          attempts(b,q).map(a => '<small>' + e(new Date(a.time).toLocaleString()) + '　' +
            letters[a.pick] + (a.pick === q.answer ? ' ✓' : ' ×') + '</small>').join('') +
          '</details><div class="row">' + btn('redo','重答这题','outline',key) + btn('origin','查看原文','link',key) +
          '</div></article>'
      }).join('') + '<p id="noRows" hidden>没有符合条件的记录，试试其他筛选条件。</p></section>' +
      '<div class="bar"><div><b id="selection"></b><small id="coverage"></small></div>' +
      btn('review','生成专项复练 ' + icon('arrow'),'primary') + '</div>'))
  if (!rows.length) return
  $('topic').onchange = $('scope').onchange = filterRows
  document.querySelectorAll('.choose').forEach(c => c.onchange = () => {
    if (chosen().length > 12) { c.checked = false; notify('每轮最多 12 道，请分批练习。') }
    updateSelection()
  })
  updateSelection()
}

function chosen() {
  return [...document.querySelectorAll('.choose:checked')].map(c => rows[c.value])
}
function updateSelection() {
  const list = chosen()
  $('selection').textContent = '已选 ' + list.length + ' 题 · ' + new Set(list.map(x => x.q.topic)).size + ' 个知识点'
  $('coverage').textContent = list.length ? '可跨练习选择，筛选后保留勾选' : '先勾选题目或选择整个列表'
  document.querySelector('[data-do="review"]').disabled = !list.length
}
function filterRows() {
  let count = 0
  document.querySelectorAll('.choose').forEach(c => {
    const x = rows[c.value]
    const show = ($('topic').value === '-1' || x.q.topic === topics[$('topic').value]) &&
      ($('scope').value === 'any' || x.pending === ($('scope').value === 'pending'))
    c.closest('article').hidden = !show
    if (show) count++
  })
  $('noRows').hidden = count > 0
}
function toggleList(clear) {
  let n = chosen().length
  for (const c of document.querySelectorAll('.choose')) {
    if (clear) c.checked = false
    else if (!c.checked && !c.closest('article').hidden) {
      if (n === 12) { notify('本轮已选满 12 题。'); break }
      c.checked = true
      n++
    }
  }
  updateSelection()
}
function reviewSetup() {
  const items = chosen()
  if (!items.length) return
  const sample = items.every(x => x.b.mode === 'sample' && !x.b.review &&
    !books.some(b => b.mode === 'sample' && b.review && b.questions.some(q => q.source === x.q.source)))
  modal('生成专项复练','<p>将使用以下知识点对应的原文片段、错选项和解析。原记录与首答得分保留。</p>' +
    [...new Set(items.map(x => x.q.topic))].map(t => '<span class="tag">' + e(t) + '</span> ').join('') +
    '<div class="fields"><label>出题方式<select id="reviewMode">' +
    (sample ? '<option value="sample">内置变式 · 演示</option>' : '') +
    '<option value="rules">原文换空 · 规则演示</option><option value="model" ' +
    (!config.ready ? 'disabled' : !sample ? 'selected' : '') + '>大模型生成' +
    (!config.ready ? '（需先在设置中配置）' : '') + '</option></select></label></div>' +
    '<p>目标 ' + items.length + ' 题。重复题或原文不足时题量可能减少。</p>' +
    btn('startReview','开始巩固','primary full'))
}
function startReview() {
  const items = chosen(), mode = $('reviewMode').value
  $('dialog').close()
  const pages = new Map()
  for (const {b,q} of items) {
    const p = b.pages.find(p => p.id === q.source)
    if (!p || (pages.has(p.id) && pages.get(p.id).text !== p.text))
      throw Error('原文冲突，请按资料分批选择。')
    pages.set(p.id,p)
  }
  const names = [...new Set(items.map(x => x.q.topic))]
  const prior = books.flatMap(b => b.questions.filter(q => pages.has(q.source)))
  const base = {name: names[0] + (names.length > 1 ? ' 等 ' + names.length + ' 个知识点' : ''),
    corpus: uid(), pages:[...pages.values()], questions:prior}
  return generate(base,mode,items.length,items)
}

function exportLog() {
  const bundles = books.filter(b => misses(b).length).map(b => {
    const questions = misses(b).map(x => x.q)
    return {
      ...b,
      pos: 0,
      questions,
      pages: b.pages.filter(p => questions.some(q => q.source === p.id)),
      events: b.events.filter(v => questions.some(q => q.id === v.id))
    }
  })
  if (!bundles.length) return notify('暂无错题。')
  if (!confirm('错题文件包含题目、作答和相关页面的文字，请妥善保管。继续导出吗？')) return
  if (mobile) return request('export', {version: 'zhilian/1', bundles}).then(r => {
    if (!r.cancelled) notify('错题已保存到你选择的位置。')
  })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([JSON.stringify({
    version: 'zhilian/1',
    bundles
  })], {
    type: 'application/json'
  }))
  a.download = '知练错题-' + Date.now() + '.json';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 3000)
}
// Treat imported records as untrusted. Merge only after validating the full batch.
function check(b) {
  const str = v => typeof v === 'string' && v.trim().length
  const idx = x => Number.isInteger(x) && x >= 0 && x < 4
  if (!(str(b.id) && str(b.name) && str(b.corpus) && str(b.mode) && Object.hasOwn(modes, b.mode) &&
      Array.isArray(b.questions) && b.questions.length > 0 && b.questions.length <= 12 && Array.isArray(b
        .pages) &&
      new Set(b.pages.map(p => p.id)).size === b.pages.length &&
      new Set(b.questions.map(q => q.id)).size === b.questions.length &&
      b.pages.every(p => str(p.file) && str(p.id) && str(p.chapter) && Number.isInteger(p.page) && p.page >
        0 && str(p.text)) &&
      b.questions.every(q => str(q.id) && str(q.q) && str(q.topic) && str(q.quote) && idx(q.answer) && [q
          .choices, q.why
        ].every(x => Array.isArray(x) && x.length === 4 && x.every(str) && new Set(x).size === 4) && [q.level,
          q.stars
        ].every(x => Number.isInteger(x) && x >= 1 && x <= 5) && [q.evidence, q.factors].every(x => Array
          .isArray(x) && x.every(str)) &&
        b.pages.some(p => p.id === q.source && p.text.includes(q.quote))) &&
      Array.isArray(b.events) && b.events.every(a => str(a.uid) && idx(a.pick) && Number.isSafeInteger(a
        .time) && b.questions.some(q => q.id === a.id))))
    throw Error('错题记录结构不完整，无法导入。')
}
async function importLogs(files) {
  const next = structuredClone(books)
  let count = 0
  for (const f of files) {
    if (f.size > 32 * 1024 ** 2) throw Error('错题文件过大。')
    const data = f.androidData || JSON.parse(await f.text())
    if (data.version !== 'zhilian/1' || !Array.isArray(data.bundles)) throw Error('请导入独立软件导出的 JSON 记录。')
    for (const b of data.bundles) {
      check(b)
      let old = next.find(x => x.id === b.id)
      if (!old) {
        old = {
          ...b,
          questions: [],
          pages: [],
          events: [],
          pos: 0
        };
        next.push(old)
      }
      if (old.corpus !== b.corpus || old.mode !== b.mode) throw Error('课程版本冲突。')
      for (const [name, field] of [
          ['pages', 'id'],
          ['questions', 'id'],
          ['events', 'uid']
        ]) {
        const seen = new Map(old[name].map(a => [a[field], a]))
        for (const v of b[name]) {
          const same = seen.get(v[field])
          if (same && JSON.stringify(v) !== JSON.stringify(same)) throw Error('相同编号对应不同内容，请核对记录。')
          if (!same) {
            old[name].push(v);
            seen.set(v[field], v);
            if (name === 'events') count++
          }
        }
      }
      old.events.sort((a, b) => a.time - b.time)
      check(old)
    }
  }
  books = next;
  await save();
  wrong();
  notify('已合并 ' + count + ' 次新作答')
}
async function guard(fn) {
  try {
    await fn()
  } catch (err) {
    notify(err instanceof SyntaxError ? '文件或响应格式错误，请检查 JSON。' : err.message || '操作失败，请重新尝试。')
  }
}
async function handle(k, v) {
  const i = Number(v)
  if (view === 'error') return
  if (['home', 'wrong', 'close'].includes(k)) $('dialog').close()
  if (k === 'close') return
  if (['files', 'folder', 'logs'].includes(k)) {
    if (!mobile) return $(k).click()
    const result = await busy('请选择资料，正在准备读取', () => request(k))
    if (result.cancelled) return
    if (k === 'logs') return importLogs([{androidData: result}])
    draft = result
    return preview()
  }
  if (k === 'home') return home()
  if (k === 'wrong') return wrong()
  if (k === 'settings') return settings()
  if (k === 'demo') {
    draft = await request('sample');
    draft.name = '量子物理入门';
    draft.sample = true
    return preview()
  }
  if (k === 'generate') {
    const pages = [...document.querySelectorAll('.page input:checked')].map(x => draft.pages[x.value])
    if (!pages.length) return notify('至少选择一页。')
    return generate({
      ...draft,
      pages
    }, $('mode').value, Number($('count').value))
  }
  if (k === 'previewPage') return source(draft.pages[i])
  if (k === 'all' || k === 'none') return document.querySelectorAll('.page input').forEach(x => x.checked =
    k === 'all')
  if (k === 'delete' && confirm('删除这套练习、关联的原文和作答记录吗？')) {
    books.splice(i, 1);
    await save();
    return home()
  }
  if (k === 'resume') return openBook(books[i])
  if (k === 'goto') return openBook(active, i)
  if (k === 'pick') return pick(i)
  if (k === 'skip' || k === 'next') return move(k === 'skip')
  if (k === 'basis') return basis()
  if (k === 'retry') return openBook(active, pos, true)
  if (k === 'done') return summary()
  if (k === 'source') {
    const q = active.questions[pos]
    return source(active.pages.find(p => p.id === q.source), q.quote)
  }
  if (k === 'redo' || k === 'origin') {
    const [j, n] = v.split('-').map(Number), b = books[j], a = b.questions[n]
    return k === 'redo' ? openBook(b, n, true) : source(b.pages.find(p => p.id === a.source), a.quote)
  }
  if (k === 'export') return exportLog()
  if (k === 'review') return reviewSetup()
  if (k === 'startReview') return startReview()
  if (k === 'selectVisible' || k === 'unselect') return toggleList(k === 'unselect')
  if (k === 'connect' || k === 'resetModel') return configure(k === 'resetModel')

}
document.addEventListener('click', ev => {
  const b = ev.target.closest('button[data-do]')
  if (b && !b.disabled) guard(() => handle(b.dataset.do, b.dataset.id))
})
for (const id of ['files', 'folder', 'logs']) {
  $(id).onchange = ev => {
    const files = [...ev.target.files];
    ev.target.value = ''
    if (files.length) guard(() => id === 'logs' ? importLogs(files) : upload(files))
  }
}
$('busy').oncancel = ev => ev.preventDefault()
window.addEventListener('keydown', ev => {
  if (view !== 'quiz' || ev.repeat || ev.altKey || ev.ctrlKey || ev.metaKey || document.querySelector(
      'dialog[open]')) return
  if (/^[1-4]$/.test(ev.key)) guard(() => pick(Number(ev.key) - 1))
  if (ev.key === 'Enter' && document.activeElement.tagName !== 'BUTTON') {
    ev.preventDefault();
    move(false)
  }
})
async function init() {
  config = await request('status')
  try {
    await load()
  } catch (err) {
    if (config.storage !== 'browser') {
      stage('error', '<section class="panel"><h2>暂时无法打开本地记录</h2><p>' + e(err.message) +
        '</p><p>出于保护，未覆盖原记录。请检查存储空间和目录权限，重新启动应用。</p></section>')
      return
    }
    $('saveError').textContent = '当前浏览器无法保留记录，请使用普通窗口，离开前导出错题。'
    $('saveError').hidden = false
  }
  home()
  $('state').textContent = config.ready ? '模型已配置' : '本地演示'
}
function goBack() {
  if ($('busy').open) return true
  if ($('dialog').open) { $('dialog').close(); return true }
  if (['home','error'].includes(view)) return false
  home()
  return true
}
guard(init)
