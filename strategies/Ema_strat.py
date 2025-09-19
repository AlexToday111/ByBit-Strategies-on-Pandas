"""
Бот для торговли на Bybit: стратегия на пересечении EMA (короткая и длинная).

Скрипт подключается к API Bybit (UNIFIED), перебирает USDT-тикеры, вычисляет EMA
через pandas_ta и выставляет рыночные ордера с TP/SL при пересечениях.

Параметры риска и торговли (tp, sl, timeframe, mode, leverage, qty) задаются ниже.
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
    """Возвращает текущий баланс в USDT (UNIFIED)."""
    try:
        resp = session.get_wallet_balance(accountType="UNIFIED", coin="USDT")['result']['list'][0]['coin'][0]['walletBalance']
        resp = float(resp)
        return resp
    except Exception as err:
        print(err)

print(f'Your balance: {get_balance()} USDT')


# Getting all available symbols from Derivatives market (like 'BTCUSDT', 'XRPUSDT', etc)
def get_tickers():
    """Возвращает список линейных деривативных символов в USDT (без USDC)."""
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
    """Возвращает DataFrame со свечами по символу, в хронологическом порядке."""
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
    """Устанавливает режим маржи и плечо для символа."""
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
    """Определяет точность цены и количества по символу."""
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
    """Пример RSI-логики (для справки)."""
    kl = klines(symbol)
    ema = ta.trend.ema_indicator(kl.Close, window=200)
    rsi = ta.momentum.RSIIndicator(kl.Close).rsi()
    if rsi.iloc[-3] < 30 and rsi.iloc[-2] < 30 and rsi.iloc[-1] > 30:
        return 'up'
    if rsi.iloc[-3] > 70 and rsi.iloc[-2] > 70 and rsi.iloc[-1] < 70:
        return 'down'
    else:
        return 'none'


def ema_strat(symbol, short_period=10, long_period=40):
    """
    Стратегия на основе экспоненциальных скользящих средних (EMA).

    Сравнивает короткую и длинную EMA.
    Если короткая EMA пересекает длинную EMA снизу вверх, возвращает сигнал "Покупка".
    Если короткая EMA пересекает длинную EMA сверху вниз, возвращает сигнал "Продажа".

    :param df: DataFrame с колонкой 'close', содержащей цены закрытия.
    :param short_period: Период для короткой EMA.
    :param long_period: Период для длинной EMA.
    :return: Сигнал "Покупка", "Продажа" или None.
    """

    kl = klines(symbol)
    df_copy = kl.copy()  # Копируем наш основной датафрейм по выбранному тикеру
    df_copy[f'EMA_{short_period}'] = ta.ema(df_copy['Close'],length=short_period)  # Короткая EMA через pandas_ta
    df_copy[f'EMA_{long_period}'] = ta.ema(df_copy['Close'], length=long_period)  # Длинная EMA через pandas_ta

    if df_copy[f'EMA_{short_period}'].iloc[-1] > df_copy[f'EMA_{long_period}'].iloc[-1] and \
            df_copy[f'EMA_{short_period}'].iloc[-2] <= df_copy[f'EMA_{long_period}'].iloc[-2]:
        return 'up'

    elif df_copy[f'EMA_{short_period}'].iloc[-1] < df_copy[f'EMA_{long_period}'].iloc[-1] and \
            df_copy[f'EMA_{short_period}'].iloc[-2] >= df_copy[f'EMA_{long_period}'].iloc[-2]:
        return 'down'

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
                # Получаем торговый сигнал по EMA (пересечение)
                signal = ema_strat(elem, short_period=10, long_period=40)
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
    # Пауза между итерациями опроса
    print('Waiting 10 seconds')
    sleep(10)

