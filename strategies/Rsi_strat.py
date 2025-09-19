"""
Бот для торговли на Bybit: стратегия по RSI.

Скрипт подключается к API Bybit (UNIFIED), перебирает USDT-тикеры, рассчитывает
RSI через pandas_ta и выставляет рыночные ордера с TP/SL при пересечении
уровней перепроданности/перекупленности.
"""
# from keys import api, secret
from pybit.unified_trading import HTTP
import pandas as pd
# import ta
import pandas_ta as ta
from time import sleep

api = "xxx"
secret = "xxx"

session = HTTP(
    api_key=api,
    api_secret=secret
)

# Config:
tp = 0.012  # Take Profit +1.2%
sl = 0.009  # Stop Loss -0.9%
timeframe = 15  # 15 minutes
mode = 1  # 1 - Isolated, 0 - Cross
leverage = 10
qty = 15    # Amount of USDT for one order


# Getting balance on Bybit Derivatrives Asset (in USDT)
def get_balance():
    """Текущий баланс в USDT (UNIFIED)."""
    try:
        resp = session.get_wallet_balance(accountType="UNIFIED", coin="USDT")['result']['list'][0]['coin'][0]['walletBalance']
        resp = float(resp)
        return resp
    except Exception as err:
        print(err)

print(f'Your balance: {get_balance()} USDT')


# Getting all available symbols from Derivatives market (like 'BTCUSDT', 'XRPUSDT', etc)
def get_tickers():
    """Список линейных деривативных символов в USDT (без USDC)."""
    try:
        resp = session.get_tickers(category="linear")['result']['list']
        symbols = []
        for elem in resp:
            if 'USDT' in elem['symbol'] and not 'USDC' in elem['symbol']:
                symbols.append(elem['symbol'])
        return symbols
    except Exception as err:
        print(err)


# Klines is the candles of some symbol (up to 1500 candles). Dataframe, last elem has [-1] index
def klines(symbol):
    """DataFrame со свечами по символу, индекс — 'Time'."""
    try:
        resp = session.get_kline(
            category='linear',
            symbol=symbol,
            interval=timeframe,
            limit=500
        )['result']['list']
        resp = pd.DataFrame(resp)
        resp.columns = ['Time', 'Open', 'High', 'Low', 'Close', 'Volume', 'Turnover']
        resp = resp.set_index('Time')
        resp = resp.astype(float)
        resp = resp[::-1]
        return resp
    except Exception as err:
        print(err)


# Getting your current positions. It returns symbols list with opened positions
def get_positions():
    """Возвращает список символов с открытыми позициями (USDT settle)."""
    try:
        resp = session.get_positions(
            category='linear',
            settleCoin='USDT'
        )['result']['list']
        pos = []
        for elem in resp:
            pos.append(elem['symbol'])
        return pos
    except Exception as err:
        print(err)


# Getting last 50 PnL. I used it to check strategies performance
def get_pnl():
    """Суммарный PnL по последним 50 закрытым сделкам."""
    try:
        resp = session.get_closed_pnl(category="linear", limit=50)['result']['list']
        pnl = 0
        for elem in resp:
            pnl += float(elem['closedPnl'])
        return pnl
    except Exception as err:
        print(err)


# Changing mode and leverage: 
def set_mode(symbol):
    """Устанавливает режим маржи и плечо по символу."""
    try:
        resp = session.switch_margin_mode(
            category='linear',
            symbol=symbol,
            tradeMode=mode,
            buyLeverage=leverage,
            sellLeverage=leverage
        )
        print(resp)
    except Exception as err:
        print(err)


# Getting number of decimal digits for price and qty
def get_precisions(symbol):
    """Определяет точность цены и количества для символа."""
    try:
        resp = session.get_instruments_info(
            category='linear',
            symbol=symbol
        )['result']['list'][0]
        price = resp['priceFilter']['tickSize']
        if '.' in price:
            price = len(price.split('.')[1])
        else:
            price = 0
        qty = resp['lotSizeFilter']['qtyStep']
        if '.' in qty:
            qty = len(qty.split('.')[1])
        else:
            qty = 0

        return price, qty
    except Exception as err:
        print(err)


# Placing order with Market price. Placing TP and SL as well
def place_order_market(symbol, side):
    """Выставляет рыночный ордер с TP/SL по MarkPrice."""
    price_precision = get_precisions(symbol)[0]
    qty_precision = get_precisions(symbol)[1]
    mark_price = session.get_tickers(
        category='linear',
        symbol=symbol
    )['result']['list'][0]['markPrice']
    mark_price = float(mark_price)
    print(f'Placing {side} order for {symbol}. Mark price: {mark_price}')
    order_qty = round(qty/mark_price, qty_precision)
    sleep(2)
    if side == 'buy':
        try:
            tp_price = round(mark_price + mark_price * tp, price_precision)
            sl_price = round(mark_price - mark_price * sl, price_precision)
            resp = session.place_order(
                category='linear',
                symbol=symbol,
                side='Buy',
                #https: // bybit - exchange.github.io / docs / v5 / order / create - order
                orderType='Market',
                qty=order_qty,
                takeProfit=tp_price,
                stopLoss=sl_price,
                tpTriggerBy='MarkPrice',
                slTriggerBy='MarkPrice'
            )
            print(resp)
        except Exception as err:
            print(err)

    if side == 'sell':
        try:
            tp_price = round(mark_price - mark_price * tp, price_precision)
            sl_price = round(mark_price + mark_price * sl, price_precision)
            resp = session.place_order(
                category='linear',
                symbol=symbol,
                side='Sell',
                orderType='Market',
                # https: // bybit - exchange.github.io / docs / v5 / order / create - order
                qty=order_qty,
                takeProfit=tp_price,
                stopLoss=sl_price,
                tpTriggerBy='MarkPrice',
                slTriggerBy='MarkPrice'
            )
            print(resp)
        except Exception as err:
            print(err)


# Some RSI strategy. Make your own using this example
def rsi_signal(symbol):
    """Пример RSI-логики (справочно)."""
    kl = klines(symbol)
    ema = ta.trend.ema_indicator(kl.Close, window=200)
    rsi = ta.momentum.RSIIndicator(kl.Close).rsi()
    if rsi.iloc[-3] < 30 and rsi.iloc[-2] < 30 and rsi.iloc[-1] > 30:
        return 'up'
    if rsi.iloc[-3] > 70 and rsi.iloc[-2] > 70 and rsi.iloc[-1] < 70:
        return 'down'
    else:
        return 'none'


def rsi_strat(symbol, period=14, overbought_threshold=70, oversold_threshold=30):
    """
    Стратегия, основанная на индексе относительной силы (RSI).

    Если RSI превышает уровень перекупленности (overbought_threshold), возвращается сигнал "Продажа".
    Если RSI опускается ниже уровня перепроданности (oversold_threshold), возвращается сигнал "Покупка".

    :param df: DataFrame с колонкой 'close', содержащей цены закрытия.
    :param period: Период для расчета RSI.
    :param overbought_threshold: Уровень перекупленности для RSI.
    :param oversold_threshold: Уровень перепроданности для RSI.
    :return: Сигнал "Покупка", "Продажа" или None.
    """
    kl = klines(symbol)
    df_copy = kl.copy()
    df_copy['RSI'] = ta.rsi(df_copy['Close'], length=period)

    if df_copy['RSI'].iloc[-1] > overbought_threshold and df_copy['RSI'].iloc[-2] <= overbought_threshold:
        return 'down'
    elif df_copy['RSI'].iloc[-1] < oversold_threshold and df_copy['RSI'].iloc[-2] >= oversold_threshold:
        return 'up'
    else:
        return 'none'



max_pos = 50    # Max current orders
symbols = get_tickers()     # getting all symbols from the Bybit Derivatives

# Infinite loop
while True:
    balance = get_balance()
    if balance == None:
        print('Cant connect to API')
    if balance != None:
        balance = float(balance)
        print(f'Balance: {balance}')
        pos = get_positions()
        print(f'You have {len(pos)} positions: {pos}')

        if len(pos) < max_pos:
            # Checking every symbol from the symbols list:
            for elem in symbols:
                pos = get_positions()
                if len(pos) >= max_pos:
                    print('Max limit pos')
                    break
                if elem in pos:
                    print(f'We have {elem} now in pos. Go next elem')
                    continue
                # Получаем торговый сигнал по RSI
                signal = rsi_strat(elem, period=14, overbought_threshold=70, oversold_threshold=30)
                if signal == 'up':
                    print(f'Found BUY signal for {elem}')
                    set_mode(elem)
                    sleep(2)
                    place_order_market(elem, 'buy')
                    sleep(5)
                if signal == 'down':
                    print(f'Found SELL signal for {elem}')
                    set_mode(elem)
                    sleep(2)
                    place_order_market(elem, 'sell')
                    sleep(5)
    # Пауза между итерациями
    print('Waiting 10 seconds')
    sleep(10)

