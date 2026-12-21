// node --test tests/online.mjs (Node 22.7+). No real network access.
import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {request} from '../pwa/engine.js'

const sample = JSON.parse(await readFile(new URL('../eval/sample-questions.json',import.meta.url),'utf8'))
const {pages} = sample
const wrong = q => ({source:q.source,topic:q.topic,quote:q.quote,q:q.q,selected:q.choices[0],
  reason:q.why[0],misses:1,pending:true})

test('sample review is tied to the selected page and changes the question',async t => {
  t.mock.method(globalThis, 'fetch', async url=>{
    assert.equal(url,'./sample.json')
    return Response.json(sample)
  })
  const data = await request('sample')
  assert.equal(data.questions,undefined)
  const {questions} = await request('generate',{pages,mode:'sample',count:6})
  assert.equal(questions.length,6)
  const q=questions[0]
  assert.equal(q.choices[q.answer],'7ℏω/2')
  assert.equal(q.stars,5)
  const group=await request('generate',{pages,mode:'sample',count:1,mistakes:[wrong(q)],exclude:[q.q]})
  assert.equal(group.questions[0].source,q.source)
  assert.notEqual(group.questions[0].q,q.q)
})

test('rule mode uses original text, provides four options and excludes prior stems',async () => {
  const base={mode:'rules',pages,count:6}
  const {questions}=await request('generate',base)
  assert.equal(questions.length,6)
  for (const q of questions) {
    assert.equal(new Set(q.choices).size,4)
    assert.equal(q.q.split('。').slice(1).join('。').replace('〔　　〕',q.choices[q.answer]),q.quote)
    assert.ok(pages.some(p=>p.id===q.source && p.text.includes(q.quote)))
  }
  const {questions:[review]}=await request('generate',{...base,count:1,
    mistakes:[wrong(questions[0])],exclude:questions.map(q=>q.q)})
  assert.equal(review.source,questions[0].source)
  assert.ok(!questions.some(q=>q.q===review.q))
})

test('model request only sends selected evidence and rejects unrelated or duplicate output',async t=>{
  const connection={BASE_URL:'https://example.invalid/v1', MODEL:'mock', API_KEY:''}
  const first = sample.questions[0]
  const second = sample.questions.find(q=>q.source!==first.source)
  const next = sample.questions.find(q=>q.review && q.source===first.source)
  await assert.rejects(request('configure',{connection:{...connection,BASE_URL:'http://example.invalid'}}))
  t.mock.method(globalThis,'fetch',async (url,init)=>{
    assert.equal(url,'https://example.invalid/v1/chat/completions')
    assert.equal(init.cache,'no-store')
    assert.equal(init.redirect,'error')
    assert.ok(!init.body.includes(second.quote))
    assert.ok(!init.body.includes(pages[0].file))
    const content = JSON.stringify({questions:[first,second,{...next,quote:'模型随意生成的一段话'},next,next]})
    return Response.json({choices:[{message:{content}}]})
  })
  const result=await request('generate',{pages,mode:'model',connection,count:2,
    mistakes:[wrong(first)],exclude:[first.q]})
  assert.deepEqual(result.questions.map(q=>q.q),[next.q])
})
