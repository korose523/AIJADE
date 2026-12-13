import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';

const source = await readFile(new URL('../../src/Aijade.UI/wwwroot/live2d-renderer.js', import.meta.url), 'utf8');
const { installedLive2DModel } = await import('data:text/javascript,' + encodeURIComponent(source));

function probe(t, status, preset) {
    const old = { location: globalThis.location, fetch: globalThis.fetch };
    t.after(() => {
        globalThis.fetch = old.fetch;
        if (old.location === undefined) delete globalThis.location;
        else globalThis.location = old.location;
    });
    globalThis.location = new URL('http://localhost:4200/chat');
    const state = { reads: 0, requests: 0 };
    const signal = new AbortController().signal;
    globalThis.fetch = async (path, options) => {
        state.requests++;
        assert.equal(path, '/_aijade/live2d/active.json');
        assert.equal(options.cache, 'no-store');
        assert.equal(options.signal, signal);
        return { status, ok: status >= 200 && status < 300, async json() {
            state.reads++;
            return preset;
        }};
    };
    return { state, read: () => installedLive2DModel(signal) };
}

for (const status of [204, 404]) {
    test('optional model absent (' + status + ') needs no JSON body', async t => {
        const { state, read } = probe(t, status);
        assert.equal(await read(), null);
        assert.deepEqual(state, { reads: 0, requests: 1 });
    });
}

test('an active package still resolves relative to its own local manifest', async t => {
    const { read } = probe(t, 200, { modelUrl: 'model/sample.model3.json' });
    assert.equal(await read(), 'http://localhost:4200/_aijade/live2d/model/sample.model3.json');
});

test('invalid manifest remains visible', async t => {
    const { read } = probe(t, 200, {});
    await assert.rejects(read, /no model URL/);
});

test('failed discovery does not silently turn into an empty package', async t => {
    const { read } = probe(t, 503);
    await assert.rejects(read, /Unable to read/);
});

test('nonlocal clients never probe for a package', async t => {
    const { state, read } = probe(t, 200, {});
    globalThis.location = new URL('https://example.test/');
    assert.equal(await read(), null);
    assert.equal(state.requests, 0);
});
