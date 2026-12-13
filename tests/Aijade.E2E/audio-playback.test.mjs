import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFile } from 'node:fs/promises';

const source = await readFile(new URL('../../src/Aijade.UI/wwwroot/audio.js', import.meta.url), 'utf8');
let seq = 0;

async function fixture(t, impl = {}) {
  const events = [], sources = [], analysers = [];
  const sink = { invokeMethodAsync: async (...args) => { events.push(args); } };
  const finish = () => sources.at(-1)?.onended?.();
  class Context {
    state = 'running';
    currentTime = 0;
    async decodeAudioData(bytes) {
      assert.equal(bytes.byteLength, 2);
      if (impl.decode) return impl.decode(bytes);
      return { duration: 1 };
    }
    createBufferSource() {
      const obj = {
        start() { if (impl.start) impl.start(); else queueMicrotask(finish); },
        stop() { this.stopped = true; },
        connect() {}, disconnect() { this.done = true; }
      };
      sources.push(obj);
      return obj;
    }
    createAnalyser() {
      const obj = { connect() {}, getFloatTimeDomainData(a) { a.fill(.25); },
        disconnect() { this.done = true; } };
      analysers.push(obj);
      return obj;
    }
  }
  const original = globalThis.AudioContext;
  globalThis.AudioContext = Context;
  const audio = await import('data:text/javascript;base64,' + Buffer.from(source).toString('base64') + '#' + (++seq));
  t.after(() => {
    audio.stop();
    if (original === undefined) delete globalThis.AudioContext;
    else globalThis.AudioContext = original;
  });
  return { audio, events, finish, sink, sources, analysers };
}

const bytes = new Uint8Array([42, 7, 8, 51]).subarray(1,3);
const closed = ['OnMouth',0,null,0];

test('bad decoder output releases the mouth once and accepts the next utterance', async t => {
  let first = true;
  const x = await fixture(t, { decode() {
    if (first) { first = false; throw new DOMException('bad audio','EncodingError'); }
    return { duration: .2 };
  } });
  assert.equal(await x.audio.play(bytes,x.sink), false);
  x.audio.stop();
  assert.deepEqual(x.events,[closed]);
  assert.equal(await x.audio.play(bytes,x.sink), true);
  assert.deepEqual(x.events,[closed,closed]);
  assert.ok(x.sources[0].done && x.analysers[0].done);
});

test('cancellation completes an outstanding decode without waiting for the browser', async t => {
  let complete;
  const x = await fixture(t, { decode: () => new Promise(r => { complete = r; }) });
  const pending = x.audio.play(bytes,x.sink);
  x.audio.stop();
  assert.equal(await pending,false);
  complete({duration: 1});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(x.sources.length, 0);
  assert.deepEqual(x.events,[closed]);
});

test('a later line owns the mouth, including when a previous decode finishes late', async t => {
  let first;
  const x = await fixture(t, {
    decode: () => first ? { duration: 1 } : new Promise(r => { first = r; }),
    start() {},
  });
  const older = x.audio.play(bytes,x.sink);
  const later = x.audio.play(bytes,x.sink);
  first({duration: 1});
  assert.equal(await older, false);
  await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual(x.events,[closed]);
  assert.equal(x.sources.length,1);
  x.finish();
  assert.equal(await later,true);
  assert.deepEqual(x.events,[closed,closed]);
});

test('failure to start disconnects the source and its analyser', async t => {
  const x = await fixture(t, { start() { throw new DOMException('blocked','NotAllowedError'); } });
  assert.equal(await x.audio.play(bytes,x.sink),false);
  assert.ok(x.sources[0].done && x.analysers[0].done);
  assert.deepEqual(x.events,[closed]);
});

test('empty and non-finite audio never starts playback', async t => {
  const x = await fixture(t, { decode: () => ({ duration: NaN }) });
  assert.equal(await x.audio.play([],x.sink),false);
  assert.equal(await x.audio.play(bytes,x.sink),false);
  assert.equal(x.sources.length,0);
  assert.deepEqual(x.events,[closed,closed]);
});

test('the active analyser produces a bounded mouth level and returns to neutral on stop', async t => {
  const x = await fixture(t, { start() {} });
  const pending = x.audio.play(bytes,x.sink);
  await new Promise(resolve => setTimeout(resolve,125));
  x.audio.stop();
  assert.equal(await pending,false);
  assert.ok(x.events.length >= 2);
  assert.deepEqual(x.events[0],['OnMouth',1,null,0]);
  assert.deepEqual(x.events.at(-1),closed);
  assert.ok(x.sources[0].stopped);
});
