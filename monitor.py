import os,json,urllib.request
from pathlib import Path
state=Path("state.json")
previous=json.loads(state.read_text()) if state.exists() else {}
current={}
alerts=[]
for symbol in ("BTCUSDT","ETHUSDT"):
    with urllib.request.urlopen(f"https://data-api.binance.vision/api/v3/klines?symbol={symbol}&interval=1d&limit=500",timeout=30) as response:
        prices=[float(c[4]) for c in json.load(response)]
    changes=[b-a for a,b in zip(prices,prices[1:])]
    gain=sum(max(x,0) for x in changes[:14])/14
    loss=sum(max(-x,0) for x in changes[:14])/14
    for x in changes[14:]:
        gain=(13*gain+max(x,0))/14
        loss=(13*loss+max(-x,0))/14
    rsi=100-100/(1+gain/loss) if loss else (100 if gain else 50)
    current[symbol]={"rsi":rsi,"price":prices[-1]}
    print(symbol,current[symbol])
    if symbol in previous:
        old=previous[symbol]
        drop=old["rsi"]-rsi
        if drop>=5:
            alerts.append(f"RSI DROP {symbol}: {old['rsi']:.2f} -> {rsi:.2f} (-{drop:.2f} points), price {prices[-1]:,.2f} USDT. Daily RSI(14).")
if not previous:
    alerts.append("Crypto RSI Monitor initialized:\n{\n"+",\n".join(f"{symbol!r}: {{'rsi': {reading['rsi']:.2f}, 'price': {reading['price']!r}}}" for symbol, reading in current.items())+"\n}")
if alerts:
    req=urllib.request.Request(os.environ["DISCORD_WEBHOOK_URL"],data=json.dumps({"content":"\n".join(alerts)}).encode(),headers={"Content-Type":"application/json","User-Agent":"RSIMonitor/1.0"})
    try:
        with urllib.request.urlopen(req,timeout=30): pass
    except Exception:
        raise RuntimeError("Discord delivery failed") from None
state.write_text(json.dumps(current,indent=2))
