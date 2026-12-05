# Candidate Sources

Candidate news sources for data centre coverage (Malaysia / APAC / global), with feed checks and suggested ingestion methods. `—` means the field was empty.

| Source | URL | language | region | category | feed_url | feed_check | suggested_method | notes |
|---|---|---|---|---|---|---|---|---|
| Data Center Dynamics (DCD) | https://www.datacenterdynamics.com | en | Global/APAC | Trade | — | fetch failed (/en/rss/ and /en/atom/ returned client_error) | Crawl4AI on /en/news/ and APAC tag pages | Best APAC coverage incl. Malaysia tags. Some content gated; probe for bot protection first. |
| Data Center Knowledge | https://www.datacenterknowledge.com | en | Global | Trade | https://www.datacenterknowledge.com/rss.xml | OK: RSS 2.0; 50 items; excerpts only | RSS -> trafilatura on article URLs | Newest item same-day. |
| Data Center Frontier | https://www.datacenterfrontier.com | en | Global (US-heavy) | Trade | — | No feed link in page head; homepage server-rendered; no paywall seen | Crawl4AI on listing pages -> trafilatura | /rss returned client_error. |
| The Register - Data Centre | https://www.theregister.com/data_centre/ | en | Global | Tech press | https://www.theregister.com/data_centre/headlines.atom | UNVERIFIED: fetch returned client_error | RSS/Atom -> trafilatura | Feed URL is the standard Register pattern; confirm in probe. |
| Data Centre Review | https://www.datacentrereview.com | en | UK/Global | Trade | https://www.datacentrereview.com/feed | OK: RSS 2.0; 20 items; excerpts only | RSS -> trafilatura | — |
| DCNN (Data Centre & Network News) | https://www.dcnnmagazine.com | en | UK/Global | Trade | — | UNVERIFIED | Try /feed first else Crawl4AI | Confirm domain and feed in probe. |
| Data Centre Magazine | https://datacentremagazine.com | en | Global | Trade | — | UNVERIFIED | Crawl4AI on listing pages | Some sponsored/marketing content; filter. |
| TechTarget SearchDataCenter | https://www.techtarget.com/searchdatacenter | en | Global | Enterprise IT | https://searchdatacenter.techtarget.com/rss/IT-infrastructure-news.xml | Feed URL listed on TechTarget RSS page (not fetched) | RSS -> trafilatura | Skews enterprise IT; add keyword filter. |
| Capacity Media | https://www.capacitymedia.com | en | Global | Telecom/DC | — | UNVERIFIED | Crawl4AI | Part of content paywalled. |
| Baxtel News | https://baxtel.com/news | en | Global (strong Malaysia tags) | Aggregator/Trade | — | UNVERIFIED (tag pages like `/news/data-centers/<company>` returned in search) | Crawl4AI on /news pages | Good for deal/project tracking; short items. |
| W.Media | https://w.media | en | APAC/SEA | Trade | https://w.media/feed/ | OK: RSS 2.0; 10 items; FULL TEXT in content:encoded | RSS only (no scrape needed) | Only 10 items per poll; poll often. Feed embeds promo banner images. |
| DataCenterNews Asia Pacific | https://datacenternews.asia | en | APAC | Trade | https://datacenternews.asia/rss | OK: RSS 2.0; 10 items; excerpts only | RSS -> trafilatura | TechDay network; includes vendor press releases. |
| Techwire Asia | https://techwireasia.com | en | APAC | Tech press | — | /feed/ returned HTML homepage not XML (to re-check) | Crawl4AI on category pages | — |
| Digital News Asia | https://digitalnewsasia.com | en | Malaysia/SEA | Tech press | https://digitalnewsasia.com/rss.xml | STALE: newest item in feed dated Aug 2021 | Crawl4AI on /tags/data-centres only if still publishing | Confirm the site is still active before adding. |
| MIDA News | https://www.mida.gov.my/mida-news/ | en | Malaysia | Government | https://www.mida.gov.my/mida-news/feed/ | OK but newest item 31 Mar 2026; leading whitespace before XML declaration; 9/10 items full text | RSS (strip leading whitespace) -> trafilatura | Reposts media articles; useful policy/investment signal. Feed may be stale; check lastBuildDate. |
| Bernama (English) | https://www.bernama.com | en | Malaysia | Wire | — | /en/rss/ failed; likely /en/rssfeed.php (UNVERIFIED) | RSS if present else Crawl4AI | BM and Chinese editions expose rssfeed.php. |
| The Edge Malaysia | https://theedgemalaysia.com | en | Malaysia | Business | — | UNVERIFIED | Crawl4AI | Partial paywall; expect truncated text on some articles. |
| The Star (Business/Tech) | https://www.thestar.com.my | en | Malaysia | General | — | UNVERIFIED | Crawl4AI on business and tech sections | Heavy ads/JS; filter by keyword. |
| New Straits Times (Business) | https://www.nst.com.my | en | Malaysia | General | — | UNVERIFIED | Crawl4AI | — |
| Utusan Malaysia | https://www.utusan.com.my | ms | Malaysia | General (Malay) | https://www.utusan.com.my/feed/ | OK: RSS 2.0; 10 items; FULL TEXT in content:encoded | RSS only | Has covered data centres (e.g. Jul 2026 Johor piece). Only 10 items per poll and none about data centres in sample; keyword filter on pusat data. |
| Kosmo! | https://www.kosmo.com.my | ms | Malaysia | General (Malay) | https://www.kosmo.com.my/feed | OK: RSS 2.0; 10 items; FULL TEXT; one item has malformed HTML in CDATA | RSS -> clean with trafilatura | Tabloid; lower DC relevance. Poll often and keyword filter. |
| Bernama (Bahasa Malaysia) | https://www.bernama.com/bm/ | ms | Malaysia | Wire | https://www.bernama.com/bm/rssfeed.php | Feed link listed in page footer (not fetched); headlines present in delivered HTML | RSS -> trafilatura | Strong for ministry/company statements (e.g. STT GDC Johor groundbreaking). |
| Berita Harian | https://www.bharian.com.my | ms | Malaysia | General (Malay) | — | /rss fetch failed (client_error) | Crawl4AI on /bisnes | Probe from your own IP; may be blocking non-browser clients. |
| Bernama (Chinese / 马新社) | https://www.bernama.com/man/ | zh-Hans | Malaysia | Wire | https://www.bernama.com/man/rssfeed.php | Feed link in page footer (not fetched); article page server-rendered with full text | RSS -> trafilatura (set lang zh) | Verified article: Alibaba Cloud Johor region (9 Jun 2026). Sections: 财经 list-business.php. |
| Sin Chew Daily 星洲日报 | https://www.sinchew.com.my | zh-Hans | Malaysia | General (Chinese) | — | /feed/ fetch failed (client_error) | Crawl4AI on 财经 section | Largest Malaysian Chinese daily; confirm feed and bot behaviour in probe. |
| W.Media 中文 | https://w.media/zh/ | zh | APAC/Greater China | Trade | — | UNVERIFIED (zh pages exist e.g. /zh/tag/johor; nav is English) | Crawl4AI on /zh/ listings | Check whether article bodies are actually Chinese or translated. |
| 机房360 (Jifang360) | https://www.jifang360.com | zh-Hans | Mainland China | Trade | — | UNVERIFIED | Crawl4AI -> trafilatura (zh) | Mainland DC specialist; check ICP/geo blocking from your server region. |
| 中国IDC圈 (IDCquan) | https://www.idcquan.com | zh-Hans | Mainland China | Trade | — | UNVERIFIED | Crawl4AI -> trafilatura (zh) | Mainland DC specialist; check geo-blocking and robots.txt. |

## Pinned stories

- Johor, 13 August 2026. STT GDC announced up to US$1.37 billion in green financing for its Johor campus. Track when funded phases open so the Johor sales team can update its view of competing capacity. [STT GDC announcement](https://www.sttgdc.com/newsroom/stt-gdc-deepens-malaysia-commitment-up-to-usd-1.37-billion-green-financing-stt-johor-campus)
- Victoria, 9 November 2026. AirTrunk said its proposed Mickleham campus would need planning and environmental approvals. Track those decisions to judge when a competing site could serve customers in northern Melbourne. [AirTrunk project update](https://airtrunk.com/airtrunk-advances-plans-for-proposed-mickleham-data-centre/)
