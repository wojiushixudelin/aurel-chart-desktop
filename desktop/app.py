"""AUREL Chart Windows desktop entry point."""
import json
from pathlib import Path
import sys
import time
from datetime import datetime,timezone

from PySide6.QtCore import Qt,QThread,QTimer,Signal,QStandardPaths
from PySide6.QtGui import QColor,QFont,QIcon
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,
    QLabel,QPushButton,QComboBox,QSplitter,QTableWidget,QTableWidgetItem,QHeaderView,
    QLineEdit,QDialog,QDialogButtonBox,QFormLayout,QCheckBox,QMessageBox)

from .chart import Chart,UP,DOWN
from .connection import Worker,ORIGIN,load_key,save_key
from .model import merge_bars,broker_time


STYLE='''
QMainWindow,QDialog{background:#f3f5f8;color:#27374e;font-family:"Microsoft YaHei UI";font-size:12px}
QLabel{color:#45546b} QLabel#brand{font-size:21px;font-weight:700;color:#142b4e;letter-spacing:3px}
QLabel#subtitle{color:#8995a7;font-size:11px} QLabel#summary{background:#eaf0fa;color:#335d9c;padding:12px;border-radius:6px}
QPushButton,QComboBox,QLineEdit{background:white;border:1px solid #dce3ed;border-radius:5px;padding:7px 10px;color:#3b4b63}
QPushButton:hover{background:#e9f0ff;border-color:#7295db} QPushButton:disabled{color:#a4aebe;background:#f4f6f9}
QPushButton#primary{background:#3568c0;color:white;border:0} QCheckBox{padding:5px;color:#536581}
QTableWidget{background:white;border:1px solid #e1e7ef;gridline-color:#f1f4f8;selection-background-color:#e9f0ff;selection-color:#234878;border-radius:5px}
QHeaderView::section{background:#f8fafc;color:#6f7e92;border:0;border-bottom:1px solid #e6ebf2;padding:8px;font-weight:500}
QSplitter::handle{background:#e6ebf2} QStatusBar{background:#eaf0f7;color:#667c98}
'''


def table(headers):
    view=QTableWidget(0,len(headers));view.setHorizontalHeaderLabels(headers)
    view.verticalHeader().hide();view.setAlternatingRowColors(False)
    view.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    view.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    view.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    view.horizontalHeader().setStretchLastSection(True)
    view.setShowGrid(False);return view


class Window(QMainWindow):
    request=Signal(str,int,str,str,object)

    def __init__(self):
        super().__init__();self.setWindowTitle('AUREL Chart · 策略复盘工作台');self.resize(1440,920)
        self.path=Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))/'desktop.key'
        self.settings_path=self.path.with_name('server.connection')
        try:config=json.loads(load_key(self.settings_path) or '{}')
        except ValueError:config={}
        self.origin=config.get('origin','');self.key=config.get('key','');self.generation=0;self.busy=False;self.pending=[]
        self.strategy_page=1;self.trade_page=1;self.rows=[];self.trades=[];self.selected=None;self.has_more=True
        self.mode='latest';self.last_received=None;self.marker_identity=None;self.marker_trades=[]
        self.failures=0;self.retry_after=0
        self.worker=Worker();self.thread=QThread(self);self.worker.moveToThread(self.thread)
        self.request.connect(self.worker.fetch);self.worker.completed.connect(self.received)
        self.thread.finished.connect(self.worker.deleteLater);self.thread.start()
        base=QWidget();self.setCentralWidget(base);layout=QVBoxLayout(base);layout.setContentsMargins(22,18,22,12);layout.setSpacing(12)
        head=QHBoxLayout();brand=QLabel('AUREL  /  CHART');brand.setObjectName('brand');head.addWidget(brand)
        sub=QLabel('原生看盘 · 策略研究');sub.setObjectName('subtitle');head.addWidget(sub);head.addStretch()
        self.connection=QLabel('尚未连接');head.addWidget(self.connection)
        button=QPushButton('服务器连接');button.clicked.connect(self.settings);head.addWidget(button);layout.addLayout(head)
        toolbar=QHBoxLayout();self.symbol=QComboBox();self.symbol.addItems(['XAUUSD','XAGUSD','BTCUSD']);toolbar.addWidget(self.symbol)
        self.frame=QComboBox()
        for title,value in [('年','Y1'),('季','Q1'),('月','MN1'),('日','D1'),('4小时','H4'),('1小时','H1'),('30分钟','M30'),('15分钟','M15'),('5分钟','M5'),('1分钟','M1')]:self.frame.addItem(title,value)
        self.frame.setCurrentIndex(7);toolbar.addWidget(self.frame)
        self.chart=Chart()
        for title in ['MA20','EMA50','BOLL','RSI14','VOL']:
            check=QCheckBox(title);check.setChecked(title in self.chart.indicators)
            check.toggled.connect(lambda enabled,n=title:self.indicator(n,enabled));toolbar.addWidget(check)
        toolbar.addStretch();older=QPushButton('加载更早');older.clicked.connect(self.history);toolbar.addWidget(older)
        latest=QPushButton('回到最新');latest.clicked.connect(self.latest);toolbar.addWidget(latest)
        refresh=QPushButton('刷新');refresh.clicked.connect(self.reload);toolbar.addWidget(refresh);layout.addLayout(toolbar)
        self.symbol.currentTextChanged.connect(self.change_symbol);self.frame.currentIndexChanged.connect(self.change_frame)
        splitter=QSplitter(Qt.Orientation.Horizontal);layout.addWidget(splitter,1)
        side=QWidget();side_layout=QVBoxLayout(side);side_layout.setContentsMargins(0,0,0,0)
        side_layout.addWidget(QLabel('策略档案  /  按年化收益排序'))
        self.search=QLineEdit();self.search.setPlaceholderText('策略名称，例如 breakout · Enter 搜索');self.search.returnPressed.connect(self.search_strategies);side_layout.addWidget(self.search)
        self.strategy_table=table(['策略 / 批次','年化 %','净收益 $']);side_layout.addWidget(self.strategy_table,1)
        self.strategy_table.horizontalHeader().setStretchLastSection(False)
        self.strategy_table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        for column,width in [(1,70),(2,90)]:
            self.strategy_table.horizontalHeader().setSectionResizeMode(column,QHeaderView.ResizeMode.Fixed)
            self.strategy_table.setColumnWidth(column,width)
        self.strategy_table.cellClicked.connect(self.select_strategy)
        self.strategy_label=QLabel('—');self.prev_strategy=QPushButton('上一页');self.next_strategy=QPushButton('下一页')
        pages=QHBoxLayout();pages.addWidget(self.prev_strategy);pages.addWidget(self.strategy_label);pages.addWidget(self.next_strategy);side_layout.addLayout(pages)
        self.prev_strategy.clicked.connect(lambda:self.page_strategies(-1));self.next_strategy.clicked.connect(lambda:self.page_strategies(1));splitter.addWidget(side)
        content=QWidget();right=QVBoxLayout(content);right.setContentsMargins(0,0,0,0);right.setSpacing(9)
        self.summary=QLabel('选择策略，查看已归档的回测成交和盈亏。');self.summary.setObjectName('summary');self.summary.setWordWrap(True);right.addWidget(self.summary)
        vertical=QSplitter(Qt.Orientation.Vertical);vertical.addWidget(self.chart)
        trades_panel=QWidget();tl=QVBoxLayout(trades_panel);tl.setContentsMargins(0,0,0,0)
        trade_head=QHBoxLayout();self.trade_label=QLabel('历史回测成交 · 非真实成交');trade_head.addWidget(self.trade_label);trade_head.addStretch()
        self.cost=QComboBox();self.cost.addItem('基础成本','base');self.cost.addItem('压力成本','stress');self.cost.currentIndexChanged.connect(self.change_cost);trade_head.addWidget(self.cost)
        self.prev_trade=QPushButton('上一页');self.next_trade=QPushButton('下一页');trade_head.addWidget(self.prev_trade);trade_head.addWidget(self.next_trade)
        self.prev_trade.clicked.connect(lambda:self.page_trades(-1));self.next_trade.clicked.connect(lambda:self.page_trades(1));tl.addLayout(trade_head)
        self.trade_table=table(['进场时间 UTC','方向','手数','进场价','出场价','净盈亏 $','退出原因']);tl.addWidget(self.trade_table);self.trade_table.cellClicked.connect(self.focus_trade)
        vertical.addWidget(trades_panel);vertical.setSizes([540,230]);right.addWidget(vertical,1)
        self.foot=QLabel('行情时间：券商服务器时间；成交标记按所选策略的归档时间假设对齐。');self.foot.setObjectName('subtitle');right.addWidget(self.foot)
        splitter.addWidget(content);splitter.setSizes([420,1020]);self.chart.need_history.connect(self.history)
        self.chart.hovered.connect(self.statusBar().showMessage)
        self.timer=QTimer(self);self.timer.setInterval(5000);self.timer.timeout.connect(self.poll);self.timer.start()
        if self.key:QTimer.singleShot(0,self.reload)

    def indicator(self,name,enabled):
        if enabled:self.chart.indicators.add(name)
        else:self.chart.indicators.discard(name)
        self.chart.update()

    def settings(self):
        dialog=QDialog(self);dialog.setWindowTitle('安全直连 · 只读连接');form=QFormLayout(dialog)
        form.addRow(QLabel('直连用户指定的 HTTPS 服务器；不会获取下单权限。'))
        origin=QLineEdit(self.origin);origin.setPlaceholderText('https://your-server.example');form.addRow('服务器地址',origin)
        key=QLineEdit();key.setEchoMode(QLineEdit.EchoMode.Password);key.setText(self.key);form.addRow('桌面只读密钥',key)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);form.addRow(buttons)
        if dialog.exec() and key.text().strip():
            from urllib.parse import urlsplit
            value=origin.text().strip().rstrip('/');parsed=urlsplit(value)
            if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment:
                QMessageBox.warning(self,'服务器地址无效','请输入不含路径和登录信息的 HTTPS 地址');return
            self.origin=value;self.key=key.text().strip()
            save_key(self.settings_path,json.dumps(dict(origin=self.origin,key=self.key)));self.reload()

    def enqueue(self,kind,params):
        if not self.key:self.connection.setText('请先配置桌面只读密钥');return
        job=(kind,self.generation,params)
        if job not in self.pending:self.pending.append(job)
        self.dispatch()

    def dispatch(self):
        if self.busy or not self.pending:return
        kind,generation,params=self.pending.pop(0);self.busy=True
        self.active=(kind,params);self.connection.setText('正在同步服务器…')
        self.request.emit(kind,generation,self.origin,self.key,params)

    def invalidate(self):
        self.generation+=1;self.pending=[]

    def reload(self):
        self.invalidate();self.mode='latest';self.has_more=True
        self.enqueue('strategies',self.strategy_params());self.load_bars();
        if self.selected:self.load_trades()

    def strategy_params(self):return dict(symbol=self.symbol.currentText(),page=self.strategy_page,search=self.search.text().strip())

    def load_bars(self,before=None,limit=1500):
        args=dict(symbol=self.symbol.currentText(),frame=self.frame.currentData(),limit=limit)
        if before is not None:args['before']=before
        self.enqueue('bars',args)

    def load_trades(self):
        if self.selected:
            identity=(self.selected['batch'],self.selected['ordinal'],self.cost.currentData())
            self.enqueue('trades',dict(batch=self.selected['batch'],ordinal=self.selected['ordinal'],page=self.trade_page,cost=self.cost.currentData(),markers=identity!=self.marker_identity))

    def change_symbol(self):
        self.strategy_page=1;self.selected=None;self.trade_page=1;self.trades=[]
        self.trade_table.setRowCount(0);self.summary.setText('请选择该品种的策略');self.chart.set_trades([],'');self.chart.set_bars([],True);self.reload()

    def change_frame(self):
        self.invalidate();self.has_more=True;self.mode='latest';self.chart.set_bars([],True);self.load_bars()
        if self.selected:self.load_trades()

    def search_strategies(self):
        self.invalidate();self.strategy_page=1;self.enqueue('strategies',self.strategy_params())

    def page_strategies(self,delta):
        self.invalidate();self.strategy_page=max(1,self.strategy_page+delta);self.enqueue('strategies',self.strategy_params())

    def select_strategy(self,row,col):
        self.invalidate();self.selected=self.rows[row];self.trade_page=1;self.trades=[];self.chart.set_trades([],'')
        self.summary.setText('正在读取已归档成交…');self.load_trades()

    def change_cost(self):
        self.invalidate();self.trade_page=1;self.chart.set_trades([],'');self.load_trades()

    def page_trades(self,delta):
        self.invalidate();self.trade_page=max(1,self.trade_page+delta);self.load_trades()

    def history(self):
        if not self.chart.bars or self.busy or not self.has_more:return
        if len(self.chart.bars)>=10000:
            self.statusBar().showMessage('已达 10,000 根内存上限；选择成交可直接定位其历史区间');return
        self.mode='history';self.load_bars(self.chart.bars[0]['time'])

    def latest(self):
        self.invalidate();self.mode='latest';self.chart.set_bars([],True);self.load_bars()

    def poll(self):
        if self.isMinimized() or self.busy or self.pending or not self.key or self.mode!='latest' or time.monotonic()<self.retry_after:return
        if self.chart.end<len(self.chart.bars)-1:return
        self.load_bars(limit=150)

    def focus_trade(self,row,col):
        if row>=len(self.trades):return
        trade=self.trades[row]
        try:stamp=broker_time(trade['entry_time'],self.selected['clock'])
        except ValueError as exc:self.statusBar().showMessage(str(exc));return
        if not self.chart.times or stamp<self.chart.times[0] or stamp>self.chart.times[-1]:
            self.invalidate();self.mode='trade';self.focus_pending=trade
            self.chart.set_bars([],True)
            # Fetch candles both before and after entry using the selected frame.
            seconds={'M1':60,'M5':300,'M15':900,'M30':1800,'H1':3600,'H4':14400,'D1':86400,'MN1':2678400,'Q1':8035200,'Y1':31622400}[self.frame.currentData()]
            self.load_bars(before=min(9999999999,stamp+seconds*120),limit=300)
        else:self.chart.focus_trade(trade)

    def received(self,kind,generation,data,error):
        params=self.active[1];self.busy=False
        if generation!=self.generation:self.dispatch();return
        if error:
            self.failures+=1;self.retry_after=time.monotonic()+min(60,5*2**min(self.failures,4))
            self.connection.setText('连接中断 · 保留历史快照');self.statusBar().showMessage(error)
            self.dispatch();return
        self.failures=0;self.retry_after=0
        self.last_received=time.time();self.connection.setText('HTTPS 直连 · 只读已连接')
        if kind=='strategies':
            self.rows=data['rows'];self.strategy_table.setRowCount(len(self.rows))
            for i,r in enumerate(self.rows):
                title=f"{r.get('candidate','策略')}\n{r['batch']} · {r.get('clock','')}"
                for col,value in enumerate([title,f"{r.get('annual_return_pct',0) or 0:.2f}",f"{r.get('net',0):+,.2f}"]):
                    item=QTableWidgetItem(value);item.setToolTip(title);self.strategy_table.setItem(i,col,item)
                self.strategy_table.setRowHeight(i,55)
            self.strategy_label.setText(f"{data['page']} / {max(1,(data['total']+49)//50)}")
            self.prev_strategy.setEnabled(data['page']>1);self.next_strategy.setEnabled(data['page']*50<data['total'])
        elif kind=='bars':
            before=params.get('before');prepend=before is not None and bool(self.chart.bars)
            bars=merge_bars(self.chart.bars,data['bars'])
            self.chart.set_bars(bars,reset=not self.chart.bars,prepend=prepend)
            if before is not None or params.get('limit',0)>150:self.has_more=data['has_more']
            if self.chart.bars:
                stamp=self.chart.bars[-1]['time'];date=datetime.fromtimestamp(stamp,timezone.utc).strftime('%Y-%m-%d %H:%M')
                self.foot.setText(f"服务器缓存 K 线 · 最新柱 {date} 券商时间 · {len(bars):,} 根 · 5秒增量检查 · 非逐 tick 报价")
            if hasattr(self,'focus_pending'):
                self.chart.focus_trade(self.focus_pending);del self.focus_pending
        elif kind=='trades':
            self.trades=data['trades'];m=data['metrics']
            if params.get('markers'):
                self.marker_trades=data.get('markers') or [];self.marker_identity=(params['batch'],params['ordinal'],params['cost'])
            self.chart.set_trades(self.marker_trades,m.get('clock',''))
            self.summary.setText(f"{m.get('candidate','策略')}  /  {m.get('clock','')}\n"
                f"归档年化 {m.get('annual_return_pct',0) or 0:.2f}%    净收益 ${m.get('net',0):+,.2f}    胜率 {m.get('win_rate',0):.1f}%    "
                f"回撤 {m.get('sampled_drawdown',m.get('drawdown',0)):.2f}%    {self.cost.currentText()} · 历史回测")
            self.trade_table.setRowCount(len(self.trades))
            for i,t in enumerate(self.trades):
                vals=[datetime.fromtimestamp(t['entry_time'],timezone.utc).strftime('%Y-%m-%d %H:%M'),'买入' if t['direction']>0 else '卖出',
                    f"{t['volume']:.2f}",f"{t['entry']:.3f}",f"{t['exit']:.3f}",f"{t['net']:+.2f}",t.get('reason','')]
                for col,value in enumerate(vals):
                    item=QTableWidgetItem(value)
                    if col==5:item.setForeground(QColor(UP if t['net']>=0 else DOWN))
                    self.trade_table.setItem(i,col,item)
            self.prev_trade.setEnabled(data['page']>1);self.next_trade.setEnabled(data['page']*50<data['total'])
            self.trade_label.setText(f"回测成交 {data['total']} 笔 · 第 {data['page']} 页 · 图上 {len(self.marker_trades)} 笔"+('（已达5000笔显示上限）' if data['total']>5000 else ''))
            if not data['details_retained'] or not data['total']:self.trade_label.setText('该路径未保留可用成交明细；不生成模拟标记')
        self.dispatch()

    def closeEvent(self,event):
        self.timer.stop();self.pending=[];self.thread.quit()
        if not self.thread.wait(10000):
            self.statusBar().showMessage('等待网络请求退出…');event.ignore();QTimer.singleShot(1000,self.close);return
        event.accept()


def main():
    app=QApplication(sys.argv);app.setApplicationName('AurelChart');app.setOrganizationName('AUREL')
    app.setStyle('Fusion');app.setStyleSheet(STYLE);app.setFont(QFont('Microsoft YaHei UI',9))
    icon=Path(sys._MEIPASS)/'icon.ico' if getattr(sys,'frozen',False) else Path(__file__).with_name('icon.ico')
    app.setWindowIcon(QIcon(str(icon)))
    window=Window();window.show();sys.exit(app.exec())


if __name__=='__main__':main()
