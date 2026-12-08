// 빌드 뒤 처리(B-27, 2026-12-08, 02 사이트맵 5절): dist/의 HTML을 읽어 sitemap.xml을 만든다.
// 넣는 것 = 색인 페이지만: <html data-page-noindex>(페이지 noindex — 검색·봇 안내·404·콘텐츠 없는 날 등)는 뺀다.
// 사이트 전체 noindex(SITE.index=false, 소프트 오픈 전)와는 별개로 목록을 미리 만들어 둔다(열 때 바로 씀).
// 출력: 쪽수만.
import fs from 'node:fs';
import path from 'node:path';
import { SITE } from '../src/lib/site.js';

const DIST = path.resolve(process.argv[2] || 'dist');
const pages = [];
(function walk(dir) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) { if (!['pagefind', '_astro'].includes(e.name)) walk(p); continue; }
    if (e.name !== 'index.html') continue;
    const html = fs.readFileSync(p, 'utf8');
    if (/<html[^>]*\sdata-page-noindex/.test(html)) continue;
    const rel = path.relative(DIST, path.dirname(p)).split(path.sep).join('/');
    pages.push(rel ? `/${rel}/` : '/');
  }
})(DIST);
pages.sort();
const xml = `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${pages.map((u) => `  <url><loc>${SITE.url}${encodeURI(u)}</loc></url>`).join('\n')}\n</urlset>\n`;
fs.writeFileSync(path.join(DIST, 'sitemap.xml'), xml);
console.log(`sitemap.xml: ${pages.length}쪽`);
