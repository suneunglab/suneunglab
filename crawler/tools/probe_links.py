"""진단 도구(B-15·B-16): 목록 페이지의 쪽 이동 단서·기관 선택값만 찾아 출력한다.
본문·첨부를 저장하지 않고, robots·5초 간격(C2·C3)을 지킨다. 결과는 Actions 로그에만 남는다.
사용: python crawler/tools/probe_links.py URL [URL ...]"""
import re, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from core import net

PAGE_RE = re.compile(r"""(?:href|onclick)\s*=\s*["']([^"']*(?:page|Page|PAGE|goPage|fn_link|fnPage)[^"']*)["']""")
VIEW_RE = re.compile(r"goView\('(\d+)', '(\d+)'")
OPT_RE = re.compile(r"""<option[^>]*value\s*=\s*["']([^"']*)["'][^>]*>\s*([^<]*교육부[^<]*)<""")
SEL_RE = re.compile(r"""<select[^>]*name\s*=\s*["']([^"']+)["']""")


def main(urls):
    s = net.session()
    rb, pol = net.Robots(s), net.Polite()
    for u in urls:
        ok, state = rb.allowed(u)
        print(f"\n== {u}\n robots={state} allowed={ok}")
        if not ok:
            continue
        pol.wait(u); html, err = net.fetch(s, u, ()); pol.done(u)
        if html is None:
            print(" fetch", err); continue
        views = VIEW_RE.findall(html)
        print(f" bytes={len(html)} goView={len(views)} first_ids={[b for _, b in views[:3]]}")
        cand = []
        for m in PAGE_RE.findall(html):
            m = m.strip()
            if m not in cand:
                cand.append(m)
        print(" page_candidates:", cand[:12])
        print(" selects:", sorted(set(SEL_RE.findall(html)))[:15])
        print(" moe_options:", OPT_RE.findall(html)[:5])
        ctx = [html[max(0, m.start() - 120):m.end() + 40].replace("\n", " ") for m in re.finditer("교육부", html)][:6]
        print(" moe_context:", ctx)


if __name__ == "__main__":
    main(sys.argv[1:])
