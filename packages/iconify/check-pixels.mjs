// Draws every icon three ways and compares pixels: the source file, Iconify's inline SVG (its Vue,
// Svelte and React components) and its CSS (Tailwind, UnoCSS), on a light and a dark page. Fails on any difference it cannot explain.
// Usage: node check-pixels.mjs [report.json]. CHROMIUM names the browser when it is not on the usual path.
import {existsSync, readFileSync, writeFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {getIconData, iconToHTML, iconToSVG, replaceIDs} from '@iconify/utils';
import {getIconsCSSData} from '@iconify/utils/lib/css/icons';
import {chromium} from 'playwright-core';

const read = path => readFileSync(fileURLToPath(new URL(`../../${path}`, import.meta.url)), 'utf8');
const manifest = JSON.parse(read('manifest.json'));
const sets = {monochrome: JSON.parse(read('work/packages/iconify/icons.json')), color: JSON.parse(read('work/packages/iconify/color/icons.json'))};
const pages = {light: {background: '#ffffff', ink: '#000000'}, dark: {background: '#10131a', ink: '#ffb000'}};
const CELL = 96, COLUMNS = 16, BATCH = 160;
const LIMIT = 24; // Per channel, of 255.
const EDGE = {pixels: 40, difference: 80};

const icons = [];
for (const [id, entry] of Object.entries(manifest.icons)) {
  for (const [artwork, files] of Object.entries({'': entry, ...entry.artworks})) {
    const name = artwork ? `${id}-${artwork}` : id;
    if (files.monochrome) icons.push({style: 'monochrome', name, file: files.monochrome});
    if (files.color) icons.push({style: 'color', name, file: files.color});
    for (const [theme, file] of Object.entries(files.color && entry.colorThemes?.[artwork || 'icon'] || {})) icons.push({style: 'color', name: `${name}-${theme}`, file});
  }
}

const size = ({width, height}) => {
  const scale = (CELL - 8) / Math.max(width, height);
  return {width: Math.max(1, Math.round(width * scale)), height: Math.max(1, Math.round(height * scale))};
};
const draw = {
  source(icon, box, {ink}) {
    const svg = read(`assets/${icon.file}`).replace(/<svg\b([^>]*)>/, (_, attributes) =>
      `<svg${attributes.replace(/\s(?:width|height)="[^"]*"/g, '')} width="${box.width}" height="${box.height}" color="${ink}">`);
    return `<img src="data:image/svg+xml;base64,${Buffer.from(svg).toString('base64')}" width="${box.width}" height="${box.height}">`;
  },
  svg(icon, box) {
    const {attributes, body} = iconToSVG(getIconData(sets[icon.style], icon.name));
    return iconToHTML(replaceIDs(body), {...attributes, ...box});
  },
  css(icon, box) {
    const {css, common} = getIconsCSSData(sets[icon.style], [icon.name], {iconSelector: '.icon'});
    const rules = {...common.rules, ...css[0].rules, width: `${box.width}px`, height: `${box.height}px`};
    return `<span style="${Object.entries(rules).map(([key, value]) => `${key}:${value.replaceAll('"', '&quot;')}`).join(';')}"></span>`;
  },
};

const executablePath = [process.env.CHROMIUM, '/usr/bin/chromium-browser', '/usr/bin/chromium', '/usr/bin/google-chrome'].find(path => path && existsSync(path));
const browser = await chromium.launch({executablePath});
const differences = [];
try {
  const shoot = async (cells, {background, ink}) => {
    const page = await browser.newPage({viewport: {width: CELL * COLUMNS, height: CELL * Math.ceil(cells.length / COLUMNS)}});
    await page.setContent(`<style>body{margin:0;display:grid;grid-template-columns:repeat(${COLUMNS},${CELL}px);grid-auto-rows:${CELL}px;background:${background};color:${ink}}div{overflow:hidden}svg,img,span{display:block!important}</style>${cells.map(cell => `<div>${cell}</div>`).join('')}`);
    await page.evaluate(() => Promise.all([...document.images].map(image => image.decode())));
    const image = await page.screenshot();
    await page.close();
    return image.toString('base64');
  };
  const comparer = await browser.newPage();
  const compare = (before, after, count) => comparer.evaluate(async ({images, count, CELL, COLUMNS, LIMIT}) => {
    const [a, b] = await Promise.all(images.map(async data => {
      const bitmap = await createImageBitmap(await (await fetch(`data:image/png;base64,${data}`)).blob());
      const context = new OffscreenCanvas(bitmap.width, bitmap.height).getContext('2d');
      context.drawImage(bitmap, 0, 0);
      return context.getImageData(0, 0, bitmap.width, bitmap.height);
    }));
    return Array.from({length: count}, (_, index) => {
      let changed = 0, most = 0;
      const x0 = index % COLUMNS * CELL, y0 = Math.floor(index / COLUMNS) * CELL;
      for (let y = y0; y < y0 + CELL; y++) for (let x = x0; x < x0 + CELL; x++) {
        const at = (y * a.width + x) * 4;
        const difference = Math.max(...[0, 1, 2].map(channel => Math.abs(a.data[at + channel] - b.data[at + channel])));
        most = Math.max(most, difference);
        if (difference > LIMIT) changed++;
      }
      return {changed, most};
    });
  }, {images: [before, after], count, CELL, COLUMNS, LIMIT});
  const batches = Array.from({length: Math.ceil(icons.length / BATCH)}, (_, index) => icons.slice(index * BATCH, (index + 1) * BATCH));
  for (const batch of batches) {
    const boxes = batch.map(icon => size(getIconData(sets[icon.style], icon.name)));
    for (const [theme, colours] of Object.entries(pages)) {
      const [source, svg, css] = await Promise.all(Object.values(draw).map(render => shoot(batch.map((icon, index) => render(icon, boxes[index], colours)), colours)));
      for (const [path, image] of Object.entries({svg, css})) {
        (await compare(source, image, batch.length)).forEach((result, index) => {
          if (!result.changed) return;
          const icon = batch[index], {body} = getIconData(sets[icon.style], icon.name);
          // A CSS image cannot see the text colour, so partly text-coloured logos use black there.
          const reason = path === 'css' && theme === 'dark' && body.includes('currentcolor') ? 'text colour is black in CSS'
            // Files with fixed greys now follow the text colour; black ink on white must still match.
            : icon.style === 'monochrome' && theme === 'dark' && !read(`assets/${icon.file}`).includes('currentColor') ? 'follows the text colour'
            // Chromium smooths a mask's edges separately from the drawing's.
            : path === 'css' && result.changed <= EDGE.pixels && result.most <= EDGE.difference ? 'edge smoothing' : undefined;
          differences.push({icon: `${sets[icon.style].prefix}:${icon.name}`, path, theme, ...result, reason: reason ?? 'UNEXPECTED'});
        });
      }
    }
  }
} finally {
  await browser.close();
}
if (process.argv[2]) writeFileSync(process.argv[2], `${JSON.stringify(differences, null, 1)}\n`);
console.log(`Compared ${icons.length} icons with their source files, as SVG and as CSS, on light and dark.`);
for (const reason of new Set(differences.map(item => item.reason))) {
  const found = differences.filter(item => item.reason === reason);
  console.log(`${reason}: ${[...new Set(found.map(item => `${item.icon} (${item.path})`))].join(', ')}`);
}
if (differences.some(item => item.reason === 'UNEXPECTED')) process.exitCode = 1;
