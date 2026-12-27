from django.shortcuts import render,redirect
import csv
from pathlib import Path
from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.http import FileResponse, Http404, JsonResponse
from django.views.decorators.http import require_GET, require_POST
from .models import file, works
import time

MAX_UPLOAD_SIZE = 10 * 1024 * 1024

@require_GET
def index(request):
    return render(request,"app/index.html")
@require_GET
def faqs(request):
    return render(request,"app/faqs.html")
@require_GET
def upload(request):
    return render(request,"app/upload.html")
@require_POST
def save(request):
    uploaded=request.FILES.get('myfile')
    password=request.POST.get('password')
    if uploaded is None:
        return JsonResponse({'error': 'No file uploaded'}, status=400)
    if not password:
        return JsonResponse({'error': 'No password provided'}, status=400)
    if uploaded.size > MAX_UPLOAD_SIZE:
        return JsonResponse({'error': 'File size exceeds 10MB'}, status=413)
    filename=f"{time.time()}.csv"
    destination=Path(settings.BASE_DIR)/filename
    uploaded_size=0
    too_large=False
    with open(destination,"wb") as dest:
        for chunk in uploaded.chunks():
            uploaded_size += len(chunk)
            if uploaded_size > MAX_UPLOAD_SIZE:
                too_large=True
                break
            dest.write(chunk)
    if too_large:
        destination.unlink(missing_ok=True)
        return JsonResponse({'error': 'File size exceeds 10MB'}, status=413)
    row = file.objects.create(
        filename=filename,
        password=make_password(password),
    )
    request.session["filename"]=filename
    return JsonResponse({
        'filename':filename
    })
@require_GET
def select(request):
    return render(request,"app/select.html")
@require_POST
def selection(request):
    filename = request.POST.get("filename")
    password = request.POST.get("password", "")
    row = file.objects.filter(filename=filename).first()
    if row is None or not check_password(password, row.password):
        return JsonResponse({"error": "Invalid file or password"}, status=400)
    try:
        with open(Path(settings.BASE_DIR)/row.filename, newline="", encoding="utf-8-sig") as f:
            columns = next(csv.reader(f), None)
    except (OSError, UnicodeDecodeError, csv.Error):
        return JsonResponse({"error": "Could not read file"}, status=400)
    if not columns:
        return JsonResponse({"error": "File is empty"}, status=400)
    request.session["selection_file_id"] = row.pk
    return JsonResponse({"columns": columns})

@require_POST
def features(request):
    row = file.objects.filter(pk=request.session.get("selection_file_id")).first()
    if row is None:
        return JsonResponse({"error": "Select a file before choosing columns"}, status=400)
    try:
        with open(Path(settings.BASE_DIR)/row.filename, newline="", encoding="utf-8-sig") as f:
            columns = next(csv.reader(f), None)
    except (OSError, UnicodeDecodeError, csv.Error):
        return JsonResponse({"error": "Could not read file"}, status=400)
    if not columns:
        return JsonResponse({"error": "File is empty"}, status=400)
    target = request.POST.get("target")
    features = request.POST.getlist("features")
    if target not in columns:
        return JsonResponse({"error": "Select a valid target column"}, status=400)
    if not features or any(feature not in columns for feature in features):
        return JsonResponse({"error": "Select valid feature columns"}, status=400)
    if target in features:
        return JsonResponse({"error": "Target cannot also be a feature"}, status=400)
    request.session["selected_target"] = target
    request.session["selected_features"] = features
    return redirect("params")
@require_GET
def params(request):
    return render(request,'app/params.html')
@require_POST
def modpar(request):
    modeltype=request.POST.get("model")
    task=request.POST.get("task")
    request.session["modeltype"]=modeltype
    request.session["task"]=task
    row=works.objects.create(
        filename=request.session["filename"],
        features={
            "features":request.session["selected_features"]
        },
        target=request.session["selected_target"],
        modeltype=modeltype,
        taskype=task,
        status="OPEN"
    )
    request.session["work_id"]=row.pk
    return redirect("wait")
@require_GET
def wait(request):
    job_id=request.session.get("work_id")
    if job_id is None:
        return redirect("params")
    return render(request,'app/waiting.html',{"job_id":job_id})

@require_GET
def work_status(request, job_id):
    session_job_id=request.session.get("work_id")
    if session_job_id != job_id:
        return JsonResponse({"error":"Training job not found"},status=404)
    job=works.objects.filter(pk=job_id).first()
    if job is None:
        return JsonResponse({"error":"Training job not found"},status=404)
    return JsonResponse({"status":job.status,"error":job.error})
@require_GET
def download(request):
    job=works.objects.filter(pk=request.session.get("work_id")).first()
    if job is None or job.status!="COMPLETED" or not job.storedname:
        raise Http404
    return render(request,'app/download.html')
@require_GET
def download_file(request):
    job=works.objects.filter(pk=request.session.get("work_id")).first()
    if job is None or job.status!="COMPLETED" or not job.storedname:
        raise Http404
    model_directory=(Path(settings.BASE_DIR)/"trained_models").resolve()
    model_path=(Path(settings.BASE_DIR)/job.storedname).resolve()
    if not model_path.is_relative_to(model_directory) or not model_path.is_file():
        raise Http404
    return FileResponse(model_path.open("rb"),as_attachment=True,filename=model_path.name)