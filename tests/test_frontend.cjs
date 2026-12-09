// Проверяем настоящий JavaScript страниц с управляемыми ответами сервера.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const tick = () => new Promise(resolve => setImmediate(resolve));
const demo = {id: 3, title: 'Тестовое видео', file_path: 'static/videos/sample-15s.mp4', views: 7};
const response = (data, ok = true) => ({ok, json: async () => data});

function element() {
  return {
    hidden: true, textContent: '', children: [], events: {}, paused: true,
    addEventListener(name, fn) { (this.events[name] ??= []).push(fn); },
    fire(name) { return Promise.all((this.events[name] ?? []).map(fn => fn())); },
    setAttribute(name, value) { this[name] = value; },
    append(...children) { this.children.push(...children); },
    replaceChildren(...children) { this.children = children; },
    focus() { this.focused = true; },
    select() { this.selected = true; },
  };
}

async function page(file, fetch, clipboard = {writeText: async () => {}}) {
  const nodes = new Map();
  const window = element();
  window.location = {pathname: '/video/3', origin: 'http://localhost:8000'};
  const context = vm.createContext({window, fetch, navigator: {clipboard}, document: {
    getElementById(id) { if (!nodes.has(id)) nodes.set(id, element()); return nodes.get(id); },
    createElement: element, createDocumentFragment: element,
  }});
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../static', file), 'utf8'), context);
  await tick();
  return {node: id => nodes.get(id), window};
}

test('rapid Play sends only one pending POST and successful view stays recorded', async () => {
  let posts = 0;
  let complete;
  const p = await page('watch.js', async (url, options) => {
    if (options?.method === 'POST') {
      posts++;
      return new Promise(resolve => { complete = resolve; });
    }
    return response(demo);
  });
  const first = p.node('player').fire('play');
  await Promise.all(Array.from({length: 20}, () => p.node('player').fire('play')));
  assert.equal(posts, 1);
  complete(response({id: 3, views: 8}));
  await first;
  await p.node('player').fire('play');
  assert.equal(posts, 1);
  assert.equal(p.node('view-count').textContent, 8);
});

test('failed view can be retried and then is not duplicated', async () => {
  let posts = 0;
  const p = await page('watch.js', async (url, options) => {
    if (options?.method === 'POST') return ++posts === 1 ? response({}, false) : response({id: 3, views: 8});
    return response(demo);
  });
  await p.node('player').fire('play');
  assert.equal(p.node('retry-view').hidden, false);
  assert.equal(p.node('view-count').textContent, 7);
  await p.node('retry-view').fire('click');
  await p.node('player').fire('play');
  assert.equal(posts, 2);
  assert.equal(p.node('retry-view').hidden, true);
  assert.equal(p.node('view-count').textContent, 8);
});

test('video data failure shows retry and recovers without page reload', async () => {
  let calls = 0;
  const p = await page('watch.js', async () => ++calls === 1 ? response({}, false) : response(demo));
  assert.equal(p.node('retry-video').hidden, false);
  await p.node('retry-video').fire('click');
  assert.equal(p.node('retry-video').hidden, true);
  assert.equal(p.node('watch-content').hidden, false);
  assert.equal(p.node('page-status').textContent, '');
});

test('media error exposes reload and reload does not reset a recorded view', async () => {
  let posts = 0;
  const p = await page('watch.js', async (url, options) => {
    if (options?.method === 'POST') { posts++; return response({id: 3, views: 8}); }
    return response({...demo, views: 7 + posts});
  });
  await p.node('player').fire('play');
  await p.node('player').fire('error');
  assert.equal(p.node('retry-video').hidden, false);
  await p.node('retry-video').fire('click');
  await p.node('player').fire('play');
  assert.equal(posts, 1);
  assert.equal(p.node('view-count').textContent, 8);
});

test('clipboard copies canonical video URL', async () => {
  let copied;
  const p = await page('watch.js', async () => response(demo), {writeText: async text => { copied = text; }});
  await p.node('copy-link').fire('click');
  assert.equal(copied, 'http://localhost:8000/video/3');
  assert.equal(p.node('copy-status').textContent, 'Ссылка скопирована');
});

test('denied clipboard permission exposes selected manual link', async () => {
  const p = await page('watch.js', async () => response(demo), {writeText: async () => { throw Error('denied'); }});
  await p.node('copy-link').fire('click');
  assert.equal(p.node('manual-copy').hidden, false);
  assert.equal(p.node('share-url').value, 'http://localhost:8000/video/3');
  assert.equal(p.node('share-url').selected, true);
});

test('catalog network error can be retried', async () => {
  let calls = 0;
  const p = await page('catalog.js', async () => {
    if (++calls === 1) throw Error('network');
    return response([demo]);
  });
  await p.window.fire('pageshow');
  assert.equal(p.node('retry-catalog').hidden, false);
  await p.node('retry-catalog').fire('click');
  assert.equal(p.node('retry-catalog').hidden, true);
  assert.equal(p.node('empty-catalog').hidden, true);
  assert.equal(p.node('video-grid').children[0].children.length, 1);
});

test('empty catalog shows empty state', async () => {
  const p = await page('catalog.js', async () => response([]));
  await p.window.fire('pageshow');
  assert.equal(p.node('empty-catalog').hidden, false);
});
