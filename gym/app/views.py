from django.shortcuts import render

# Create your views here.
def index(request):
    return render(request,"app/index.html")
def faqs(request):
    return render(request,"app/faqs.html")
def upload(request):
    return render(request,"app/upload.html")