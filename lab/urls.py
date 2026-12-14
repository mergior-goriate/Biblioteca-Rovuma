from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="lab"),
    path("limpar/", views.clear, name="clear_history"),
    path("guardar/", views.from_search, name="from_search"),
    path("projecto/<int:pk>/", views.project, name="project"),
    path("projecto/<int:pk>/nova/", views.edit, name="add_reference"),
    path("projecto/<int:pk>/editar/<int:ref>/", views.edit, name="edit_reference"),
    path("projecto/<int:pk>/importar/", views.import_refs, name="import_refs"),
    path("referencia/<int:pk>/", views.record, name="lab_record"),
    path("referencia/<int:pk>/remover/", views.remove, name="remove_reference"),
    path("referencia/<int:pk>/<str:fmt>/", views.download, name="lab_download"),
]
