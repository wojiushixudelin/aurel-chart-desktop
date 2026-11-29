"""Native QPainter chart: visible-range rendering, no browser or render loop."""
from datetime import datetime, timezone
from bisect import bisect_left, bisect_right

from PySide6.QtCore import Qt, QPointF, QRectF, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPainterPath, QPolygonF
from PySide6.QtWidgets import QWidget

from .model import sma, ema, bollinger, rsi, broker_time

UP='#139a81'; DOWN='#df5765'; INK='#33455d'; MUTED='#8391a3'


class Chart(QWidget):
    need_history=Signal()
    hovered=Signal(str)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(450,300);self.setMouseTracking(True)
        self.bars=[];self.times=[];self.trades=[];self.clock=''
        self.indicators={'MA20','EMA50','VOL'};self.lines={}
        self.visible=120;self.end=0;self.cursor=None;self.drag=None;self.active_trade=None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName('K线图；滚轮缩放，拖动平移，方向键移动，Home加载历史，End回到最新')

    def set_bars(self,bars,reset=False,prepend=False):
        old_end_stamp=self.times[max(0,min(len(self.times)-1,int(self.end)-1))] if self.times and self.end else None
        at_end=not self.bars or self.end>=len(self.bars)-1
        self.bars=bars;self.times=[b['time'] for b in bars]
        if reset or (at_end and not prepend):self.end=len(bars)
        elif old_end_stamp is not None:self.end=bisect_right(self.times,old_end_stamp)
        close=[b['close'] for b in bars]
        self.lines={'MA20':sma(close),'EMA50':ema(close,50),'RSI14':rsi(close)}
        self.lines.update(zip(('BB Upper','BB Mid','BB Lower'),bollinger(close)))
        self.update()

    def set_trades(self,trades,clock):
        self.trades=[];self.clock=clock;self.active_trade=None
        try:
            for trade in trades:
                self.trades.append((broker_time(trade['entry_time'],clock),broker_time(trade['exit_time'],clock),trade))
        except (ValueError,KeyError):self.trades=[]
        self.update()

    def focus_trade(self,trade):
        if not self.times:return
        try:stamp=broker_time(trade['entry_time'],self.clock)
        except ValueError:return
        self.active_trade=trade;i=bisect_right(self.times,stamp)-1
        self.end=min(len(self.bars),max(self.visible,i+self.visible//2));self.update()

    def latest(self):self.end=len(self.bars);self.update()

    def bounds(self):
        right=min(len(self.bars),max(1,int(self.end)));left=max(0,right-self.visible)
        return left,right

    def paintEvent(self,event):
        p=QPainter(self);p.fillRect(self.rect(),QColor('#ffffff'))
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        left,right=self.bounds();bars=self.bars[left:right]
        if not bars:
            p.setPen(QColor(MUTED));p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,'连接服务器后加载真实历史 K 线');return
        w=self.width()-82;h=self.height();price_h=h*(.63 if 'RSI14' in self.indicators else .77)
        top=38;bottom=price_h
        lo=min(b['low'] for b in bars);hi=max(b['high'] for b in bars)
        pad=max((hi-lo)*.09,.01);lo-=pad;hi+=pad
        dx=w/max(1,len(bars))
        def x(i):return (i-left+.5)*dx
        def y(price):return bottom-(price-lo)/(hi-lo)*(bottom-top)
        p.setPen(QColor('#edf1f5'))
        for i in range(6):
            yy=top+(bottom-top)*i/5;p.drawLine(QPointF(0,yy),QPointF(w,yy))
            p.setPen(QColor(MUTED));p.drawText(QRectF(w+9,yy-8,70,18),f'{hi-(hi-lo)*i/5:,.2f}');p.setPen(QColor('#edf1f5'))
        for i in range(left,right,max(1,len(bars)//6)):
            xx=x(i);p.drawLine(QPointF(xx,top),QPointF(xx,h-24))
            p.setPen(QColor(MUTED));p.drawText(QRectF(xx-45,h-21,95,18),Qt.AlignmentFlag.AlignCenter,
                datetime.fromtimestamp(self.times[i],timezone.utc).strftime('%m-%d %H:%M'));p.setPen(QColor('#edf1f5'))
        volume_max=max(max(b.get('volume',0) for b in bars),1)
        for i,b in enumerate(bars,left):
            color=QColor(UP if b['close']>=b['open'] else DOWN);xx=x(i)
            p.setPen(QPen(color,1));p.drawLine(QPointF(xx,y(b['high'])),QPointF(xx,y(b['low'])))
            p.fillRect(QRectF(xx-max(.6,dx*.3),min(y(b['open']),y(b['close'])),max(1,dx*.6),max(1,abs(y(b['close'])-y(b['open'])))),color)
            if 'VOL' in self.indicators:
                color.setAlpha(90);vheight=b.get('volume',0)/volume_max*h*.12
                p.fillRect(QRectF(xx-dx*.3,price_h+18+h*.12-vheight,max(1,dx*.6),vheight),color)
        p.save();p.setClipRect(QRectF(0,top,w,bottom-top))
        for name,color in [('MA20','#dba447'),('EMA50','#4d78d9'),('BB Upper','#9f8bd1'),('BB Mid','#bbb0d2'),('BB Lower','#9f8bd1')]:
            if name not in self.indicators and not (name.startswith('BB') and 'BOLL' in self.indicators):continue
            path=QPainterPath();started=False
            for i in range(left,right):
                value=self.lines[name][i]
                if value is None:continue
                pt=QPointF(x(i),y(value))
                if not started:path.moveTo(pt);started=True
                else:path.lineTo(pt)
            p.setPen(QPen(QColor(color),1.3));p.drawPath(path)
        # Only the visible range is painted. Archived UTC points are explicitly
        # mapped to the selected path's broker-wall assumption.
        for enter,exit_,trade in self.trades:
            if exit_<self.times[left] or enter>self.times[right-1]:continue
            a=bisect_right(self.times,enter)-1;b=bisect_right(self.times,exit_)-1
            if a<0 or b<0:continue
            if enter>self.times[-1] or exit_>self.times[-1]:continue
            color=QColor(UP if trade['net']>=0 else DOWN)
            p.setPen(QPen(color,1.4,Qt.PenStyle.DashLine));p.drawLine(QPointF(x(a),y(trade['entry'])),QPointF(x(b),y(trade['exit'])))
            for index,price,label in [(a,trade['entry'],'买' if trade['direction']>0 else '卖'),(b,trade['exit'],f"${trade['net']:+.2f}")]:
                if not left<=index<right:continue
                xx=x(index);yy=y(price);p.setBrush(color);p.setPen(color)
                p.drawEllipse(QPointF(xx,yy),3.5,3.5)
                p.drawText(QRectF(xx+5,yy-22,100,20),label)
        if self.active_trade:
            for key,label,color in [('entry','入场','#6385b3'),('stop','止损',DOWN),('target','止盈',UP)]:
                price=self.active_trade.get(key)
                if price is None or not lo<=price<=hi:continue
                yy=y(price);p.setPen(QPen(QColor(color),1,Qt.PenStyle.DashLine));p.drawLine(QPointF(0,yy),QPointF(w,yy))
                p.drawText(QRectF(10,yy-21,180,19),f'{label}  {price:,.3f}')
        p.restore()
        if 'RSI14' in self.indicators:
            base=h*.86;height=h*.10
            p.setPen(QColor(MUTED));p.drawText(8,int(base-5),'RSI 14')
            for level in (30,70):
                yy=base+height*(1-level/100);p.setPen(QColor('#e5eaf1'));p.drawLine(QPointF(0,yy),QPointF(w,yy))
            path=QPainterPath();started=False
            for i in range(left,right):
                value=self.lines['RSI14'][i]
                if value is None:continue
                point=QPointF(x(i),base+height*(1-value/100))
                if not started:path.moveTo(point);started=True
                else:path.lineTo(point)
            p.setPen(QPen(QColor('#8b6bc0'),1.2));p.drawPath(path)
        last=bars[-1];p.setPen(QColor(INK));p.drawText(12,23,
            f"O {last['open']:,.2f}   H {last['high']:,.2f}   L {last['low']:,.2f}   C {last['close']:,.2f}")
        if self.cursor and 0<=self.cursor.x()<w:
            p.setPen(QPen(QColor('#8a98ab'),1,Qt.PenStyle.DotLine));p.drawLine(QPointF(self.cursor.x(),top),QPointF(self.cursor.x(),h-24));p.drawLine(QPointF(0,self.cursor.y()),QPointF(w,self.cursor.y()))
            i=min(right-1,max(left,left+int(self.cursor.x()/dx)));b=self.bars[i]
            self.hovered.emit(datetime.fromtimestamp(b['time'],timezone.utc).strftime('%Y-%m-%d %H:%M')+f"  券商时间   O {b['open']:.3f}  H {b['high']:.3f}  L {b['low']:.3f}  C {b['close']:.3f}")
        p.end()

    def wheelEvent(self,event):
        self.visible=max(20,min(1500,int(self.visible*(.8 if event.angleDelta().y()>0 else 1.25))));self.update()

    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:self.drag=(event.position().x(),self.end)

    def mouseMoveEvent(self,event):
        self.cursor=event.position()
        if self.drag:
            step=(self.drag[0]-event.position().x())/max(1,self.width()-82)*self.visible
            self.end=max(min(self.visible,len(self.bars)),min(len(self.bars),self.drag[1]+step))
        self.update()

    def mouseReleaseEvent(self,event):
        self.drag=None
        if self.bounds()[0]<30:self.need_history.emit()

    def leaveEvent(self,event):self.cursor=None;self.update()

    def keyPressEvent(self,event):
        if event.key()==Qt.Key.Key_End:self.latest()
        elif event.key()==Qt.Key.Key_Home:self.need_history.emit()
        elif event.key() in (Qt.Key.Key_Left,Qt.Key.Key_Right):
            self.end=max(min(self.visible,len(self.bars)),min(len(self.bars),self.end+(-10 if event.key()==Qt.Key.Key_Left else 10)));self.update()
        else:super().keyPressEvent(event)
