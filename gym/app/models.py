from django.db import models
class file(models.Model):
    password=models.CharField()
    filename=models.CharField()
class works(models.Model):
    filename=models.CharField()
    features=models.JSONField(default="list")
    target=models.CharField()
    modeltype=models.CharField()
    taskype=models.CharField()
    status=models.CharField()
    storedname=models.CharField()