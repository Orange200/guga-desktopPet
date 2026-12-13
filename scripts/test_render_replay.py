"""Offline Qt replay: exercise the real clip loader, timer and translucent paint path."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
from pathlib import Path
from unittest.mock import patch
from test_interaction import Detector, pet, QApplication
from verify_work_skins import HEIGHTS

def replay():
    app=QApplication.instance() or QApplication([])
    settings=dict(skin='fri_hoodie',auto_weekday=False,size=300,
                  always_on_top=False,show_key_popups=False)
    fake=Detector()
    with patch.object(pet,'load_settings',return_value=settings), \
         patch.object(pet,'save_settings'), \
         patch.object(pet,'GlobalInputDetector',return_value=fake), \
         patch.object(pet.VideoPetWidget,'_setup_tray'), \
         patch.object(pet.VideoPetWidget,'_restore_position'), \
         patch.object(pet,'OFFWORK_PATH',''), \
         patch.object(pet,'TODOS_PATH',str(Path('work_preview/no-user-data.json'))):
        w=pet.VideoPetWidget()
        for timer in (w._timer,w._topmost_timer,w._weekday_timer):timer.stop()
        w._offwork_mode=False
        for sid,size in [('fri_hoodie',300),('bear',440),('mon_suit',300),('tue_shirt',440),('thu_knit',300),('wed_plaid',440)]:
            if w._skin_id!=sid:w.set_skin(sid,save=False)
            assert w._loader.wait(30000)
            app.processEvents()
            assert len(w.slam_frames)==51 and w.slam_impact_frame==38
            assert len(w.typing_frames)==len(w.mouse_frames)==97
            w.setFixedSize(size,size)
            w._last_tick=100.
            seen=set()
            bridge=[]
            assert len(w.reach_frames)==(0 if sid=='bear' else 8)
            assert len(w._typing_return)==(0 if sid=='bear' else 97)
            for i in range(300):
                fake.value=([],42<=i<154,i==154,i<35,True)
                with patch.object(pet.time,'perf_counter',return_value=100+(i+1)/60):
                    w._tick()
                if w._state=='reach':
                    frame=w._current_clip_and_index()[2]
                    bridge.append(frame)
                    img=w.grab().toImage()
                    for x,y in ((316,303),(275,404),(396,401)):
                        assert img.pixelColor(round(x*img.width()/440),round(y*img.height()/440)).alpha()>=235
                if w._state=='slam':
                    n=w._current_clip_and_index()[2]
                    if n in seen:continue
                    seen.add(n)
                    img=w.grab().toImage()
                    for x in (99,180,257,298):
                        px=img.pixelColor(round(x*img.width()/440),round(HEIGHTS[n]*img.height()/440))
                        assert px.alpha()>=245 and px.red()>90,(sid,n,x,px.getRgb())
            assert set(range(20,43))<=seen and w._state=='idle',(sid,seen,w._state)
            if sid!='bear':
                assert bridge==list(range(8))+list(reversed(range(8))),(sid,bridge)
            print('Qt replay OK',sid,size,len(seen),flush=True)
        w.timer_card.close()
        w.todo_win.close()
        w.close()
if __name__=='__main__':replay()
