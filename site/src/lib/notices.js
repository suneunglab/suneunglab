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

export const CAT_LABEL = { schedule: '일정', early: '수시', regular: '정시', mock: '학력평가', policy: '제도', result: '결과', etc: '기타' };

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
          out.push({ id: n.id, org: ORG[n.org] ?? n.org, orgId: n.org, title: n.title, url: n.url, posted: n.posted, category: n.category });
        }
      }
    }
  }
  cache = out.sort((a, b) => (b.posted ?? '').localeCompare(a.posted ?? ''));
  return cache;
}

// 정시 모드 공지: 수능일(포함) 이후 ~ 기준일, 정시·결과 분류 또는 대학 입학처 공지. 최신순 n건.
export function regularNotices(since, until, n = 10) {
  return loadNotices()
    .filter((x) => x.posted && x.posted >= since && x.posted <= until)
    .filter((x) => x.category === 'regular' || x.category === 'result' || UNIV.has(x.orgId))
    .slice(0, n);
}
