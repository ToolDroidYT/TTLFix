'use strict';
const $ = (id) => document.getElementById(id);
const ctl = '/system/bin/sh /data/adb/modules/ttlfix/bin/ttlfixctl.sh';
let seq = 0,
    busy = false,
    enabled = false;
function run(action) {
    if (
        !['status', 'on', 'off'].includes(action) &&
        !/^setttl (64|128|255)$/.test(action)
    )
        return Promise.reject(new Error('Invalid action'));
    if (!window.ksu || typeof window.ksu.exec !== 'function')
        return Promise.reject(new Error('Open this page in KernelSU Manager.'));
    return new Promise((resolve, reject) => {
        const callback = '__ttlfix_' + Date.now() + '_' + ++seq;
        const timeout = setTimeout(() => {
            delete window[callback];
            reject(new Error('KernelSU request timed out'));
        }, 12000);
        window[callback] = (code, stdout, stderr) => {
            clearTimeout(timeout);
            delete window[callback];
            Number(code) === 0 ?
                resolve(String(stdout || ''))
            :   reject(new Error(String(stderr || stdout || 'Command failed')));
        };
        try {
            window.ksu.exec(ctl + ' ' + action, '{}', callback);
        } catch (e) {
            clearTimeout(timeout);
            delete window[callback];
            reject(e);
        }
    });
}
function parse(raw) {
    const out = Object.create(null);
    for (const line of raw.split(/\r?\n/)) {
        const pos = line.indexOf('=');
        if (pos > 0) out[line.slice(0, pos)] = line.slice(pos + 1);
    }
    return out;
}
function render(s) {
    enabled = s.enabled === '1';
    const state = s.service === 'stopped' ? 'error' : s.state || 'waiting';
    const labels = {
        active: ['Active', 'TTL rewriting'],
        disabled: ['Off', 'TTL rewriting'],
        waiting: ['Waiting', 'TTL rewriting'],
        conflict: ['Conflict', 'TTL rewriting'],
        error: ['Attention', 'TTL rewriting'],
    };
    const [label, headline] = labels[state] || labels.error;
    $('hero').dataset.state = state;
    $('state').textContent = label;
    $('headline').textContent = headline;
    $('detail').textContent =
        s.service === 'stopped' ?
            'Background service is stopped. Reboot after installing.'
        :   s.detail || 'Waiting for status.';
    $('upstream').textContent =
        s.upstream && s.upstream !== '-' ? s.upstream : 'Not detected';
    $('attached').textContent =
        s.attached === 'yes' ? 'Attached'
        : s.attached === 'unknown' ? 'Unconfirmed'
        : 'Not attached';
    $('service').textContent = s.service === 'running' ? 'Running' : 'Stopped';
    $('selinux').textContent = s.selinux || 'Unknown';
    $('toggle').checked = enabled;
    $('toggle').setAttribute('aria-checked', String(enabled));
    $('ttl-select').value = ['64', '128', '255'].includes(s.ttl) ? s.ttl : '64';
}
function error(e) {
    $('hero').dataset.state = 'error';
    $('state').textContent = 'Unavailable';
    $('headline').textContent = 'TTL rewriting';
    $('detail').textContent = e.message;
    $('toggle').disabled = true;
    $('ttl-select').disabled = true;
}
async function refresh() {
    if (busy) return;
    busy = true;
    $('refresh').disabled = true;
    try {
        render(parse(await run('status')));
        $('toggle').disabled = false;
        $('ttl-select').disabled = false;
    } catch (e) {
        error(e);
    } finally {
        busy = false;
        $('refresh').disabled = false;
    }
}
$('refresh').addEventListener('click', refresh);
$('toggle').addEventListener('change', async () => {
    if (busy) return;
    const nextEnabled = $('toggle').checked;
    busy = true;
    $('toggle').disabled = true;
    try {
        await run(nextEnabled ? 'on' : 'off');
        render(parse(await run('status')));
        $('detail').textContent =
            'Preference saved. Applying within a few seconds…';
        $('toggle').disabled = false;
    } catch (e) {
        error(e);
    } finally {
        busy = false;
    }
});
$('ttl-select').addEventListener('change', async () => {
    if (busy) return;
    const target = $('ttl-select').value;
    if (!['64', '128', '255'].includes(target)) return;
    busy = true;
    $('ttl-select').disabled = true;
    try {
        await run('setttl ' + target);
        render(parse(await run('status')));
        $('detail').textContent =
            'Target saved. Applying within a few seconds…';
        $('toggle').disabled = false;
        $('ttl-select').disabled = false;
    } catch (e) {
        error(e);
    } finally {
        busy = false;
    }
});
refresh();
setInterval(refresh, 3000);
document.addEventListener('visibilitychange', () => {
    if (!document.hidden) refresh();
});
