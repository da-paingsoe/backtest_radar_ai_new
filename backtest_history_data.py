from binance.client import Client
from binance.exceptions import BinanceAPIException
import pandas as pd


API_KEY = 'Your API KEY'
API_SECRET = 'Your API SECRET'

balance = 100    # initial account balance
final_balance = balance
risk_pct = 0.05 # Risk per trade
tp_pct = 0.015 # profit per trate

binance_client = Client(API_KEY, API_SECRET)

def run_backtest(signals_file, capital_per_trade=100):
    global final_balance
    signals = pd.read_csv(signals_file, parse_dates=['date'])
    results = []
    
    for _, row in signals.iterrows():
        coin = row['coin'] + "USDT"
        signal_time = row['date']
        direction = "LONG" if row['signal'] == "Bullish" else "SHORT"
        
        try:
            # Get candle data (1min)
            klines = binance_client.get_historical_klines(
                symbol=coin,
                interval=Client.KLINE_INTERVAL_1MINUTE,
                start_str=(signal_time - pd.Timedelta('1 hour')).strftime("%Y-%m-%d %H:%M:%S"),
                end_str=(signal_time + pd.Timedelta('24 hours')).strftime("%Y-%m-%d %H:%M:%S")
            )
            
            if not klines:
                continue
            
            df_coin = pd.DataFrame(klines, columns=[
                'open_time', 'open', 'high', 'low', 'close', 'volume', 'close_time', 'qav',
                'num_trades', 'taker_base', 'taker_quote', 'ignore'
            ])
            
            df_coin['open_time'] = pd.to_datetime(df_coin['open_time'], unit='ms')
            df_coin[['open', 'high', 'low', 'close']] = df_coin[['open', 'high', 'low', 'close']].astype(float)
            
            # Signal entry price (signal timestamp အနီးဆုံး candle close)
            entry_row = df_coin[df_coin['open_time'] >= signal_time].iloc[0]
            entry_price = float(entry_row['close'])
            
            # SL/TP Setup
            if direction == "LONG":
                stop_loss = entry_price * (1 - risk_pct)
                take_profit = entry_price * (1 + tp_pct)
            else: # Short
                stop_loss = entry_price * (1 + risk_pct)
                take_profit = entry_price * (1 - tp_pct)
                
            # Position Sizing base on risk %
            risk_amount = balance * risk_pct
            stop_distance = abs(entry_price - stop_loss)
            position_size = risk_amount/stop_distance       # number of token
            position_value = position_size * entry_price    # USD value
            
            exit_price, exit_time, pnl_usd = None, None, None
            
            # Loop through candles after entry
            after_entry = df_coin[df_coin['open_time'] > entry_row['open_time']]
            for _, candle in after_entry.iterrows():
                high, low = candle['high'], candle['low']
                
                if direction == 'LONG':
                    if low <= stop_loss:
                        exit_price = stop_loss
                        pnl_usd = -risk_amount      # 1R loss
                        exit_time = candle['open_time']
                        break
                    elif high >= take_profit:
                        exit_price = take_profit
                        pnl_usd = risk_amount * (tp_pct/risk_pct)      # 2R profit
                        exit_time = candle['open_time']
                        break
                else: # Short
                    if high >= stop_loss:
                        exit_price = stop_loss
                        pnl_usd = -risk_amount  # 1R loss
                        exit_time = candle['open_time']
                        break
                    elif low <= take_profit:
                        exit_price = take_profit
                        pnl_usd = risk_amount * (tp_pct/risk_pct)    # 2R profit
                        exit_time = candle['open_time']
                        break
            if pnl_usd is None:
                continue
                '''
                last_candle = after_entry.iloc[-1]
                exit_price = float(last_candle['close'])
                exit_time = last_candle['open_time']
                
                if direction == "LONG":
                    pnl_usd = (exit_price-entry_price) * position_size
                else: # Short => inverse
                    pnl_usd = (entry_price-exit_price) 
                '''
            final_balance += pnl_usd        
            results.append({
                "coin" : row['coin'],
                "signal_time" : signal_time,
                "direction" : direction,
                "entry_price" : entry_price,
                "exit_price" : exit_price,
                "exit_time" : exit_time,
                "position_value": position_value,
                "pnl_usd" : pnl_usd             
            })
            
        except BinanceAPIException:
            continue
        except Exception:
            continue
        
    
    df_results = pd.DataFrame(results)
    df_results.to_csv("backtest_results.csv", index=False)
    
    return df_results


def print_backtest_summary(df_results):
    rrr = f"{risk_pct*100:.2f}:{tp_pct*100:.2f}"
    total_trades = len(df_results)
    win_trades = (df_results['pnl_usd'] > 0 ).sum()
    loss_trades = (df_results['pnl_usd'] < 0).sum()
    total_pnl = final_balance - balance
    win_rate = (win_trades/total_trades *100) if total_trades > 0 else 0
    
    print("========= BackTest Summary ===========")
    print(f"Balance                 : {balance} USD")
    print(f"Final Balance           : {final_balance} USD")
    print(f"Total Trades            : {total_trades}")
    print(f"RRR (Risk Reward Ratio) : {rrr}")
    print(f"Total Win Trades        : {win_trades}")
    print(f"Total Loss Trades       : {loss_trades}")
    print(f"Win Rate                : {win_rate:.2f} %")
    print(f"Total PnL (%)           : {total_pnl/balance *100:.2f} %")
    print(f"Total PnL (USD)         : {total_pnl:.2f} USD")
    
    
    
    
# Run 
df_result = run_backtest("history_messages.csv", capital_per_trade=100)
print_backtest_summary(df_result)