from django.shortcuts import render
import csv
from django.contrib.auth.hashers import check_password, make_password
from django.http import JsonResponse,HttpResponse
from .models import file
import time
def index(request):
    return render(request,"app/index.html")
def faqs(request):
    return render(request,"app/faqs.html")
def upload(request):
    return render(request,"app/upload.html")
def inference(request):
    return render(request,"app/inference.html")
def infertut(request):
    return render(request,"app/infertut.html")
def save(request):
    uploaded=request.FILES.get('myfile')
    password=request.POST.get('password')
    timestamp=time.time()
    timestamp=str(timestamp)
    timestamp=timestamp+'.csv'
    if uploaded is None:
        return JsonResponse({'error': 'No file uploaded'}, status=400)
    if not password:
        return JsonResponse({'error': 'No password provided'}, status=400)
    with open(timestamp,"wb") as dest:
        for chunk in uploaded.chunks():
            dest.write(chunk)
    row = file.objects.create(
        filename=timestamp,
        password=make_password(password),
    )
    return JsonResponse({
        'filename':timestamp
    })
def select(request):
    return render(request,"app/select.html")
def selection(request):
    filename = request.POST.get("filename")
    password = request.POST.get("password", "")
    row = file.objects.filter(filename=filename).first()
    if row is None or not check_password(password, row.password):
        return JsonResponse({"error": "Invalid file or password"}, status=400)
    try:
        with open(row.filename, newline="", encoding="utf-8-sig") as f:
            columns = next(csv.reader(f), None)  # reads only the header
    except (OSError, UnicodeDecodeError, csv.Error):
        return JsonResponse({"error": "Could not read file"}, status=400)
    if not columns:
        return JsonResponse({"error": "File is empty"}, status=400)
    return JsonResponse({"columns": columns})