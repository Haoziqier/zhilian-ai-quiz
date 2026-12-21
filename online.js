'use strict'
// Load the shared UI without a desktop bridge or local HTTP API.
window.ZhilianWeb = (() => {
  let install, offline = false, problem = false
  const engine = import('./engine.js')
  const installed = () => matchMedia('(display-mode: standalone)').matches || navigator.standalone
  function update() {
    const label = document.getElementById('offlineLabel')
    if (!label) return
    label.textContent = offline ? (navigator.onLine ? '已可离线使用' : '离线使用中') :
      problem ? '离线缓存未就绪' : '正在准备离线使用'
    const btn = document.getElementById('install')
    btn.textContent = installed() ? '离线说明' : '添加到桌面'
  }
  async function installHelp() {
    if (install && !installed()) {
      const event = install
      install = null
      await event.prompt()
      await event.userChoice
      return
    }
    modal(installed() ? '离线使用' : '把知练添加到桌面',
      (installed() ? '' : '<p><b>安卓手机</b>　用 Chrome 打开本页，点右上角 ⋮ →「添加到主屏幕」或「安装应用」。</p>' +
        '<p><b>iPhone / iPad</b>　用 Safari 打开，点「分享」→「添加到主屏幕」。</p>' +
        '<p><b>电脑</b>　在 Chrome 或 Edge 地址栏点击安装图标，或从浏览器菜单选择安装此网站。</p>' +
        '<p>在聊天软件内打开时，请先用系统浏览器打开。安装后用桌面图标联网打开一次。</p>') +
      '<div class="note"><b>' + (offline ? '本机离线资源已就绪' : '请保持联网，等待离线资源就绪') +
      '</b><p>演示题、文档解析和原文填空支持离线使用。模型出题需要网络。记录保存在当前浏览器或桌面应用中，清理站点数据前请导出错题。</p></div>' +
      (problem ? '<button type="button" id="again" class="primary">重新准备离线资源</button>' : ''))
    document.getElementById('again')?.addEventListener('click', () => {
      document.getElementById('dialog').close()
      prepare()
    })
  }
  function decorate() {
    const hero = document.querySelector('.hero>div')
    hero.querySelector('.eyebrow').innerHTML = '知练　/　在线版 <span id="offlineLabel"></span>'
    const action = document.createElement('button')
    action.id = 'install'
    action.onclick = () => installHelp().catch(() => notify('请从浏览器菜单安装知练。'))
    hero.querySelector('.mint').after(action)
    const file = document.getElementById('files')
    file.accept = '.pdf,.pptx,.zip,application/pdf,application/zip,application/vnd.openxmlformats-officedocument.presentationml.presentation'
    if (!('webkitdirectory' in document.createElement('input'))) document.querySelector('[data-do="folder"]').hidden = true
    update()
  }
  async function prepare() {
    problem = false
    update()
    try {
      if (!('serviceWorker' in navigator)) throw Error()
      const reg = await navigator.serviceWorker.register('./sw.js', {scope:'./',updateViaCache:'none'})
      if (!reg.active) {
        await Promise.race([navigator.serviceWorker.ready,
          new Promise((_,reject)=>setTimeout(reject,90000))])
      }
      offline = true
    } catch {
      problem = true
    }
    update()
  }
  window.addEventListener('beforeinstallprompt', event => {
    event.preventDefault()
    install = event
    update()
  })
  window.addEventListener('appinstalled', () => { install = null; update() })
  window.addEventListener('online', () => problem ? prepare() : update())
  window.addEventListener('offline', update)
  window.addEventListener('load', prepare)
  return {decorate, request: async (action,data) => (await engine).request(action,data)}
})()
