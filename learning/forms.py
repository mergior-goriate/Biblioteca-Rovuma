from django import forms
from django.db.models import Q
from accounts.models import User
from documents.models import Version
from .models import Course, Lesson, Module, Preferences, Question


class SettingsForm(forms.ModelForm):
    class Meta:
        model = Preferences
        exclude = ["user"]


def available_materials():
    return Version.objects.filter(state="published", document__edition__work__state="published",
                                  access_mode="download", loan_policy__isnull=True).select_related("document__edition__work")


class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        exclude = ["published", "approval"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        field = self.fields["instructors"]
        field.queryset = User.objects.filter(
            Q(groups__permissions__content_type__app_label="learning", groups__permissions__codename="teach")
            | Q(user_permissions__content_type__app_label="learning", user_permissions__codename="teach"),
            state="active", is_active=True).distinct()
        if self.instance.pk and self.instance.enrollments.exists():
            for name in self.fields:
                self.fields[name].disabled = name != "instructors"


class ModuleForm(forms.ModelForm):
    class Meta:
        model = Module
        exclude = ["course"]


class LessonForm(forms.ModelForm):
    class Meta:
        model = Lesson
        fields = "__all__"

    def __init__(self, course, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["module"].queryset = course.modules.all()
        self.fields["material"].queryset = available_materials()
        self.fields["material"].label_from_instance = lambda v: str(v.document.edition)

    def clean(self):
        data = super().clean()
        link = data.get("media", "")
        if link and not link.startswith("https://"):
            self.add_error("media", "Use uma ligação HTTPS.")
        if not link and data.get("kind") in ("Vídeo educativo", "Áudio", "Podcast"):
            self.add_error("media", "Indique a ligação ao conteúdo multimédia.")
        return data


class QuestionForm(forms.ModelForm):
    class Meta:
        model = Question
        fields = "__all__"

    def __init__(self, course, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["lesson"].queryset = Lesson.objects.filter(module__course=course)

    def clean(self):
        data = super().clean()
        if data.get("answer") == "c" and not data.get("c"):
            self.add_error("answer", "Preencha a opção C.")
        options = [data[k].casefold() for k in "abc" if data.get(k)]
        if len(set(options)) != len(options):
            raise forms.ValidationError("Escolha respostas distintas.")
        return data
