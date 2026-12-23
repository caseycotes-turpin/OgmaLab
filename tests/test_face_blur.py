"""Floutage des visages : aucun visage ne reste détectable, le reste de l'image est intact, le son est synchronisé."""
import os
import subprocess
import tempfile
import unittest

import numpy as np

import face_blur as fb
from video_sync import ffmpeg_exe

try:
    import cv2
    from skimage import data as sk_data
except ImportError:
    cv2 = None

FPS, N, W, H = 25, 75, 640, 360


@unittest.skipIf(cv2 is None, "OpenCV ou scikit-image absent")
class Blur(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """Un portrait (NASA, domaine public) traverse l'image pendant 3 s ; éclair et bip à 2 s."""
        cls.tmp = tempfile.TemporaryDirectory()
        cls.src = os.path.join(cls.tmp.name, "vidéo é.mp4")
        photo = cv2.resize(cv2.cvtColor(sk_data.astronaut(), cv2.COLOR_RGB2BGR), (300, 300))
        noise = np.random.default_rng(1).integers(60, 120, (H // 8, W // 8, 3), dtype=np.uint8)
        back = cv2.resize(noise, (W, H), interpolation=cv2.INTER_NEAREST)
        raw = []
        for i in range(N):
            frame = back.copy()
            x = 10 + 4 * i
            frame[30:330, x:x + 300] = photo
            if 50 <= i < 53:
                frame[:20, -40:] = 255
            raw.append(frame.tobytes())
        subprocess.run([ffmpeg_exe(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r",
                        str(FPS), "-i", "-", "-f", "lavfi", "-i",
                        "aevalsrc='if(between(t,2,2.12),0.8*sin(2*PI*880*t),0)':d=3:s=44100", "-c:v", "libx264", "-crf",
                        "14", "-pix_fmt", "yuv420p", "-c:a", "aac", "-metadata", "title=SECRET", "-metadata",
                        "location=+48.2-079.0/", cls.src], input=b"".join(raw), check=True)
        cls.proxy = os.path.join(cls.tmp.name, "travail.mp4")
        cls.info, cls.zones = fb.detect(cls.src, cls.proxy)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def frames(self, path):
        return list(fb.read_frames(path, FPS, W, H))

    def test_every_frame_is_covered(self):
        self.assertEqual((self.info["frames"], self.info["fps"], self.info["audio"]), (N, FPS, True))
        self.assertEqual(len(self.zones), 1, [(z.first, z.last) for z in self.zones])
        self.assertEqual((self.zones[0].first, self.zones[0].last), (0, N - 1))
        self.assertEqual(len(self.frames(self.proxy)), N)

    def test_no_face_left_and_rest_untouched(self):
        out = os.path.join(self.tmp.name, "flou.mp4")
        fb.render(self.src, out, self.info, self.zones, keep_audio=True)
        before, after = self.frames(self.src), self.frames(out)
        self.assertEqual(len(after), N)
        detector = fb.make_detector(W, H)
        for i, (a, b) in enumerate(zip(before, after)):
            self.assertIsNotNone(detector.detect(a)[1], i)
            self.assertIsNone(detector.detect(b)[1], i)
            self.assertLess(np.abs(a[340:].astype(int) - b[340:]).mean(), 3, i)      # hors du visage
        flash = [i for i, f in enumerate(after) if f[:16, -30:].mean() > 200]
        self.assertEqual(flash, [50, 51, 52])
        pcm = subprocess.run([ffmpeg_exe(), "-v", "error", "-i", out, "-f", "s16le", "-ac", "1", "-ar", "8000", "-"],
                             capture_output=True).stdout
        sound = np.abs(np.frombuffer(pcm, np.int16).astype(int)) > 3000
        self.assertAlmostEqual(np.argmax(sound) / 8000, 2.0, delta=0.05)
        with open(out, "rb") as fh:
            data = fh.read()
        self.assertNotIn(b"SECRET", data)
        self.assertNotIn(b"+48.2", data)

    def test_sound_removed_unless_asked(self):
        out = os.path.join(self.tmp.name, "muet.mp4")
        fb.render(self.src, out, self.info, [])
        self.assertFalse(fb.probe(out)["audio"])

    def test_cancel_leaves_nothing(self):
        out = os.path.join(self.tmp.name, "arret.mp4")
        with self.assertRaises(fb.Cancelled):
            fb.render(self.src, out, self.info, self.zones, cancelled=lambda: True)
        self.assertFalse([f for f in os.listdir(self.tmp.name) if f.startswith("arret")])
        self.assertRaises(RuntimeError, fb.render, self.src, self.src, self.info, [])

    def test_manual_zone_is_followed(self):
        z = fb.follow(self.proxy, self.info, 10, 60, tuple(self.zones[0].box(10)))
        self.assertEqual((z.first, z.last, z.manual), (10, 60, True))
        for i in (10, 35, 60):
            self.assertLess(np.abs(z.box(i)[:2] - self.zones[0].box(i)[:2]).max(), 0.06, i)


class Link(unittest.TestCase):
    def test_gap_filled_and_people_kept_apart(self):
        a, b = (0.1, 0.1, 0.1, 0.1), (0.7, 0.1, 0.1, 0.1)
        found = [[]] * 20 + [[a, b]] * 5 + [[b]] * 6 + [[(0.13, 0.1, 0.1, 0.1), b]] * 5 + [[]] * 60
        zones = fb.link(found, 10)
        self.assertEqual([(z.first, z.last) for z in zones], [(16, 39), (16, 39)])
        self.assertAlmostEqual(zones[0].box(27)[0], 0.115, delta=0.01)
        self.assertIsNone(zones[0].box(40))
        self.assertEqual(len(fb.link([[a]] * 5 + [[]] * 30 + [[a]] * 5, 10)), 2)


if __name__ == "__main__":
    unittest.main()
