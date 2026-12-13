"""Exercise the P3C relay example without contacting a printer or changing live config."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from app.api.timelapse import _resolve_timelapse_camera
from app.camera_store import CameraConfigStore
from app.config import load_camera_config, load_printer_config_inputs
from app.printers import build_printer_cards
from app.services.moonraker_service import MoonrakerService
from app.timelapse import _frame_capture_command


EXAMPLE = str(Path(__file__).resolve().parents[1] / "docs" / "p3c.example.json")


class CameraOnlyPrinterTests(TestCase):
    def test_camera_works_without_a_metadata_source(self):
        cameras = load_camera_config(EXAMPLE)
        service = MoonrakerService()
        self.addCleanup(service.shutdown)
        card, = build_printer_cards(cameras, service)
        self.assertEqual(card.printer_id, "bambu_p3c")
        self.assertEqual(card.default_camera_id, "p3c_chamber")
        self.assertTrue(card.preview_available)
        self.assertEqual(card.preview_mode, "embedded")
        self.assertEqual(
            card.preview_url,
            "http://relay.example.invalid:1984/stream.html?src=p3c_chamber&mode=mse,hls",
        )
        self.assertFalse(card.has_metadata_source)
        self.assertFalse(card.metadata_available)
        for field in ("progress_percent", "extruder_current_temp", "bed_current_temp", "eta_text"):
            self.assertIsNone(getattr(card, field))

        camera = _resolve_timelapse_camera(cameras, None)
        self.assertIs(camera, cameras[0])
        self.assertEqual(camera.backend_type, "ffmpeg")
        self.assertEqual(camera.record_url, "rtsp://relay.example.invalid:8554/p3c_chamber")
        command = _frame_capture_command(camera.record_url, Path("frame.jpg"))
        self.assertEqual(command[command.index("-rtsp_transport") + 1], "tcp")
        self.assertEqual(command[command.index("-i") + 1], camera.record_url)

    def test_append_to_legacy_configuration_and_reload(self):
        existing = {
            "id": "front", "name": "Front", "printer_id": "existing",
            "moonraker_url": "http://printer.example.invalid:7125",
            "record_url": "rtsp://relay.example.invalid:8554/front",
            "output_subdir": "existing_clips",
        }
        with TemporaryDirectory() as root:
            path = Path(root) / "cameras.json"
            path.write_text(json.dumps({"cameras": [existing]}), encoding="utf-8")
            store = CameraConfigStore(str(path))
            printers, _, _ = store.list_printers()
            store.save_printers(printers + load_printer_config_inputs(EXAMPLE))
            reloaded, _, resolved = CameraConfigStore(str(path)).list_printers()
            by_id = {camera.id: camera for camera in resolved}
            self.assertEqual(set(by_id), {"front", "p3c_chamber"})
            for field in ("printer_id", "moonraker_url", "record_url", "output_subdir"):
                self.assertEqual(getattr(by_id["front"], field), existing[field])
            p3c = by_id["p3c_chamber"]
            self.assertIsNone(p3c.moonraker_url)
            example, = load_camera_config(EXAMPLE)
            self.assertEqual(p3c.preview_url, example.preview_url)
            self.assertEqual(p3c.record_url, example.record_url)
            self.assertEqual(by_id["p3c_chamber"].output_subdir, "p3c_chamber")
            self.assertEqual({p.id for p in reloaded}, {"existing", "bambu_p3c"})
