// 수집 공지(data/notices/{YYYY}/{MM}.jsonl, 크롤러 B-16) 읽기 — 2026-12-11 B-31(정시 모드 g3 화면)에서 신설.
// 화면에는 제목·기관·날짜·원문 링크만 쓴다(본문 재게시 없음, 05 C1). 기관 이름은 crawler/sources.yaml의 org_id → org.
import fs from 'node:fs';
import path from 'node:path';
import yaml from 'js-yaml';

const ROOT = path.resolve(process.cwd(), '..');
const NDIR = process.env.NOTICES_DIR || path.join(ROOT, 'data', 'notices');

function orgNames() {
  try {
    const src = yaml.load(fs.readFileSync(path.join(ROOT, 'crawler', 'sources.yaml'), 'utf8'));
    const list = Array.isArray(src) ? src : (src.sources ?? []);
    return Object.fromEntries(list.filter((s) => s.org_id && s.org).map((s) => [s.org_id, s.org]));
  } catch { return {}; }
}
export const ORG = orgNames();
// 대학 org_id(정시 모드 '대학 공지') — sources.yaml에서 이름이 '대학교'로 끝나는 기관
export const UNIV = new Set(Object.entries(ORG).filter(([, n]) => n.endsWith('대학교')).map(([k]) => k));

import { CATEGORIES } from './system.js';
export const CAT_LABEL = Object.fromEntries(CATEGORIES);   // 분류 이름은 수능 제도 페이지와 같게

let cache;
export function loadNotices() {
  if (cache) return cache;
  const out = [];
  if (fs.existsSync(NDIR)) {
    for (const y of fs.readdirSync(NDIR).sort()) {
      const yd = path.join(NDIR, y);
      if (!fs.statSync(yd).isDirectory()) continue;
      for (const f of fs.readdirSync(yd).filter((x) => x.endsWith('.jsonl')).sort()) {
        for (const line of fs.readFileSync(path.join(yd, f), 'utf8').split('\n')) {
          if (!line.trim()) continue;
          const n = JSON.parse(line);
          out.push({ id: n.id, org: ORG[n.org] ?? n.org, orgId: n.org, title: n.title, url: n.url, posted: n.posted, category: n.category,
            summary: n.summary ?? '', firstSeen: (n.first_seen ?? '').slice(0, 10), revised: Boolean(n.revised_at) });
        }
      }
    }
  }
  cache = out.sort((a, b) => (b.posted ?? '').localeCompare(a.posted ?? '') || (b.firstSeen ?? '').localeCompare(a.firstSeen ?? ''));
  return cache;
}

// 정시 모드 공지: 수능일(포함) 이후 ~ 기준일, 정시·결과 분류 또는 대학 입학처 공지. 최신순 n건.
export function regularNotices(since, until, n = 10) {
  return loadNotices()
    .filter((x) => x.posted && x.posted >= since && x.posted <= until)
    .filter((x) => x.category === 'regular' || x.category === 'result' || UNIV.has(x.orgId))
    .slice(0, n);
}

// 공개 수집 상태 줄(03 6절 4) — data/crawl_meta.json(크롤러 --meta): 마지막 수집 시각·대상 수·점검 필요 수만
export function crawlMeta() {
  const p = path.join(NDIR, '..', 'crawl_meta.json');
  try { return JSON.parse(fs.readFileSync(p, 'utf8')); } catch { return null; }
}

// '새 글' = 기준일 기준 최근 n일 안에 처음 수집한 공지(빌드 시점 판정, 03 6절)
export const NEW_DAYS = 3;
export function isNew(n, today) {
  if (!n.firstSeen) return false;
  const d = (Date.parse(today) - Date.parse(n.firstSeen)) / 86400000;
  return d >= 0 && d < NEW_DAYS;
}
