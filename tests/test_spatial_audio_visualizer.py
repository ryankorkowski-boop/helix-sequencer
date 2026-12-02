from types import SimpleNamespace as N
import unittest

import numpy as np

from audio.mel_visualizer import MelFrames, analyze_power, triangular_melbank
from helix_spatial.audio_visualizer import authored_targets, propose


class SpatialAudioTests(unittest.TestCase):
    def test_runtime_and_cli_default_on_with_explicit_override(self):
        from core.effect_engine import RuntimeTuning, parse_args

        style = N(version="test", title="Spatial visualizer")
        self.assertIs(RuntimeTuning.spatial_visualizer, True)
        self.assertIs(parse_args(style, []).spatial_audio_visualizer, True)
        self.assertIs(parse_args(style, ["--spatial-audio-visualizer"]).spatial_audio_visualizer, True)
        self.assertIs(parse_args(style, ["--no-spatial-audio-visualizer"]).spatial_audio_visualizer, False)

    def test_nonnegative_overlap_and_low_high_separation(self):
        sr, fft = 24000, 2048
        bank = triangular_melbank(sr, fft)
        self.assertEqual(bank.shape, (10,1025))
        self.assertTrue((bank >= 0).all())
        for left,right in zip(bank,bank[1:]):
            self.assertTrue(((left > 0) & (right > 0)).any())
        low, high = (int(x) for x in (np.argmax(bank[0]), np.argmax(bank[-1])))
        power = np.zeros((1025,48))
        power[low, :19] = 1
        power[high, 27:] = 1
        a = analyze_power(power, sr, 480)
        self.assertEqual(np.argmax(a.levels[14]),0)
        self.assertEqual(np.argmax(a.levels[-1]),9)
        self.assertGreater(a.levels[19,0], a.levels[25,0])
        self.assertGreater(a.novelty[27], .65)
        b = analyze_power(power, sr, 480, smooth=True)
        self.assertGreater(b.levels[14,1], a.levels[14,1])
        np.testing.assert_array_equal(a.levels, analyze_power(power,sr,480).levels)

    def test_silence_cannot_emit_any_cues(self):
        a = analyze_power(np.zeros((1025,100)), 48000, 1024)
        self.assertFalse(a.levels.any() or a.novelty.any())
        t = {"spectrum":[("low",(0,0,0)),("hi",(0,10,0))],
             "bloom":[("a",(0,1,0)),("b",(7,1,0)),("c",(-2,1,0))]}
        self.assertEqual(propose(a,t,duration_ms=2000,section_at=lambda _: "INTRO"),[])

    def test_height_and_true_depth_bloom_native_time_tick(self):
        times = np.arange(30) * 50.
        levels = np.zeros((30,10));levels[:10,0]=.8;levels[10:,9]=.8
        novel = np.zeros(30);novel[4]=1;novel[10]=1
        targets={"spectrum":[("high",(0,20,0)),("low",(0,0,0)),("mid",(0,10,0))],
                 "bloom":[("near",(1,0,0)),("mid",(1,0,-2)),("far",(1,0,12))]}
        a=MelFrames(times,levels,novel)
        cues=propose(a,targets,duration_ms=1500,section_at=lambda _: "CHORUS",
                     palette=("#123456","#FEDCBA"))
        spectrum=[c for c in cues if c.kind=="spectrum"]
        self.assertEqual([(c.model,c.color) for c in spectrum],
                         [("low","#123456")]*2+[("high","#FEDCBA")]*4)
        bloom=[c for c in cues if c.kind=="bloom"]
        self.assertEqual(bloom[0].start,200)
        self.assertEqual(bloom[-1].start,650)
        self.assertEqual(bloom[-1].model,"far")
        self.assertTrue(all(c.start%50==c.end%50==0 and c.end<=1500 for c in cues))
        dark=propose(a,targets,duration_ms=1500,section_at=lambda _: "INTRO")
        self.assertTrue(all(b.peak>d.peak for b,d in zip(cues,dark)))

    def test_explicit_independent_rgb_only(self):
        def model(name,addr,*,rgb=True,sub=False):
            return N(name=name,is_submodel=sub,raw_attrs={"StartChannel":str(addr)},
                     display_as="Single Line",string_type="RGB Nodes" if rgb else "Single Color Intensity",
                     is_rgb_capable=lambda:rgb,total_pixels=3,geometry_points=[],
                     coordinates=(0,0,0),center=lambda:(0,0,0))
        models={k:model(k,i) for k,i in [('a',1),('b',20),('c',40),('alias',55),('other alias',55),('piano',90)]}
        models["AC"]=model("AC",120,rgb=False)
        models["a/child"]=model("a/child",1,sub=True)
        group=N(models=['a','b','c','alias','piano','AC','a/child'])
        layout=N(models=models,groups={"HX Viz Spectrum":group})
        self.assertEqual([k for k,_ in authored_targets(layout,models)["spectrum"]],['a','b','c'])
        self.assertEqual(authored_targets(N(models=models,groups={"Random tree":group}),models),{})


if __name__ == "__main__":
    unittest.main()
