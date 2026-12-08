// 트랙 RSS `/g1/feed.xml`·`/g2/feed.xml`·`/g3/feed.xml`(02 사이트맵 A2, 결정 8) — 2026-12-08 B-27.
// 주소는 트랙 슬롯 기준이라 학년이 바뀌어도 구독이 이어진다. 항목 = 그 슬롯의 오늘 코호트가 게시한 학습(최근 20일, 새것부터).
// 항목에는 페이지 링크와 과목 목록만 넣는다(본문·문제 글자 미포함 — 사이트에서 읽게 한다).
import { SITE } from '../../lib/site.js';
import { kstToday, slotsOn } from '../../lib/tracks.js';
import { listLessons, SUBJECTS } from '../../lib/content.js';
import { gradeOf } from '../../lib/calendar.js';

export function getStaticPaths() {
  return ['g1', 'g2', 'g3'].map((track) => ({ params: { track } }));
}
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const rfc822 = (d) => new Date(`${d}T06:00:00+09:00`).toUTCString();   // 매일 06:00 전후 발송(07 1절)
const NAME = Object.fromEntries(SUBJECTS.map(([k, v]) => [k, v]));

export function GET({ params }) {
  const g = Number(params.track.slice(1));
  const s = slotsOn(kstToday())[g - 1];
  const items = s.active
    ? listLessons(s.cohort).slice(-20).reverse().map((d) => {
        const gg = gradeOf(Number(s.cohort), d.date);
        const url = `${SITE.url}/g${gg}/${s.cohort}/${d.date}/`;
        const subj = (d.subjects || []).map((x) => NAME[x.subject] ?? x.subject).join('·');
        return `<item><title>${esc(`고${gg} · ${s.cohort} 수능 ${d.date} 오늘의 학습`)}</title><link>${url}</link><guid isPermaLink="true">${url}</guid><pubDate>${rfc822(d.date)}</pubDate><description>${esc(`${subj} 핵심 개념과 연습문제`)}</description></item>`;
      })
    : [];
  const title = s.active ? `${SITE.name} ${s.label}` : `${SITE.name} 고${g} 트랙`;
  const desc = s.active ? `${s.label} 트랙 — 매일 6과목 핵심 개념과 연습문제` : `고${g} 트랙은 ${s.start}에 시작합니다`;
  const body = `<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel><title>${esc(title)}</title><link>${SITE.url}/g${g}/</link><atom:link href="${SITE.url}/g${g}/feed.xml" rel="self" type="application/rss+xml"/><description>${esc(desc)}</description><language>ko</language>${items.join('')}</channel></rss>\n`;
  return new Response(body, { headers: { 'Content-Type': 'application/rss+xml; charset=utf-8' } });
}
