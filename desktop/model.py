"""Pure chart calculations; no UI, network or trading dependencies."""
from bisect import bisect_right
from datetime import datetime, timezone
from zoneinfo import ZoneInfo


def sma(values, period=20):
    result=[]; total=0.
    for i,value in enumerate(values):
        total+=value
        if i>=period:total-=values[i-period]
        result.append(total/period if i>=period-1 else None)
    return result


def ema(values,period=20):
    result=[];value=None;alpha=2/(period+1)
    for i,current in enumerate(values):
        if i==period-1:value=sum(values[:period])/period
        elif value is not None:value=alpha*current+(1-alpha)*value
        result.append(value)
    return result


def bollinger(values,period=20):
    means=sma(values,period);upper=[];lower=[]
    for i,mean in enumerate(means):
        deviation=(sum((v-mean)**2 for v in values[i-period+1:i+1])/period)**.5 if mean is not None else None
        upper.append(mean+2*deviation if mean is not None else None)
        lower.append(mean-2*deviation if mean is not None else None)
    return upper,means,lower


def rsi(values,period=14):
    result=[None]*len(values)
    if len(values)<=period:return result
    gains=[max(0,values[i]-values[i-1]) for i in range(1,len(values))]
    losses=[max(0,values[i-1]-values[i]) for i in range(1,len(values))]
    gain=sum(gains[:period])/period;loss=sum(losses[:period])/period
    for i in range(period,len(values)):
        if i>period:
            gain=(gain*(period-1)+gains[i-1])/period
            loss=(loss*(period-1)+losses[i-1])/period
        result[i]=50 if gain==loss==0 else 100 if loss==0 else 100-100/(1+gain/loss)
    return result


def broker_time(utc,clock):
    if clock=='constant_minus_2h':return int(utc)+7200
    if clock=='constant_minus_3h':return int(utc)+10800
    if clock=='ny_plus_7_hypothesis':
        local=datetime.fromtimestamp(utc,timezone.utc).astimezone(ZoneInfo('America/New_York'))
        return int(utc)+25200+int(local.utcoffset().total_seconds())
    raise ValueError('此时间路径尚不支持精确成交定位')


def candle_index(times,stamp):
    index=bisect_right(times,stamp)-1
    return index if index>=0 else None


def merge_bars(old,new,limit=10000):
    merged={b['time']:b for b in old}
    merged.update({b['time']:b for b in new})
    return sorted(merged.values(),key=lambda b:b['time'])[-limit:]
