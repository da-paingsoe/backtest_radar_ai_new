from telethon import TelegramClient
from telethon.tl.types import PeerChannel
from telethon.sessions import StringSession
import pandas as pd
import re

API_ID = "Your API ID "         # api_id
API_HASH = 'YOUR AIP HASH'     # api_hash
session_string = "Telegram login session"
source_channel = PeerChannel("Channel ID or Channel link")

telegram_client = TelegramClient(StringSession(session_string), API_ID, API_HASH)

def parse_signal(raw_text, ts):
    # Coin / Symbol (raw)
    coin_match = re.search(r"(?:SIGNAL\s*-\s*|URGENT\s+\w+\s*-\s*)([A-Z0-9$+/]+)", raw_text)
    

    if coin_match:
        coin = coin_match.group(1).replace("$", "")
        # ✅ remove +N (ex: SOL+3 -> SOL)
        if coin and "+" in coin:
            coin = coin.split("+")[0]
            coin = [c.strip() for c in re.split(r"[\/]", coin)]  # split BTC/ETH → [BTC, ETH]
        else:
            raw_coins = coin_match.group(1)
            coin = [c.strip() for c in re.split(r"[\/]", raw_coins)]  # split BTC/ETH → [BTC, ETH]
    else:
        coin = None
    
    # Signal type
    signal_match = re.search(r"Signal:\s*(Bullish|Bearish|Neutral)", raw_text, re.IGNORECASE)
    if not signal_match:
        title_match = re.search(r"(Bullish|Bearish|Neutral)", raw_text, re.IGNORECASE)
        signal = title_match.group(1).capitalize() if title_match else None
    else:
        signal = signal_match.group(1).capitalize()
    
    # Confidence %
    conf_match = re.search(r"Confidence:\s*.*?(\d+)%", raw_text)
    confidence = int(conf_match.group(1)) if conf_match else None
    
   # Window parsing
    window_value = None
    win_match = re.search(r"(Window|Urgency):\s*(.*)", raw_text, re.IGNORECASE)
    if win_match:
        window_text = win_match.group(2).strip()
        
        # number + unit (mins/hours) check
        num_match = re.search(r"(\d+)(?:-(\d+))?\s*(mins?|hours?)", window_text, re.IGNORECASE)
        if num_match:
            # keep original numeric text (e.g. "4-8 hours", "4 hours", "30 mins")
            window_value = num_match.group(0)
        else:
            # keep raw descriptive text (Monitor, Next few days, Monitor closely …)
            window_value = window_text
    
    # Source
    source_match = re.search(r"Source:\s*(.*)", raw_text)
    source = source_match.group(1).strip() if source_match else None
    
    
    return {
        "timestamp" : ts,
        "coin": coin,
        "signal": signal,
        "confidence": confidence,
        "window": window_value,
        "source": source,
    }

def edit_signal(result):
    for coin in result['coin']:
        return {
            "date" : result['timestamp'],
            "coin" : coin,
            "signal" : result['signal'],
            "confidence" : result['confidence'],
            "window" : result['window'],
            "source" : result['source']
        }

async def get_histroy_messages():
    print("Starting.....")
    messages = []
    async for msg in telegram_client.iter_messages(source_channel, limit=5000):
        if msg.text:
            result = parse_signal(msg.text, msg.date.strftime("%Y-%m-%d %H:%M:%S"))
            if result['coin']:
                edit_result = edit_signal(result)
                messages.append(edit_result)
                
    df = pd.DataFrame(messages)
    df.to_csv("history_messages.csv", index=False, encoding="utf-8-sig")
    print(f"✅ Saved {len(df)} messages to history_messages.csv")
    
with telegram_client:
    telegram_client.loop.run_until_complete(get_histroy_messages())