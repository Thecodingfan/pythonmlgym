from django.test import TestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.utils import override_settings
from pathlib import Path
import tempfile
from unittest.mock import patch

from app.management.commands.run_worker import Command
from app.models import file, works


class UploadTests(TestCase):
    @patch("app.views.MAX_UPLOAD_SIZE", 3)
    def test_rejects_upload_over_server_limit(self):
        response = self.client.post(
            "/save",
            {
                "myfile": SimpleUploadedFile("large.csv", b"four"),
                "password": "secret",
            },
        )

        self.assertEqual(response.status_code, 413)
        self.assertEqual(file.objects.count(), 0)
        self.assertNotIn("filename", self.client.session)


class TrainingStatusTests(TestCase):
    def test_failed_job_reports_error_and_cannot_be_downloaded(self):
        job = works.objects.create(
            filename="dataset.csv",
            features={"features": ["x"]},
            target="y",
            modeltype="decision tree",
            taskype="regression",
            status="FAILED",
            storedname="",
            error="Invalid target data",
        )
        session = self.client.session
        session["work_id"] = job.pk
        session.save()

        status_response = self.client.get(f"/work-status/{job.pk}")
        download_response = self.client.get("/download")

        self.assertEqual(status_response.json(), {
            "status": "FAILED",
            "error": "Invalid target data",
        })
        self.assertEqual(download_response.status_code, 404)


class UploadCleanupTests(TestCase):
    def test_cleanup_waits_until_all_jobs_using_upload_are_finished(self):
        with tempfile.TemporaryDirectory() as directory:
            base_directory = Path(directory)
            upload_path = base_directory / "dataset.csv"
            upload_path.write_text("x,y\n1,2\n", encoding="utf-8")
            with override_settings(BASE_DIR=base_directory):
                file.objects.create(filename="dataset.csv", password="hashed")
                works.objects.create(
                    filename="dataset.csv",
                    features={"features": ["x"]},
                    target="y",
                    modeltype="decision tree",
                    taskype="regression",
                    status="COMPLETED",
                    storedname="trained_models/model_1.joblib",
                )
                pending_job = works.objects.create(
                    filename="dataset.csv",
                    features={"features": ["x"]},
                    target="y",
                    modeltype="decision tree",
                    taskype="regression",
                    status="RUNNING",
                    storedname="",
                )
                command = Command()

                command.cleanup_upload("dataset.csv")
                self.assertTrue(upload_path.exists())
                self.assertEqual(file.objects.count(), 1)

                pending_job.status = "COMPLETED"
                pending_job.save(update_fields=["status"])
                command.cleanup_upload("dataset.csv")

            self.assertFalse(upload_path.exists())
            self.assertEqual(file.objects.count(), 0)


class PageRouteTests(TestCase):
    def test_homepage_faq_link_uses_valid_route(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'href="/faqs"')
        self.assertEqual(self.client.get("/faqs").status_code, 200)

    def test_removed_inference_pages_are_not_routed(self):
        self.assertEqual(self.client.get("/inference").status_code, 404)
        self.assertEqual(self.client.get("/infertut").status_code, 404)
