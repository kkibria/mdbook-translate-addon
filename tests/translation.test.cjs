const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const test = require('node:test');
const script = fs.readFileSync(path.join(__dirname, '../src/mdbook_translate_addon/assets/translation.js'), 'utf8');

for (const [hostname, marker, hidden] of [
    ['writer-github-io.translate.goog', false, true],
    ['translate.google.com', false, true],
    ['writer.github.io', true, true],
    ['writer.github.io', false, false],
    ['localhost', false, false],
    ['translate.goog.example.org', false, false],
    ['nottranslate.goog', false, false],
]) {
    for (const readyState of ['loading', 'complete']) {
        test(`${hostname}, Google marker=${marker}, DOM=${readyState}`, () => {
            let onReady;
            const links = [0, 1].map(() => {
                const properties = {display: 'none'};
                return {hidden: true, properties, style: {
                    setProperty: (key, value) => { properties[key] = value; },
                    removeProperty: (key) => { delete properties[key]; },
                }};
            });
            vm.runInNewContext(script, {
                window: {location: {hostname}},
                document: {readyState,
                    querySelector: () => marker ? {} : null,
                    querySelectorAll: (selector) => selector === "[data-mdbook-translate]" ? links : [],
                    addEventListener: (event, callback) => { onReady = callback; },
                },
            });
            if (onReady) onReady();
            for (const link of links) {
                assert.equal(link.hidden, hidden);
                assert.equal(link.properties.display, hidden ? 'none' : undefined);
            }
        });
    }
}

test('a chapter with no translation link does not fail', () => {
    vm.runInNewContext(script, {
        window: {location: {hostname: 'writer.github.io'}},
        document: {readyState: 'complete', querySelector: () => null, querySelectorAll: () => []},
    });
});


test('static contents fold controls toggle without regenerating chapter links', () => {
    let onClick;
    let toggled;
    const item = {classList: {toggle: (name) => { toggled = name; }}};
    const control = {
        addEventListener: (name, handler) => { assert.equal(name, 'click'); onClick = handler; },
        closest: () => item,
    };
    vm.runInNewContext(script, {
        window: {location: {hostname: 'writer.example'}},
        document: {
            readyState: 'complete', querySelector: () => null,
            querySelectorAll: (selector) => selector.includes('chapter-fold-toggle') ? [control] : [],
        },
    });
    let prevented = false;
    onClick({preventDefault: () => { prevented = true; }});
    assert.equal(toggled, 'expanded');
    assert.equal(prevented, true);
});
