import time
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from app.models import file as UploadedFile, works
class Command(BaseCommand):
    help = "Train queued ML models"
    def handle(self, *args, **options):
        while True:
            with transaction.atomic():
                job = works.objects.filter(status="OPEN").order_by("pk").first()
                if job is not None:
                    claimed = works.objects.filter(pk=job.pk, status="OPEN").update(status="RUNNING")
                    if not claimed:
                        job = None
            if job is None:
                time.sleep(2)
                continue
            try:
                storedname = self.train(job)
                works.objects.filter(pk=job.pk).update(
                    status="COMPLETED",
                    storedname=storedname,
                )
                self.stdout.write(self.style.SUCCESS(f"Training job {job.pk} completed"))
            except Exception as error:
                works.objects.filter(pk=job.pk).update(status="FAILED", error=str(error))
                self.stderr.write(self.style.ERROR(f"Training job {job.pk} failed: {error}"))
            finally:
                self.cleanup_upload(job.filename)

    def cleanup_upload(self, filename):
        if works.objects.filter(
            filename=filename,
            status__in=("OPEN", "RUNNING"),
        ).exists():
            return

        base_directory = Path(settings.BASE_DIR).resolve()
        upload_path = (base_directory / filename).resolve()
        if upload_path.parent != base_directory or upload_path.suffix != ".csv":
            self.stderr.write(self.style.ERROR(f"Refusing to remove unexpected upload path: {filename}"))
            return
        try:
            upload_path.unlink(missing_ok=True)
        except OSError as error:
            self.stderr.write(self.style.ERROR(f"Could not remove uploaded file {filename}: {error}"))
            return
        UploadedFile.objects.filter(filename=filename).delete()

    def train(self, job):
        import pandas as pd
        from sklearn.compose import ColumnTransformer
        from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
        from sklearn.impute import SimpleImputer
        from sklearn.pipeline import Pipeline
        from sklearn.preprocessing import OneHotEncoder
        from sklearn.svm import SVC, SVR
        from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor
        dataset_path = Path(job.filename)
        if not dataset_path.is_absolute():
            dataset_path = Path(settings.BASE_DIR) / dataset_path
        data = pd.read_csv(dataset_path)
        features = job.features
        if isinstance(features, dict):
            features = features.get("features")
        if not isinstance(features, list) or not features:
            raise ValueError("The job must contain a non-empty feature list")
        if job.target not in data.columns or any(feature not in data.columns for feature in features):
            raise ValueError("The target or a selected feature is missing from the dataset")
        data = data[features + [job.target]].dropna(subset=[job.target])
        if data.empty:
            raise ValueError("The dataset has no rows with a target value")
        x = data[features]
        y = data[job.target]
        numeric_features = x.select_dtypes(include="number").columns.tolist()
        categorical_features = [feature for feature in features if feature not in numeric_features]
        preprocessing = ColumnTransformer([
            ("numeric", SimpleImputer(strategy="median"), numeric_features),
            ("categorical", Pipeline([
                ("imputer", SimpleImputer(strategy="most_frequent")),
                ("encoder", OneHotEncoder(handle_unknown="ignore")),
            ]), categorical_features),
        ])
        model_name = job.modeltype.strip().lower()
        task = job.taskype.strip().lower()
        if task not in ("classification", "regression"):
            raise ValueError(f"Unknown task type: {job.taskype}")
        if model_name == "random forest":
            model = RandomForestClassifier(n_estimators=100, max_depth=15, max_samples=0.8, n_jobs=-1, random_state=42) if task == "classification" else RandomForestRegressor(n_estimators=100, max_depth=15, max_samples=0.8, n_jobs=-1, random_state=42)
        elif model_name == "decision tree":
            model = DecisionTreeClassifier() if task == "classification" else DecisionTreeRegressor()
        elif model_name == "svm":
            model = SVC() if task == "classification" else SVR()
        elif model_name == "xgboost":
            from xgboost import XGBClassifier, XGBRegressor
            model = XGBClassifier(n_estimators=100, max_depth=6, random_state=42) if task == "classification" else XGBRegressor(n_estimators=100, max_depth=6, random_state=42)
        else:
            raise ValueError(f"Unknown model type: {job.modeltype}")

        pipeline = Pipeline([
            ("preprocessing", preprocessing),
            ("model", model),
        ])
        pipeline.fit(x, y)
        model_directory = Path(settings.BASE_DIR) / "trained_models"
        model_directory.mkdir(exist_ok=True)
        from joblib import dump

        model_path = model_directory / f"model_{job.pk}.joblib"
        dump(pipeline, model_path)
        return f"trained_models/model_{job.pk}.joblib"