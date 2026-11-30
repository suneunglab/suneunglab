"""진단 도구(73행 교육청 2차): 첫 화면에서 '보도자료·공지사항·학력평가' 메뉴 링크(메뉴 이름·주소)만 찾아 출력한다.
본문·게시글 제목은 출력하지 않는다. robots·5초 간격을 지키고 저장·커밋하지 않는다.
사용: python crawler/tools/probe_menu.py URL [URL ...]"""
import os, sys
from urllib.parse import urljoin
from bs4 import BeautifulSoup
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from core import net

LABELS = ("보도자료", "보도·해명", "공지사항", "학력평가", "새소식", "알림마당")


def main(urls):
    s = net.session(); rb, pol = net.Robots(s), net.Polite()
    for u in urls:
        ok, state = rb.allowed(u)
        print(f"\n== {u}\n robots={state} allowed={ok}")
        if not ok:
            continue
        pol.wait(u); html, err = net.fetch(s, u, ()); pol.done(u)
        if html is None:
            print(" fetch", err); continue
        soup = BeautifulSoup(html, "html.parser"); seen = []
        for a in soup.find_all("a"):
            label = " ".join(a.get_text(" ", strip=True).split())[:20]
            href = (a.get("href") or "").strip()
            if len(label) <= 12 and any(k in label for k in LABELS) and href and not href.startswith("#"):
                item = (label, urljoin(u, href) if not href.lower().startswith("javascript") else href[:80])
                if item not in seen:
                    seen.append(item)
        print(f" bytes={len(html)} menu_links={len(seen)}")
        for lab, h in seen[:12]:
            print(f"  [{lab}] {h}")


if __name__ == "__main__":
    main(sys.argv[1:])
