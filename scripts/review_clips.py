"""Side-by-side review of encoded clips. No tray, settings, or input hooks."""
import sys
from pathlib import Path
from PyQt6.QtCore import Qt, QTimer, QElapsedTimer
from PyQt6.QtGui import QFontDatabase, QIcon, QKeySequence, QShortcut
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox, QSlider)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.video_pet import discover_skins, decode_webp_clip, _arrays_to_pixmaps, ICON_PATH


class Review(QWidget):
    def __init__(self, baseline):
        super().__init__()
        self.baseline = baseline
        font_file = Path('C:/Windows/Fonts/msyh.ttc')
        if font_file.is_file():
            QFontDatabase.addApplicationFont(str(font_file))
        self.setWindowTitle('GogaPet  ·  动作对比')
        self.setWindowIcon(QIcon(ICON_PATH))
        self.setStyleSheet("""
            QWidget { background:#eef2f3; color:#21333e; font: 15px 'Microsoft YaHei' }
            QPushButton, QComboBox { background:white; padding:7px 12px; border:1px solid #d4dce1; border-radius:6px }
            QPushButton:hover {background:#dedfe5}
            QPushButton#play {background:#006858; color:white; font-weight:bold}
            QLabel#caption {font-weight:bold; font-size:17px}
        """)
        self.skins = {s['id']:s for s in discover_skins()}
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.clock = QElapsedTimer()
        self.main = QVBoxLayout(self)
        self.main.setSpacing(10)
        tools = QHBoxLayout()
        self.main.addLayout(tools)
        self.skin = QComboBox()
        for sid in ['fri_hoodie','mon_suit','tue_shirt','wed_plaid','thu_knit','bear','piggy']:
            if sid in self.skins:
                self.skin.addItem(self.skins[sid]['name'], sid)
        tools.addWidget(self.skin)
        self.action = QComboBox()
        for text,tag in [('拍桌','slam'),('打字','typing'),('鼠标','mouse'),('待机','idle')]:
            self.action.addItem(text,tag)
        tools.addWidget(self.action)
        self.speed = QComboBox()
        for text,speed in [('原速',1.),('半速',.5),('1/3 速',1/3)]:
            self.speed.addItem(text,speed)
        tools.addWidget(self.speed)
        tools.addStretch()
        self.bg = QComboBox()
        for text,color in [('深色背景','#27333c'),('白色背景','#ffffff'),('灰色背景','#a4b0be')]:
            self.bg.addItem(text,color)
        tools.addWidget(self.bg)
        row = QHBoxLayout()
        self.main.addLayout(row)
        self.views = []
        for title in (['当前版','待确认版'] if baseline else ['待确认版']):
            col = QVBoxLayout()
            row.addLayout(col)
            label = QLabel(title)
            label.setObjectName('caption')
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            col.addWidget(label)
            view = QLabel()
            view.setFixedSize(440,440)
            col.addWidget(view)
            self.views.append(view)
        self.backdrop()
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.main.addWidget(self.slider)
        controls = QHBoxLayout()
        self.main.addLayout(controls)
        self.play = QPushButton('暂停')
        self.play.setObjectName('play')
        self.play.clicked.connect(self.toggle)
        controls.addWidget(self.play)
        for text,delta in [('上一帧',-1),('下一帧',1)]:
            button = QPushButton(text)
            button.clicked.connect(lambda _,d=delta:self.step(d))
            controls.addWidget(button)
        self.idx = QLabel()
        controls.addWidget(self.idx)
        controls.addStretch()
        controls.addWidget(QLabel('空格 播放或暂停     ← → 逐帧查看'))
        self.slider.valueChanged.connect(self.display)
        self.slider.sliderPressed.connect(self.pause)
        self.action.currentIndexChanged.connect(self.reload)
        self.skin.currentIndexChanged.connect(self.reload)
        self.bg.currentIndexChanged.connect(self.backdrop)
        self.speed.currentIndexChanged.connect(self.rebase)
        for key,call in [('Space',self.toggle),('Left',lambda:self.step(-1)),('Right',lambda:self.step(1))]:
            QShortcut(QKeySequence(key),self,activated=call)
        for item in self.findChildren(QWidget):
            item.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.reload()

    def backdrop(self):
        for view in self.views:
            view.setStyleSheet('background:'+self.bg.currentData()+';border-radius:12px')

    def reload(self):
        self.pause()
        sid = self.skin.currentData()
        tag = self.action.currentData()
        info = self.skins[sid]
        meta = info['meta']
        self.fps = meta.get(tag+'_fps',meta['fps'])
        folders = ([self.baseline/sid] if self.baseline else [])+[Path(info['dir'])]
        self.decks = []
        for folder in folders:
            path = folder/(tag+'.webp')
            if tag=='slam' and (folder/'slam_repaired.webp').exists():
                path = folder/'slam_repaired.webp'
            self.decks.append(_arrays_to_pixmaps(decode_webp_clip(str(path))))
        self.count = min(map(len,self.decks))
        self.slider.setRange(0,self.count-1)
        self.slider.setValue(0)
        self.display(0)
        self.toggle()

    def display(self,i):
        for view,deck in zip(self.views,self.decks):
            view.setPixmap(deck[i])
        self.idx.setText(f'  {i+1:02d} / {self.count} 帧')

    def pause(self):
        self.timer.stop()
        self.play.setText('播放')

    def rebase(self):
        self.start = self.slider.value()
        self.clock.start()

    def toggle(self):
        if self.timer.isActive():
            self.pause()
        else:
            self.rebase()
            self.play.setText('暂停')
            self.timer.start(10)

    def tick(self):
        frame = int(self.clock.elapsed()*.001*self.fps*self.speed.currentData())
        self.slider.setValue((self.start+frame)%self.count)

    def step(self,delta):
        self.pause()
        self.slider.setValue((self.slider.value()+delta)%self.count)


if __name__=='__main__':
    app=QApplication(sys.argv)
    win=Review(Path(sys.argv[1]) if len(sys.argv)>1 else None)
    win.show()
    sys.exit(app.exec())
