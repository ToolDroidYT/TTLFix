const { chromium } = require('playwright');
const { pathToFileURL } = require('url');
const path = require('path');
(async () => {
    const browser = await chromium.launch({
        executablePath: process.env.CHROMIUM_PATH || undefined,
        headless: true,
        args: ['--no-sandbox'],
    });
    try {
        const page = await browser.newPage({
            viewport: { width: 390, height: 844 },
            deviceScaleFactor: 1,
        });
        let errors = [];
        page.on('pageerror', (e) => errors.push(e.message));
        await page.addInitScript(() => {
            let enabled = false;
            let target = 64;
            window.ksu = {
                exec(command, opts, callback) {
                    if (command.endsWith(' on')) enabled = true;
                    if (command.endsWith(' off')) enabled = false;
                    const match = command.match(/ setttl (64|128|255)$/);
                    if (match) target = Number(match[1]);
                    const status =
                        'enabled=' +
                        Number(enabled) +
                        '\nstate=' +
                        (enabled ? 'active' : 'disabled') +
                        '\nttl=' +
                        target +
                        '\nupstream=wlan0\nattached=' +
                        (enabled ? 'yes' : 'no') +
                        '\ndetail=Test status\nservice=running\nselinux=Enforcing\n';
                    setTimeout(() => window[callback]?.(0, status, ''), 15);
                },
            };
        });
        await page.goto(
            pathToFileURL(path.resolve(__dirname, '../webroot/index.html'))
                .href,
        );
        await page
            .locator('#headline')
            .getByText('TTL rewriting')
            .waitFor();
        await page.getByRole('switch').click();
        await page
            .locator('#headline')
            .getByText('TTL rewriting')
            .waitFor();
        if (
            (await page.getByRole('switch').getAttribute('aria-checked')) !==
            'true'
        )
            throw Error('Toggle did not enable');
        await page.locator('#ttl-select').selectOption('128');
        if ((await page.locator('#ttl-select').inputValue()) !== '128')
            throw Error('Target TTL did not update');
        await page.screenshot({
            path: path.resolve(__dirname, '../../ttlfix-preview.png'),
            fullPage: true,
        });
        await page.getByRole('switch').click();
        await page
            .locator('#headline')
            .getByText('TTL rewriting')
            .waitFor();
        if (
            await page.evaluate(
                () => document.documentElement.scrollWidth > innerWidth,
            )
        )
            throw Error('Horizontal overflow');
        if (errors.length) throw Error(errors.join('; '));
        console.log(
            'PASS: mobile UI, mocked native bridge, off/on/off, no horizontal overflow or JS errors',
        );
    } finally {
        await browser.close();
    }
})().catch((e) => {
    console.error(e);
    process.exit(1);
});
