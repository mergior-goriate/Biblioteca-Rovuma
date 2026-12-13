from django.urls import path
from . import views
from django.views.decorators.csrf import csrf_exempt
from .metadata import oai

urlpatterns = [
    path("", views.index, name="repository"),
    path("depositar/", views.submit, name="submit_deposit"),
    path("oai/", csrf_exempt(oai), name="oai"),
    path("registo/<uuid:pk>/", views.persistent, name="deposit"),
    path("registo/<uuid:pk>/nova/", views.submit, name="new_revision"),
    path("registo/<uuid:pk>/<str:fmt>/", views.export, name="export_dc"),
    path("versao/<int:pk>/", views.detail, name="revision"),
    path("versao/<int:pk>/original/", views.original, name="original_pdf"),
    path("versao/<int:pk>/decidir/", views.decide, name="decide"),
]
