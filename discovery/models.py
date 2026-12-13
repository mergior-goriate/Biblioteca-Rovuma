from django.db import models


class RepositoryText(models.Model):
    revision = models.OneToOneField("repository.Revision", related_name="search_index", on_delete=models.CASCADE)
    authorization = models.TextField()
    text = models.TextField()
    indexed = models.DateTimeField(auto_now=True)
    ocr = models.BooleanField(default=False)
