"""Deterministic input replay; never sends keys to the user's desktop."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import unittest
from unittest.mock import patch
import numpy as np
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QApplication
from src.input_motion import MouseMotionAccumulator
from src import video_pet as pet

class Detector:
    value=([],False,False,False,True)
    def poll(self):return self.value

class Interaction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        settings={'skin':'bear','auto_weekday':False,'size':300,'always_on_top':False,'show_key_popups':False}
        with patch.object(pet,'load_settings',return_value=settings),patch.object(pet.VideoPetWidget,'set_skin'),patch.object(pet.VideoPetWidget,'_setup_tray'),patch.object(pet.VideoPetWidget,'_restore_position'):
            self.w=pet.VideoPetWidget()
        for timer in [self.w._timer,self.w._weekday_timer,self.w._topmost_timer]:timer.stop()
        self.clock=100.;self.w._last_tick=self.clock
        self.d=Detector();self.w.input_detector=self.d
        pm=QPixmap(8,8);pm.fill();arr=np.zeros((8,8,4),np.uint8)
        for name,count in [('idle',6),('typing',97),('mouse',97),('slam',51)]:
            setattr(self.w,name+'_frames',[pm]*count);setattr(self.w,name+'_arrs',[arr]*count)
        self.w._offwork_mode=False
    def tearDown(self):
        self.w.timer_card.close();self.w.todo_win.close();self.w.close()
    def step(self,key=False,mouse=False,enter=False,fresh=False,n=1):
        self.d.value=([('A',0.5)] if fresh else [],key,enter,mouse,True)
        for _ in range(n):
            self.clock+=.016
            with patch.object(pet.time,'perf_counter',return_value=self.clock):self.w._tick()
    def test_keyboard_preempts_mouse_and_returns_after_release(self):
        self.step(mouse=True);self.assertEqual(self.w._state,'mouse')
        self.step(key=True,mouse=True,fresh=True);self.assertEqual(self.w._state,'enter_typing')
        self.step(key=True,mouse=True,n=35);self.assertEqual(self.w._state,'typing')
        self.step(mouse=True,n=100);self.assertEqual(self.w._state,'mouse')
    def test_retraction_starts_at_visible_frame_without_jump(self):
        self.w._state='typing';self.w._typing_idx=65.;self.w._last_key_time=0.
        self.step();self.assertEqual(self.w._state,'retract_to_out');self.assertEqual(self.w._typing_idx,65.)
        self.step();self.assertTrue(60.<self.w._typing_idx<65.)
        self.step(n=100);self.assertEqual(self.w._state,'idle')
    def test_enter_has_priority_over_both_inputs(self):
        self.step(key=True,mouse=True,enter=True);self.assertEqual(self.w._state,'slam')
        self.step(key=True,mouse=True,n=4);self.assertEqual(self.w._state,'slam')
    def test_enter_no_jump_from_late_typing(self):
        self.w._state='typing';self.w._typing_idx=76.
        self.step(enter=True)
        self.assertEqual(self.w._state,'retract_to_slam')
        self.assertGreater(self.w._typing_idx,65.)
        self.step(n=16);self.assertEqual(self.w._state,'slam')
    def test_resume_typing_without_skipping_to_bridge(self):
        self.w._state='retract_to_out';self.w._typing_idx=62.
        self.step(key=True,n=2)
        self.assertEqual(self.w._state,'typing')
        self.assertGreater(self.w._typing_idx,60.)
    def test_lift_survives_late_timer_ticks(self):
        self.w.slam_end_pose='out';self.w.slam_impact_frame=38.
        self.step(enter=True)
        shown=[]
        for i in range(100):
            if self.w._state!='slam':break
            shown.append(self.w._current_clip_and_index()[2])
            self.clock+=.038 if i%3==0 else .002
            self.step()
        self.assertEqual(self.w._state,'idle')
        self.assertTrue(set(range(20,43))<=set(shown),shown)
        self.assertEqual(self.w._shake_timer,0.)
    def test_stale_skin_load_is_ignored(self):
        old=self.w.typing_frames
        self.w._on_clip_ready(self.w._skin_token-1,'typing',[])
        self.assertIs(self.w.typing_frames,old)
    def test_slow_deliberate_mouse_movement_accumulates(self):
        m=MouseMotionAccumulator();self.assertFalse(m.moved(1,0,1.))
        self.assertFalse(m.moved(1,0,1.016));self.assertFalse(m.moved(1,0,1.032))
        self.assertTrue(m.moved(1,0,1.048))
    def test_isolated_jitter_does_not_trigger(self):
        m=MouseMotionAccumulator();self.assertFalse(m.moved(1,0,1.));self.assertFalse(m.moved(0,0,1.2))
        self.assertFalse(m.moved(1,0,1.4))

if __name__=='__main__':unittest.main(verbosity=2)
