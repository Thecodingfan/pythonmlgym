from django.shortcuts import render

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