import asyncio
import httpx
from bs4 import BeautifulSoup
from app import wiki


def test_reader_keeps_wikimedia_images_and_removes_only_maintenance():
    html = """<body><table class="infobox"><tr><th>Born</th><td>Ulm<br>Germany</td></tr>
      <tr><td><img src="//upload.wikimedia.org/wikipedia/commons/1/12/Einstein.jpg" width="220" height="300" alt="Portrait"></td></tr></table>
      <img src="https://evil.example/pixel" alt="Unsafe">
      <img src="./Special:FilePath/Flag.svg" srcset="//upload.wikimedia.org/wikipedia/commons/2/23/Flag.svg 1x">
      <span class="cs1-maint">CS1 maint: archived copy</span><span class="Z3988">COinS metadata</span>
      <span class="error">Script error: template</span><p>Albert Einstein was a theoretical physicist.</p>
      <sup class="reference"><a href="#cite_note-1">[1]</a></sup></body>"""
    markup,chunks=wiki.clean_article(html)
    soup=BeautifulSoup(markup,"html.parser")
    assert soup.select_one(".infobox th").get_text()=="Born"
    assert soup.select_one(".infobox td br") is not None
    assert len(soup.find_all("img"))==2
    assert all(i["src"].startswith("https://upload.wikimedia.org/wikipedia/") and i["loading"]=="lazy" for i in soup.find_all("img"))
    assert soup.select_one("img")["width"]=="220"
    assert soup.select_one(".media-unavailable") is not None
    assert "CS1 maint" not in markup and "COinS" not in markup and "Script error" not in markup
    assert soup.select_one("sup.reference a")["href"]=="#cite_note-1"
    assert any("theoretical physicist" in x["text"] for x in chunks)


def test_nepal_einstein_cache_and_revision():
    async def run():
        wiki.CACHE.clear()
        calls=[]
        async def response(request):
            calls.append(str(request.url))
            await asyncio.sleep(0.01)
            title="Nepal" if "Nepal" in str(request.url) else "Albert Einstein"
            return httpx.Response(200,json={"title":title,"latest":{"id":123,"timestamp":"2026-11-29T00:00:00Z"},"html":"<p>Article with a sufficiently long body for passage retrieval.</p>"})
        async with httpx.AsyncClient(transport=httpx.MockTransport(response)) as client:
            a,b=await asyncio.gather(wiki.article(client,"Nepal"),wiki.article(client,"Nepal"))
            c=await wiki.article(client,"Albert_Einstein")
            assert a==b and a["title"]=="Nepal" and c["title"]=="Albert Einstein"
            assert len(calls)==2 and a["revision"]==123 and c["revision"]==123
        wiki.CACHE.clear()
    asyncio.run(run())
