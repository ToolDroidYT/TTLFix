// Unit test UI event wiring without a real browser.
const assert = require('node:assert/strict'),
    vm = require('node:vm'),
    fs = require('node:fs'),
    path = require('node:path');
let enabled = false,
    calls = [],
    nodes = new Map();
function node(id) {
    if (!nodes.has(id))
        nodes.set(id, {
            textContent: '',
            disabled: false,
            dataset: {},
            attrs: {},
            events: {},
            setAttribute(k, v) {
                this.attrs[k] = v;
            },
            addEventListener(k, v) {
                this.events[k] = v;
            },
        });
    return nodes.get(id);
}
const context = {
    document: { getElementById: node, addEventListener() {} },
    setTimeout,
    clearTimeout,
    setInterval() {},
    Date,
    console,
};
context.window = context;
context.ksu = {
    exec(cmd, opts, callback) {
        calls.push(cmd);
        if (cmd.endsWith(' on')) enabled = true;
        if (cmd.endsWith(' off')) enabled = false;
        const status =
            'enabled=' +
            Number(enabled) +
            '\nstate=' +
            (enabled ? 'active' : 'disabled') +
            '\nupstream=wlan0\nattached=' +
            (enabled ? 'yes' : 'no') +
            '\ndetail=Test\nservice=running\nselinux=Enforcing\n';
        setTimeout(() => context[callback](0, status, ''), 1);
    },
};
const pause = () => new Promise((r) => setTimeout(r, 25));
(async () => {
    vm.runInNewContext(
        fs.readFileSync(path.join(__dirname, '../webroot/app.js'), 'utf8'),
        context,
    );
    await pause();
    assert.equal(node('headline').textContent, 'TTL rewriting off');
    await node('toggle').events.click();
    assert.equal(node('toggle').attrs['aria-checked'], 'true');
    assert.equal(node('headline').textContent, 'TTL rewriting active');
    await node('toggle').events.click();
    assert.equal(node('toggle').attrs['aria-checked'], 'false');
    assert.equal(node('headline').textContent, 'TTL rewriting off');
    assert(
        calls.every((c) =>
            /^\/system\/bin\/sh \/data\/adb\/modules\/ttlfix\/bin\/ttlfixctl.sh (status|on|off)$/.test(
                c,
            ),
        ),
    );
    console.log(
        'PASS: mocked KernelSU bridge, status parsing, toggle wiring and restricted actions',
    );
})().catch((e) => {
    console.error(e);
    process.exit(1);
});
