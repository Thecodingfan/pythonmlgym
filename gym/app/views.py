from django.shortcuts import render
from django.http import JsonResponse,HttpResponse
import time
# Create your views here.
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
    timestamp=time.time()
    timestamp=str(timestamp)
    timestamp=timestamp+'.csv'
    if uploaded is None:
        return JsonResponse({'error': 'No file uploaded'}, status=400)
    with open(timestamp,"wb") as dest:
        for chunk in uploaded.chunks():
            dest.write(chunk)
    return JsonResponse({
        'filename':timestamp
    })
