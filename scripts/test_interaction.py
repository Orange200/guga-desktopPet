"""Deterministic input replay; never sends keys to the user's desktop."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import unittest
from unittest.mock import patch
import numpy as np
from PyQt6.QtGui import QImage, QPainter, QPixmap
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
        self.d=Detector()
        with patch.object(pet,'load_settings',return_value=settings), \
             patch.object(pet.VideoPetWidget,'set_skin'), \
             patch.object(pet.VideoPetWidget,'_setup_tray'), \
             patch.object(pet.VideoPetWidget,'_restore_position'), \
             patch.object(pet,'GlobalInputDetector',return_value=self.d):
            self.w=pet.VideoPetWidget()
        for timer in [self.w._timer,self.w._weekday_timer,self.w._topmost_timer]:timer.stop()
        self.clock=100.;self.w._last_tick=self.clock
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
    def use_bridges(self):
        self.w._on_clip_ready(self.w._skin_token,'reach',self.w.mouse_arrs[:8])
        # Short synthetic return links, independent of which skin assets are installed.
        self.w._typing_return=[max(0,i-7) for i in range(97)]
        self.w._on_clip_ready(self.w._skin_token,'typing',self.w.typing_arrs)

    def reach_index(self):
        frames,_,i=self.w._current_clip_and_index()
        self.assertIs(frames,self.w.reach_frames)
        self.assertIsNone(self.w._prev_arr)
        return i

    def test_reach_round_trip_has_all_intermediate_poses_without_blend(self):
        self.use_bridges()
        for expected in range(8):
            self.step(mouse=True)
            self.assertEqual(self.reach_index(),expected)
        self.step(mouse=True)
        self.assertEqual(self.w._state,'mouse')
        self.w._last_mouse_time=0.
        for expected in reversed(range(8)):
            self.step()
            self.assertEqual(self.reach_index(),expected)
        self.step()
        self.assertEqual(self.w._state,'idle')
        self.assertIsNone(self.w._prev_arr)

    def test_reach_can_reverse_again_and_yields_to_keyboard(self):
        self.use_bridges()
        self.step(mouse=True,n=4)
        self.assertEqual(self.reach_index(),3)
        self.w._last_mouse_time=0.
        self.step()
        self.assertEqual(self.reach_index(),2)
        self.step(mouse=True)
        self.assertEqual(self.reach_index(),3)
        self.w.settings['show_key_popups']=True
        self.step(mouse=True,key=True,fresh=True)
        self.assertEqual([b.label for b in self.w._bubbles],['A'])
        self.assertEqual(self.reach_index(),2)
        self.step(mouse=True,n=3)
        self.assertEqual(self.w._state,'enter_typing')
        self.assertIsNone(self.w._prev_arr)

    def test_enter_latched_during_reach_and_mouse(self):
        self.use_bridges()
        for ticks,expected in [(5,3),(15,7)]:
            self.w._state='idle'
            self.w._last_key_time=0.
            self.step(mouse=True,n=ticks)
            self.step(mouse=True,key=True,enter=True)
            self.assertEqual(self.reach_index(),expected)
            self.step(mouse=True,key=True,n=expected+1)
            self.assertEqual(self.w._state,'slam')
            self.assertEqual(self.w._slam_idx,self.w.slam_start_idle)

    def test_single_key_preempts_mouse_even_after_late_timer_ticks(self):
        self.use_bridges()
        self.step(mouse=True,n=12)
        self.step(mouse=True,key=True)
        for i in range(8):
            self.assertEqual(self.reach_index(),7-i)
            self.clock+=.034
            self.step(mouse=True)
        self.assertEqual(self.w._state,'enter_typing')
        self.clock+=.034
        self.step(mouse=True)
        self.assertEqual(self.w._typing_idx,1.)

    def test_late_typing_uses_matched_poses_then_reaches_for_mouse(self):
        self.use_bridges()
        self.w._state='typing'
        self.w._typing_idx=95.8
        self.step(mouse=True)
        self.assertIsNone(self.w._prev_arr)
        for _ in range(18):
            if self.w._state=='reach':break
            previous=self.w._typing_idx
            expected=self.w._typing_return[round(previous)]
            self.step(mouse=True)
            self.assertIn(self.w._typing_idx,(expected,previous))
        self.assertEqual(self.reach_index(),0)
        self.step(mouse=True,n=9)
        self.assertEqual(self.w._state,'mouse')

    def test_return_can_resume_or_enter_slam_without_losing_steps(self):
        self.use_bridges()
        self.w._state='typing'
        self.w._typing_idx=96.
        self.step(n=3)
        idx=self.w._typing_idx
        self.step(key=True)
        self.assertEqual((self.w._state,self.w._typing_idx),('typing',idx))
        self.step(enter=True)
        self.assertEqual(self.w._typing_idx,self.w._typing_return[int(idx)])
        self.step(n=14)
        self.assertEqual(self.w._state,'slam')

    def test_invalid_return_table_is_ignored(self):
        for bad in (None,[0,0],list(range(97))):
            self.w._typing_return=bad
            self.w._on_clip_ready(self.w._skin_token,'typing',self.w.typing_arrs)
            self.assertEqual(self.w._typing_return,[])

    def test_keycaps_advance_and_expire_while_celebrating_and_sleeping(self):
        self.w.settings['show_key_popups']=True
        self.w.offwork_frames=self.w.typing_frames
        self.w.offwork_arrs=self.w.typing_arrs
        self.w._on_off_work_state_changed(True)
        for done in (False,True):
            self.w._offwork_video_done=done
            self.step(key=True,fresh=True)
            self.step(n=7)
            self.assertEqual(self.w._state,'offwork_sleep' if done else 'offwork')
            self.assertEqual([b.label for b in self.w._bubbles],['A'])
            self.assertGreater(self.w._bubbles[0].life,.1)
            image=QImage(self.w.size(),QImage.Format.Format_RGBA8888)
            image.fill(0)
            painter=QPainter(image)
            try:
                self.w._draw_key_bubbles(painter)
            finally:
                painter.end()
            alpha=np.frombuffer(image.constBits().asstring(image.sizeInBytes()),dtype=np.uint8)[3::4]
            self.assertGreater(np.count_nonzero(alpha>128),100)
            self.step(n=60)
            self.assertFalse(self.w._bubbles)
        self.w._on_off_work_state_changed(False)
        self.assertEqual(self.w._state,'idle')
        self.assertFalse(self.w._bubbles)

    def test_keycaps_disabled_still_animate_hands(self):
        self.step(key=True,fresh=True)
        self.assertEqual(self.w._state,'enter_typing')
        self.assertFalse(self.w._bubbles)

    def test_enable_keycaps_shows_a_local_preview_and_disable_clears(self):
        with patch.object(pet,'save_settings'):
            self.w._set_key_popups(True)
            self.step(n=7)
            self.assertEqual([b.label for b in self.w._bubbles],['A'])
            self.w._set_key_popups(False)
            self.assertFalse(self.w._bubbles)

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
