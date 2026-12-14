from django.urls import path
from . import views

urlpatterns = [
    path("", views.courses, name="courses"),
    path("painel/", views.dashboard, name="dashboard"),
    path("novo/", views.create, name="new_course"),
    path("<int:pk>/", views.course, name="course"),
    path("<int:pk>/gestao/", views.manage, name="manage_course"),
    path("<int:pk>/inscrever/", views.join, name="join_course"),
    path("<int:pk>/participantes/<int:enrollment>/", views.participant, name="participant"),
    path("aula/<int:pk>/", views.lesson, name="lesson"),
    path("certificado/<uuid:pk>/", views.certificate, name="certificate"),
]
