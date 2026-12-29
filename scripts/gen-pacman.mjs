import fs from 'node:fs';
import { JSDOM } from 'jsdom';

const owner = process.env.OWNER;
const token = process.env.GH_TOKEN;
if (!owner) {
  console.error('OWNER env var is required');
  process.exit(1);
}

const headers = {
  'User-Agent': 'pacman-contribution-graph',
  ...(token ? { Authorization: `Bearer ${token}` } : {}),
};

const query = `
  query($login: String!) {
    user(login: $login) {
      contributionsCollection {
        contributionCalendar {
          totalContributions
          weeks {
            contributionDays {
              date
              contributionCount
              contributionLevel
              weekday
            }
          }
        }
      }
    }
  }
`;

const res = await fetch('https://api.github.com/graphql', {
  method: 'POST',
  headers: { ...headers, 'Content-Type': 'application/json' },
  body: JSON.stringify({ query, variables: { login: owner } }),
});
if (!res.ok) {
  console.error('GraphQL request failed', res.status, await res.text());
  process.exit(1);
}
const json = await res.json();
const calendar =
  json?.data?.user?.contributionsCollection?.contributionCalendar;
if (!calendar) {
  console.error('No contribution calendar in response', JSON.stringify(json));
  process.exit(1);
}

const levelMap = {
  NONE: 0,
  FIRST_QUARTILE: 1,
  SECOND_QUARTILE: 2,
  THIRD_QUARTILE: 3,
  FOURTH_QUARTILE: 4,
};

const weeks = calendar.weeks.map((week) => ({
  contributionDays: week.contributionDays.map((day) => ({
    date: day.date,
    contributionCount: day.contributionCount,
    contributionLevel: levelMap[day.contributionLevel] ?? 0,
    weekday: day.weekday,
  })),
}));

const dom = new JSDOM('<!DOCTYPE html><html><body><canvas id="c"></canvas></body></html>');
globalThis.window = dom.window;
globalThis.self = dom.window;
globalThis.document = dom.window.document;
globalThis.navigator = dom.window.navigator;
const { PacmanRenderer } = await import('pacman-contribution-graph');
const canvas = dom.window.document.getElementById('c');

// Force the renderer to emit SVG — the library picks SVG when the canvas
// element has an `id` attribute and `outputFormat: 'svg'` is passed.
canvas.setAttribute('id', 'pacman-canvas');

const renderer = new PacmanRenderer({
  canvas,
  contributionData: weeks,
  platform: 'github',
  outputFormat: 'svg',
  gameSpeed: 1,
  enableSounds: false,
});

await renderer.start();

const svg = renderer.getSVG?.() ?? canvas.outerHTML;
if (!svg || !svg.includes('<svg')) {
  console.error('Renderer did not produce SVG output');
  process.exit(1);
}

fs.mkdirSync('dist', { recursive: true });
fs.writeFileSync('dist/pacman.svg', svg);
console.log(
  `Wrote dist/pacman.svg (${svg.length} bytes, ${calendar.totalContributions} contributions for ${owner})`,
);
