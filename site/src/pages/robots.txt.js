// robots.txt(02 사이트맵 5절) — /search/만 막고 나머지는 허용(noindex는 메타 태그). 2026-12-08 B-27.
import { SITE } from '../lib/site.js';
export function GET() {
  const body = ['User-agent: *', 'Disallow: /search/', '', `Sitemap: ${SITE.url}/sitemap.xml`, ''].join('\n');
  return new Response(body, { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
}
