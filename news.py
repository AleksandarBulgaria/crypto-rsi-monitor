import os,json,re,urllib.request,urllib.parse,xml.etree.ElementTree as ET,hashlib
from pathlib import Path
from email.utils import parsedate_to_datetime
from datetime import datetime,timezone
feeds=[
("crypto","CoinDesk","https://www.coindesk.com/arc/outboundfeeds/rss/"),
("crypto","Cointelegraph","https://cointelegraph.com/rss"),
("macro","Federal Reserve","https://www.federalreserve.gov/feeds/press_all.xml"),
("macro","Federal Reserve speeches","https://www.federalreserve.gov/feeds/speeches.xml"),
("macro","BLS","https://www.bls.gov/feed/bls_latest.rss")]
patterns={
"crypto":r"bitcoin|ethereum|crypto|stablecoin|blackrock|microstrategy|strategy",
"macro":r"monetary policy|federal funds|interest rate|fomc|inflation|consumer price|employment situation|payroll|powell|balance sheet"}
major=r"etf|hack|exploit|bankrupt|liquidat|regulat|\bsec\b|reserve|government|institution|blackrock|strategy|inflow|outflow|purchase|sell|sale|ban|approval|record|crash|tariff"
threads={"crypto":"1580563381298139237","macro":"1580564467861819504"}
path=Path("news-state.json")
state=json.loads(path.read_text()) if path.exists() else {}
def send(kind,msg):
    url=os.environ["DISCORD_NEWS_WEBHOOK_URL"]+"?"+urllib.parse.urlencode({"thread_id":threads[kind],"wait":"true"})
    req=urllib.request.Request(url,data=json.dumps({"content":msg,"allowed_mentions":{"parse":[]}}).encode(),headers={"Content-Type":"application/json","User-Agent":"MarketNews/1.0"})
    try:
        with urllib.request.urlopen(req,timeout=25): pass
    except Exception:
        raise RuntimeError("Discord delivery failed") from None
from html import unescape
def analyze(kind,title,description):
    clean=unescape(re.sub(r"<[^>]+>"," ",description))
    clean=re.sub(r"\s+"," ",clean).strip()
    takeaway=clean[:320] if clean else title[:320]
    t=title.lower()
    rules=[
        (r"\b(rate hike|raises interest rates|raises rates|higher for longer|delays rate cuts)\b","Hawkish","Bearish","Tighter policy may weigh on risk assets."),
        (r"\b(rate cut|cuts interest rates|cuts rates|signals easing|quantitative easing)\b","Dovish","Bullish","Easier policy may support liquidity and risk appetite."),
        (r"\b(inflation|cpi)\b.{0,40}\b(above expectations|hotter than expected)\b","Hawkish","Bearish","An upside inflation surprise may delay easing."),
        (r"\b(inflation|cpi)\b.{0,40}\b(below expectations|cooler than expected)\b","Dovish","Bullish","A downside inflation surprise may support easing."),
        (r"\b(etf|funds?)\b.{0,60}\b(net inflows|record inflows)\b",None,"Bullish","Fund inflows may indicate stronger demand."),
        (r"\b(etf|funds?)\b.{0,60}\b(net outflows|record outflows)\b",None,"Bearish","Fund outflows may indicate weaker demand."),
        (r"\b(exchange|protocol|platform)\b.{0,60}\b(hacked|suffers exploit|files for bankruptcy)\b",None,"Bearish","Security or solvency problems may reduce confidence.")
    ]
    hits=[(p,s,w) for pattern,p,s,w in rules if re.search(pattern,t) and (kind=="macro" or p is None)]
    if re.search(r"\b(could|might|may|rumor|rumour|denies|not|no|unlikely|priced in|expected|expects|forecast)\b",t):
        hits=[]
    sentiments={s for p,s,w in hits}
    policies={p for p,s,w in hits if p}
    sentiment=next(iter(sentiments)) if len(sentiments)==1 else ("Mixed" if sentiments else "Uncertain")
    policy=next(iter(policies)) if len(policies)==1 else ("Mixed" if policies else "Uncertain")
    why=" ".join(dict.fromkeys(w for p,s,w in hits)) if hits else "The headline alone does not establish a clear market impact."
    label=(policy+" | " if kind=="macro" else "")+sentiment+" for crypto"
    return f"\n**Takeaway:** {takeaway}\n**Potential impact:** {label}\n**Why:** {why}\n_Rule-based estimate; not a price prediction._"

for kind,source,url in feeds:
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"MarketNews/1.0"})
        with urllib.request.urlopen(req,timeout=25) as response:
            root=ET.fromstring(response.read())
    except Exception as exc:
        print(source,type(exc).__name__)
        continue
    seen=set(state.get(url,[]))
    initial=url not in state
    for item in reversed(root.findall(".//item")):
        title=item.findtext("title","").strip()
        link=item.findtext("link","").strip()
        date=item.findtext("pubDate","")
        key=hashlib.sha256((link or title).encode()).hexdigest()
        if key in seen: continue
        if not initial and title and link.startswith(("https://","http://")) and re.search(patterns[kind],title,re.I) and (kind=="macro" or re.search(major,title,re.I)):
            try:
                age=(datetime.now(timezone.utc)-parsedate_to_datetime(date)).total_seconds()
            except Exception:
                age=0
            if age<86400:
                send(kind,f"**{title[:350]}**\nSource: {source}\nPublished: {date}\n{link}"+analyze(kind,title,item.findtext("description","")))
        seen.add(key)
    state[url]=list(seen)[-3000:]
path.write_text(json.dumps(state,indent=2))
