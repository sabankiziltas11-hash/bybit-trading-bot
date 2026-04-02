import os
import sys
from dotenv import load_dotenv
import ccxt
import pandas as pd
import numpy as np
import ta
import time
from datetime import datetime
import json

load_dotenv()

class BybitTradingBot:
    def __init__(self):
        self.api_key = os.getenv('BYBIT_API_KEY')
        self.api_secret = os.getenv('BYBIT_API_SECRET')
        self.trading_pair = os.getenv('TRADING_PAIR', 'BTCUSDT')
        self.initial_capital = float(os.getenv('INITIAL_CAPITAL', 100))
        self.risk_percent = float(os.getenv('RISK_PERCENT', 2))
        self.stop_loss_percent = float(os.getenv('STOP_LOSS_PERCENT', 3))
        self.take_profit_percent = float(os.getenv('TAKE_PROFIT_PERCENT', 5))
        self.rsi_period = int(os.getenv('RSI_PERIOD', 14))
        self.rsi_overbought = int(os.getenv('RSI_OVERBOUGHT', 70))
        self.rsi_oversold = int(os.getenv('RSI_OVERSOLD', 30))
        
        self.exchange = ccxt.bybit({
            'apiKey': self.api_key,
            'secret': self.api_secret,
            'enableRateLimit': True,
        })
        
        self.position_open = False
        self.entry_price = 0
        self.position_size = 0
        
        print("✅ Bybit Trading Bot Başlatıldı!")
        print(f"📊 Trading Pair: {self.trading_pair}")
        print(f"💰 Başlangıç Sermayesi: ${self.initial_capital}")
        print(f"⚠️  Risk Seviyesi: {self.risk_percent}%")
        
    def get_klines(self, timeframe='1h', limit=100):
        try:
            ohlcv = self.exchange.fetch_ohlcv(self.trading_pair, timeframe, limit=limit)
            df = pd.DataFrame(
                ohlcv,
                columns=['timestamp', 'open', 'high', 'low', 'close', 'volume']
            )
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            return df
        except Exception as e:
            print(f"❌ Veri çekme hatası: {e}")
            return None
    
    def calculate_rsi(self, df):
        df['rsi'] = ta.momentum.rsi(df['close'], length=self.rsi_period)
        return df
    
    def get_signal(self, df):
        last_rsi = df['rsi'].iloc[-1]
        
        if last_rsi < self.rsi_oversold and not self.position_open:
            return 'BUY', last_rsi
        elif last_rsi > self.rsi_overbought and self.position_open:
            return 'SELL', last_rsi
        
        return 'HOLD', last_rsi
    
    def get_balance(self):
        try:
            balance = self.exchange.fetch_balance()
            usdt_balance = balance.get('USDT', {}).get('free', 0)
            return float(usdt_balance)
        except Exception as e:
            print(f"❌ Bakiye kontrol hatası: {e}")
            return 0
    
    def place_order(self, side, amount):
        try:
            if side == 'BUY':
                order = self.exchange.create_market_buy_order(self.trading_pair, amount)
            else:
                order = self.exchange.create_market_sell_order(self.trading_pair, amount)
            
            print(f"✅ {side} Emri Başarılı!")
            print(f"   Miktar: {amount} {self.trading_pair}")
            print(f"   Order ID: {order['id']}")
            return order
        except Exception as e:
            print(f"❌ Emri verilirken hata: {e}")
            return None
    
    def calculate_position_size(self, current_price):
        balance = self.get_balance()
        risk_amount = balance * (self.risk_percent / 100)
        position_size = risk_amount / current_price
        return min(position_size, balance / current_price)
    
    def run(self):
        print("\n🚀 Trading botu çalıştırılıyor...\n")
        
        try:
            while True:
                df = self.get_klines('1h', 100)
                
                if df is None:
                    time.sleep(60)
                    continue
                
                df = self.calculate_rsi(df)
                signal, rsi = self.get_signal(df)
                
                current_price = df['close'].iloc[-1]
                balance = self.get_balance()
                
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                print(f"[{timestamp}] 📈 {self.trading_pair}: ${current_price:.2f} | RSI: {rsi:.2f} | Signal: {signal} | Bakiye: ${balance:.2f}")
                
                if signal == 'BUY' and not self.position_open:
                    position_size = self.calculate_position_size(current_price)
                    
                    if position_size > 0 and balance >= position_size * current_price:
                        print(f"\n💚 SATIN AL SINYALI - RSI: {rsi:.2f}")
                        order = self.place_order('BUY', position_size)
                        
                        if order:
                            self.position_open = True
                            self.entry_price = current_price
                            self.position_size = position_size
                
                elif signal == 'SELL' and self.position_open:
                    profit_loss = ((current_price - self.entry_price) / self.entry_price) * 100
                    
                    print(f"\n❤️  SAT SINYALI - RSI: {rsi:.2f}")
                    print(f"   Kar/Zarar: {profit_loss:.2f}%")
                    
                    order = self.place_order('SELL', self.position_size)
                    
                    if order:
                        self.position_open = False
                        self.entry_price = 0
                        self.position_size = 0
                
                if self.position_open:
                    profit_loss = ((current_price - self.entry_price) / self.entry_price) * 100
                    
                    if profit_loss <= -self.stop_loss_percent:
                        print(f"\n🛑 STOP LOSS TETİKLENDİ! Zarar: {profit_loss:.2f}%")
                        self.place_order('SELL', self.position_size)
                        self.position_open = False
                    
                    elif profit_loss >= self.take_profit_percent:
                        print(f"\n💰 TAKE PROFIT TETİKLENDİ! Kar: {profit_loss:.2f}%")
                        self.place_order('SELL', self.position_size)
                        self.position_open = False
                
                time.sleep(3600)
        
        except KeyboardInterrupt:
            print("\n\n⛔ Bot durduruldu.")
            if self.position_open:
                print("⚠️  Açık pozisyon var! Manuel olarak kapatmanız gerekebilir.")
        except Exception as e:
            print(f"\n❌ Hata oluştu: {e}")

def main():
    bot = BybitTradingBot()
    bot.run()

if __name__ == '__main__':
    main()
