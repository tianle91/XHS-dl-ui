"""Download failures should explain recovery and preserve batch accounting."""

import tempfile
import time
import unittest
from errno import EACCES, EROFS
from json import JSONDecodeError, loads
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from webui.app import (
    JOB_TTL_SECONDS,
    BatchOptions,
    Job,
    _cleanup_expired,
    _run_job,
    folder_for_link,
    job_status,
)


class JobErrorsTest(unittest.IsolatedAsyncioTestCase):
    async def test_download_root_permission_error_tells_user_how_to_fix_mount(self):
        root = MagicMock(spec=Path)
        root.mkdir.side_effect = PermissionError(EACCES, "Permission denied", "/downloads")
        job = Job(id="denied-mount")

        with (
            patch("webui.app.DOWNLOAD_DIR", root),
            patch("webui.app.XHS") as engine,
        ):
            await _run_job(job, BatchOptions(links="https://xhslink.com/o/denied"))

        engine.assert_not_called()
        self.assertEqual(job.status, "error")
        self.assertIn("/downloads", job.error)
        self.assertIn("Permission denied", job.error)
        self.assertIn("PUID/PGID", job.error)
        self.assertIsNotNone(job.finished_at)

    async def test_read_only_link_is_retryable_and_batch_continues(self):
        first = "https://www.rednote.com/discovery/item/read-only"
        second = "https://www.rednote.com/discovery/item/writable"
        engine = MagicMock()
        engine.extract_links = AsyncMock(side_effect=lambda url: [url])
        engine.extract = AsyncMock(return_value=[{"作品ID": "writable"}])
        context = MagicMock()
        context.__aenter__ = AsyncMock(return_value=engine)
        context.__aexit__ = AsyncMock(return_value=False)
        job = Job(id="read-only-link")

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            denied = root / folder_for_link(first)
            mkdir = Path.mkdir

            def mkdir_except_denied(path, *args, **kwargs):
                if path == denied:
                    raise OSError(EROFS, "Read-only file system", path)
                return mkdir(path, *args, **kwargs)

            with (
                patch("webui.app.DOWNLOAD_DIR", root),
                patch("webui.app.XHS", return_value=context),
                patch.object(Path, "mkdir", mkdir_except_denied),
            ):
                await _run_job(job, BatchOptions(links=f"{first} {second}"))

        self.assertEqual(job.status, "done")
        self.assertEqual((job.total, job.done, job.failed, job.success), (2, 2, 1, 1))
        self.assertEqual(job.failed_links, [first])
        self.assertIn(str(denied), job.links[0].detail)
        self.assertIn("Read-only file system", job.links[0].detail)
        self.assertIn("PUID/PGID", job.links[0].logs[0])
        engine.extract.assert_awaited_once_with(second, True, None, True)

    async def test_permission_error_from_engine_takes_precedence_over_generic_job_error(self):
        link = "https://www.rednote.com/discovery/item/denied"
        engine = MagicMock()
        engine.extract_links = AsyncMock(return_value=[link])
        engine.extract = AsyncMock(
            side_effect=PermissionError(EACCES, "Permission denied", "/downloads/denied.jpg")
        )
        context = MagicMock()
        context.__aenter__ = AsyncMock(return_value=engine)
        context.__aexit__ = AsyncMock(return_value=False)
        job = Job(id="denied-media")

        with tempfile.TemporaryDirectory() as directory:
            with (
                patch("webui.app.DOWNLOAD_DIR", Path(directory)),
                patch("webui.app.XHS", return_value=context),
            ):
                await _run_job(job, BatchOptions(links=link))

        self.assertEqual(job.status, "error")
        self.assertEqual(job.failed_links, [link])
        self.assertEqual(job.error, job.links[0].detail)
        self.assertIn("/downloads/denied.jpg", job.error)

    async def test_prose_and_malformed_urls_do_not_abort_the_batch(self):
        link = "https://xhslink.com/o/already-saved"
        malformed = "https://[/xhslink.com/o/invalid"
        job = Job(id="mixed-input")

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / folder_for_link(link)
            folder.mkdir()
            (folder / "saved.jpg").touch()
            with patch("webui.app.DOWNLOAD_DIR", root):
                await _run_job(job, BatchOptions(links=f"[ {malformed} {link}"))

        self.assertEqual(job.status, "done")
        self.assertEqual((job.total, job.done, job.failed, job.skipped), (2, 2, 1, 1))
        self.assertEqual(job.failed_links, [malformed])
        self.assertEqual(
            [entry.state for entry in job.links], ["ignored", "failed", "skipped"]
        )

    async def test_long_job_results_are_retained_for_a_full_ttl_after_completion(self):
        link = "https://xhslink.com/o/already-saved"
        job = Job(id="long-job")
        jobs = {job.id: job}
        elapsed = JOB_TTL_SECONDS + 1
        wall_start = time.time()
        clock = SimpleNamespace(
            time=lambda: wall_start + elapsed, monotonic=lambda: elapsed
        )

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / folder_for_link(link)
            folder.mkdir()
            (folder / "saved.jpg").touch()
            with (
                patch("webui.app.DOWNLOAD_DIR", root),
                patch("webui.app.JOBS", jobs),
                patch("webui.app.time", clock),
            ):
                await _run_job(job, BatchOptions(links=link))
                response = await job_status(job.id)
                self.assertEqual(loads(response.body)["status"], "done")

                elapsed += JOB_TTL_SECONDS - 1
                _cleanup_expired()
                self.assertIn(job.id, jobs)
                elapsed += 1
                _cleanup_expired()
                self.assertNotIn(job.id, jobs)

    async def test_invalid_note_json_is_retryable_and_batch_continues(self):
        links = [
            "https://www.rednote.com/discovery/item/first",
            "https://www.rednote.com/discovery/item/second",
        ]
        engine = MagicMock()
        engine.extract_links = AsyncMock(side_effect=[[url] for url in links])
        async def extract(url, *_args):
            engine.print.func.write(f"Engine output for {url}")
            if url == links[0]:
                raise JSONDecodeError("Expecting value", "", 0)
            return [{"作品ID": "second"}]

        engine.extract = AsyncMock(side_effect=extract)
        context = MagicMock()
        context.__aenter__ = AsyncMock(return_value=engine)
        context.__aexit__ = AsyncMock(return_value=False)
        job = Job(id="invalid-json-test")

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with (
                patch("webui.app.DOWNLOAD_DIR", root),
                patch("webui.app.XHS", return_value=context),
            ):
                await _run_job(job, BatchOptions(links="\n".join(links)))
            self.assertFalse(root.joinpath(folder_for_link(links[0])).exists())

        self.assertEqual(job.status, "done")
        self.assertEqual((job.total, job.done, job.failed, job.success), (2, 2, 1, 1))
        self.assertEqual(job.failed_links, [links[0]])
        message = "\n".join(job.logs)
        self.assertIn("embedded note data", message)
        self.assertIn("login/verification", message)
        self.assertIn("Cookie", message)
        self.assertIn("JSONDecodeError", message)
        self.assertEqual(engine.extract.await_count, 2)
        first, second = job.public()["links"]
        self.assertEqual(first["logs"][0], f"Engine output for {links[0]}")
        self.assertIn("embedded note data", first["logs"][1])
        self.assertEqual(second["logs"], [f"Engine output for {links[1]}"])
        self.assertGreater(first["updated_at"], 0)
        self.assertGreater(second["updated_at"], first["updated_at"])
