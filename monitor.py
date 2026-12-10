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
    try:
        import time
        with urllib.request.urlopen(f"https://data-api.binance.vision/api/v3/klines?symbol={symbol}&interval=15m&limit=100",timeout=30) as response:
            candles=[c for c in json.load(response) if c[6]<time.time()*1000]
        if len(candles)<97: raise ValueError("Insufficient candles")
        c=candles[-1]
        baseline=candles[-97:-1]
        def rng(k): return 100*(float(k[2])-float(k[3]))/float(k[1])
        ratio=rng(c)/(sum(map(rng,baseline))/96)
        vr=float(c[5])/(sum(float(k[5]) for k in baseline)/96)
        change=100*(float(c[4])/float(c[1])-1)
        current[symbol]["last_volatility_candle"]=c[0]
        if previous.get(symbol,{}).get("last_volatility_candle")!=c[0] and (ratio>=2.5 or vr>=3 or abs(change)>=(1 if symbol=="BTCUSDT" else 1.5)):
            alerts.append(f"**{symbol} | Abnormal 15m movement**\nChange: {change:+.2f}% | Close: {float(c[4]):,.2f} USDT\nHigh: {c[2]} | Low: {c[3]}\nRange: {rng(c):.2f}% ({ratio:.2f}x normal) | Volume: {float(c[5]):,.2f} {symbol[:-4]} ({vr:.2f}x normal)\nDaily RSI: {rsi:.2f} | Close: <t:{c[6]//1000}:f>")
    except Exception as exc:
        print("Volatility check failed",symbol,type(exc).__name__)
        if "last_volatility_candle" in previous.get(symbol,{}):
            current[symbol]["last_volatility_candle"]=previous[symbol]["last_volatility_candle"]
if not previous:
    alerts.append("Crypto RSI Monitor initialized:\n{\n"+",\n".join(f"{symbol!r}: {{'rsi': {reading['rsi']:.2f}, 'price': {reading['price']!r}}}" for symbol, reading in current.items())+"\n}")
if alerts:
    req=urllib.request.Request(os.environ["DISCORD_WEBHOOK_URL"],data=json.dumps({"content":"\n".join(alerts)}).encode(),headers={"Content-Type":"application/json","User-Agent":"RSIMonitor/1.0"})
    try:
        with urllib.request.urlopen(req,timeout=30): pass
    except Exception:
        raise RuntimeError("Discord delivery failed") from None
state.write_text(json.dumps(current,indent=2))
