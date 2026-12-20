const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const test = require('node:test');
const script = fs.readFileSync(path.join(__dirname, '../src/mdbook_translate_addon/assets/translation.js'), 'utf8');

function fixture({source = 'en', detected = '', failHistory = false} = {}) {
    const state = {href: 'https://writer-example.translate.goog/book/?_x_tr_sl=en&_x_tr_tl=bn', hostname: 'writer-example.translate.goog'};
    function anchor(href) { return {href, getAttribute: () => href, setAttribute: (name, value) => { href = value; }}; }
    const links = [
        anchor('https://writer-example.translate.goog/book/chapter.html?_x_tr_sl=en&_x_tr_tl=bn#scene'),
        anchor('https://other-example.translate.goog/?_x_tr_tl=bn'),
        anchor('https://writer.example/book/chapter.html'),
    ];
    const root = {lang: 'bn', classList: {contains: name => name === 'translated-ltr'}};
    const listeners = {};
    let observer;
    const history = {state: {book: 1}, replaceState(previous, title, url) {
        assert.equal(previous, history.state);
        if (failHistory) throw new Error('History is blocked');
        state.href = url;
    }};
    vm.runInNewContext(script, {
        URL,
        MutationObserver: class {constructor(callback) {observer = callback;} observe() {}},
        window: {location: state, history},
        document: {
            readyState: 'complete', baseURI: 'https://writer.example/book/', documentElement: root,
            querySelector: selector => selector.includes('script') ? {dataset: {sourceLanguage: source, detectedSourceLanguage: detected}} : {},
            querySelectorAll: selector => selector === 'a[href]' ? links : [],
            addEventListener: (name, callback) => {listeners[name] = callback;},
        },
    });
    return {state, links, root, listeners, change(language) {root.lang = language; observer();}};
}

test('toolbar language changes update the address and internal links, preserving fragments', () => {
    const f = fixture();
    for (const language of ['hi', 'es', 'ar']) {
        f.change(language);
        assert.equal(new URL(f.state.href).searchParams.get('_x_tr_tl'), language);
        const chapter = new URL(f.links[0].getAttribute('href'));
        assert.equal(chapter.searchParams.get('_x_tr_tl'), language);
        assert.equal(chapter.hash, '#scene');
        assert.equal(chapter.searchParams.get('_x_tr_sl'), 'en');
    }
    assert.equal(f.links[1].getAttribute('href'), 'https://other-example.translate.goog/?_x_tr_tl=bn');
    assert.equal(f.links[2].getAttribute('href'), 'https://writer.example/book/chapter.html');
});

test('click and middle-click recheck the live language if Google rewrites a stale link', () => {
    const f = fixture();
    for (const name of ['click', 'auxclick']) {
        f.root.lang = 'hi';
        f.links[0].setAttribute('href', 'https://writer-example.translate.goog/book/chapter.html?_x_tr_tl=bn');
        f.listeners[name]({target: {closest: () => f.links[0]}});
        assert.equal(new URL(f.links[0].getAttribute('href')).searchParams.get('_x_tr_tl'), 'hi');
    }
});

test('showing the source language does not replace the selected target', () => {
    const f = fixture();
    f.change('hi');
    f.change('en');
    assert.equal(new URL(f.state.href).searchParams.get('_x_tr_tl'), 'hi');
    assert.equal(new URL(f.links[0].getAttribute('href')).searchParams.get('_x_tr_tl'), 'hi');
});

test('detected source language is respected when source is auto', () => {
    const f = fixture({source: 'auto', detected: 'en'});
    f.change('hi');
    f.change('en');
    assert.equal(new URL(f.state.href).searchParams.get('_x_tr_tl'), 'hi');
});

test('links still preserve language if browser history updates are unavailable', () => {
    const f = fixture({failHistory: true});
    f.change('hi');
    assert.equal(new URL(f.links[0].getAttribute('href')).searchParams.get('_x_tr_tl'), 'hi');
});
