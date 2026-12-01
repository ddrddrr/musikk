// Takes the chapter 6 screenshots of the running app. run.sh starts the app and passes:
//   IDS_FILE      the IDs that seed.py wrote
//   SHOTS_OUT     the folder for the PNG files
//   FRIENDS_CMD   the command that marks the Friends as playing again
//   NOTIFICATIONS_CMD   the command that writes the Notifications of the User
//   BASE_URL      the address of the Frontend
// usage: node shots.js [name ...]   (no names takes all of them)
const { chromium } = require("playwright");
const { execSync } = require("child_process");
const fs = require("fs");
const path = require("path");

const IDS = JSON.parse(fs.readFileSync(process.env.IDS_FILE, "utf8"));
const OUT = process.env.SHOTS_OUT;
const BASE = process.env.BASE_URL;

// one window size for every full-window shot, at twice the pixels for print
const W = 1440;
const H = 900;
const MAC_CHROME_UA =
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36";
// the second tab of the running example runs on another computer, so its device name says Windows
const WIN_CHROME_UA =
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36";

async function newContext(browser, { ua = MAC_CHROME_UA, width = W, height = H } = {}) {
    return browser.newContext({
        viewport: { width, height },
        deviceScaleFactor: 2,
        userAgent: ua,
        colorScheme: "light",
    });
}

async function login(context, email) {
    const page = await context.newPage();
    page.on("pageerror", (e) => console.log(`[page error] ${e.message}`));
    await page.goto(`${BASE}/login`);
    await page.locator('input[name="email"], input[type="email"]').first().fill(email);
    await page.locator('input[type="password"]').first().fill(IDS.password);
    await page.locator('button[type="submit"]').first().click();
    await page.waitForURL((u) => !u.pathname.startsWith("/login"), { timeout: 15000 });
    return page;
}

async function shot(target, name, opts = {}) {
    const file = path.join(OUT, `${name}.png`);
    await target.screenshot({ path: file, ...opts });
    console.log("saved", file);
}

// in-app navigation through React Router, because a page load would stop the audio
async function navigate(page, to) {
    await page.evaluate((p) => {
        window.history.pushState({}, "", p);
        window.dispatchEvent(new PopStateEvent("popstate"));
    }, to);
}

// plays "Paper Boats" of the running example Album and waits until the audio runs
async function playPaperBoats(page) {
    await page.goto(`${BASE}/collection/${IDS.album}`);
    const row = page
        .getByRole("listitem")
        .filter({ has: page.locator(`a[href="/collection/${IDS.album}/songs/${IDS.paper_boats_song}/comments"]`) })
        .first();
    await row.locator('button[aria-label="Play"]').click();
    await page.locator('button[aria-label="Pause"]').first().waitFor({ timeout: 20000 });
}

// moves the mouse to an empty spot, so no button shows its hover state or tooltip
async function settle(page) {
    await page.mouse.move(W / 2, H - 140);
    await page.waitForTimeout(1200);
}

function refreshFriends() {
    // the Friends count as playing only until their Songs end, so their state is written again before the shots
    execSync(process.env.FRIENDS_CMD, { stdio: "ignore" });
}

async function clipOf(locators, pad) {
    const boxes = [];
    for (const loc of locators) boxes.push(await loc.boundingBox());
    const x = Math.max(0, Math.min(...boxes.map((b) => b.x)) - pad);
    const y = Math.max(0, Math.min(...boxes.map((b) => b.y)) - pad);
    const right = Math.max(...boxes.map((b) => b.x + b.width)) + pad;
    const bottom = Math.max(...boxes.map((b) => b.y + b.height)) + pad;
    return { x, y, width: right - x, height: bottom - y };
}

const SHOTS = {
    // the User plays "Paper Boats" and moves through the main views of the app
    async user_windows(browser) {
        refreshFriends();
        const ctx = await newContext(browser);
        const page = await login(ctx, IDS.user);
        await playPaperBoats(page);
        await page.waitForTimeout(15000);

        await navigate(page, `/collection/${IDS.album}/songs/${IDS.paper_boats_song}/comments`);
        await page.getByText("Comments on").waitFor();
        await page.waitForTimeout(1500);
        // the list of Comments opens at its end, so it goes back to the first Comment
        await page.getByText("The guitar at the start").first().evaluate((el) => {
            let node = el.parentElement;
            while (node && node.scrollHeight <= node.clientHeight + 1) node = node.parentElement;
            if (node) node.scrollTop = 0;
        });
        await settle(page);
        await shot(page, "main_screen");

        await navigate(page, "/");
        await page.getByText("New Albums").waitFor();
        await settle(page);
        await shot(page, "home_window");

        await navigate(page, "/feed");
        await page.getByRole("tab", { name: "Friends" }).click();
        await page.getByText("This album got me through a long week").waitFor();
        await page.getByText("Load replies").first().click();
        await page.getByText("Garden Songs by Night Garden").waitFor();
        await settle(page);
        await shot(page, "feed_window");

        await navigate(page, `/chats/${IDS.chat}`);
        await page.getByText("Playing it now, the intro is lovely").waitFor();
        await settle(page);
        await shot(page, "chat_window");

        await navigate(page, `/collection/${IDS.album}`);
        // the layout closes the Queue when the route changes, so the click waits until the Album view is there
        await page.getByText("Songs •").first().waitFor();
        await page.waitForTimeout(1000);
        await page.locator('button[aria-label="Queue"]').click();
        await page.getByText("Clear Queue").waitFor();
        await settle(page);
        await page.getByText("Clear Queue").waitFor({ timeout: 2000 });
        await shot(page, "queue_window");
        await ctx.close();
    },

    // the search window under the header button, with its real 500 px limit
    async search_window(browser) {
        const ctx = await newContext(browser, { width: 1280, height: 800 });
        const page = await login(ctx, IDS.user);
        const button = page.getByRole("button", { name: "Lookin' for something?" });
        await button.click();
        const pop = page.locator(".w-\\[350px\\]").first();
        await pop.locator("input").fill("night");
        await pop.getByText("Albums", { exact: true }).waitFor();
        await page.waitForTimeout(1500);
        await page.mouse.move(1270, 790);
        await shot(page, "search_window", { clip: await clipOf([pop, button], 8) });
        await ctx.close();
    },

    // the upload page of the Artist with three Songs: ready, processing, and failed
    async upload_window(browser) {
        const ctx = await newContext(browser);
        const page = await login(ctx, IDS.artist);
        await page.goto(`${BASE}/upload/${IDS.upload_draft}`);
        await page.getByText("1 of 3 songs ready", { exact: false }).waitFor();
        await page.mouse.move(W - 5, H - 5);
        await page.waitForTimeout(1000);
        await shot(page, "upload_window");
        await ctx.close();
    },

    // the Devices list of the first tab, while a second tab of the same User is open
    async devices_list(browser) {
        const first = await newContext(browser, { width: 1280, height: 800 });
        const second = await newContext(browser, { width: 1280, height: 800, ua: WIN_CHROME_UA });
        const page = await login(first, IDS.user);
        await playPaperBoats(page);
        const other = await login(second, IDS.user);
        await other.goto(`${BASE}/`);
        await page.waitForTimeout(4000);
        await page.mouse.move(640, 300);
        const button = page.locator('button[aria-label="Devices"]');
        await button.click();
        const menu = page.locator('[role="menu"]');
        await menu.waitFor();
        await page.waitForTimeout(600);
        await shot(page, "devices_list", { clip: await clipOf([menu, button], 16) });
        await first.close();
        await second.close();
    },

    // the open Notifications under the header button, with a Reply, a Chat message, and a new Follower
    async notifications_window(browser) {
        // the Notifications are written only now, so the shots before this one show no unread count
        execSync(process.env.NOTIFICATIONS_CMD, { stdio: "ignore" });
        const ctx = await newContext(browser, { width: 1280, height: 800 });
        const page = await login(ctx, IDS.user);
        const button = page.locator('button[aria-label="Notifications"]');
        await button.click();
        const pop = page.locator('[data-slot="popover-content"]').first();
        await pop.getByText("New Follower: nightowl").waitFor();
        // the list scrolls after 384 px, which cuts the third card in half, so the shot lifts that limit
        await pop.locator(".max-h-96").evaluate((el) => (el.style.maxHeight = "none"));
        await page.waitForTimeout(800);
        await page.mouse.move(1270, 790);
        await page.waitForTimeout(600);
        await shot(page, "notifications_window", { clip: await clipOf([pop, button], 8) });
        await ctx.close();
    },
};

(async () => {
    const names = process.argv.slice(2).length ? process.argv.slice(2) : Object.keys(SHOTS);
    // Google Chrome and not the Chromium of Playwright, because only Chrome plays the AAC audio
    const browser = await chromium.launch({
        channel: "chrome",
        headless: true,
        args: ["--autoplay-policy=no-user-gesture-required", "--mute-audio"],
    });
    try {
        for (const name of names) {
            if (!SHOTS[name]) throw new Error(`unknown shot ${name}`);
            console.log("==", name);
            await SHOTS[name](browser);
        }
    } finally {
        await browser.close();
    }
})().catch((e) => {
    console.error(e);
    process.exit(1);
});
