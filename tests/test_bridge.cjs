// Unit test UI event wiring without a real browser.
const assert = require('node:assert/strict'),
    vm = require('node:vm'),
    fs = require('node:fs'),
    path = require('node:path');
let enabled = false,
    targetTTL = '64',
    calls = [],
    nodes = new Map();
function node(id) {
    if (!nodes.has(id))
        nodes.set(id, {
            textContent: '',
            disabled: false,
            checked: false,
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
        if (cmd.endsWith(' setttl 128')) targetTTL = '128';
        if (cmd.endsWith(' setttl 255')) targetTTL = '255';
        if (cmd.endsWith(' setttl 64')) targetTTL = '64';
        const status =
            'enabled=' +
            Number(enabled) +
            '\nstate=' +
            (enabled ? 'active' : 'disabled') +
            '\nttl=' +
            targetTTL +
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
    assert.equal(node('headline').textContent, 'TTL rewriting');
    assert.equal(node('state').textContent, 'Off');
    assert.equal(node('ttl-select').value, '64');
    node('ttl-select').value = '128';
    await node('ttl-select').events.change();
    assert.equal(node('ttl-select').value, '128');
    assert(calls.some((c) => c.endsWith('setttl 128')));
    node('toggle').checked = true;
    await node('toggle').events.change();
    assert.equal(node('toggle').checked, true);
    assert.equal(node('toggle').attrs['aria-checked'], 'true');
    assert.equal(node('headline').textContent, 'TTL rewriting');
    assert.equal(node('state').textContent, 'Active');
    node('toggle').checked = false;
    await node('toggle').events.change();
    assert.equal(node('toggle').checked, false);
    assert.equal(node('toggle').attrs['aria-checked'], 'false');
    assert.equal(node('headline').textContent, 'TTL rewriting');
    assert(
        calls.every((c) =>
            c.startsWith('/system/bin/sh /data/adb/modules/ttlfix/bin/ttlfixctl.sh ') &&
            ['status', 'on', 'off', 'setttl 64', 'setttl 128', 'setttl 255'].some((action) => c.endsWith(' ' + action)),
        ),
    );
    console.log(
        'PASS: mocked KernelSU bridge, status parsing, toggle wiring and restricted actions',
    );
})().catch((e) => {
    console.error(e);
    process.exit(1);
});
