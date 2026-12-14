from django import forms
from .models import Project, Reference, Attachment, Annotation
from discovery.providers import identifier


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ["title", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}


class ReferenceForm(forms.ModelForm):
    class Meta:
        model = Reference
        exclude = ["project"]
        widgets = {"authors": forms.Textarea(attrs={"rows": 4}), "notes": forms.Textarea(attrs={"rows": 4})}

    def clean_doi(self):
        value = self.cleaned_data["doi"]
        if value and not identifier(value):
            raise forms.ValidationError("Confirme o DOI na fonte.")
        return identifier(value)

    def clean_year(self):
        year = self.cleaned_data["year"]
        if year is not None and not 1000 <= year <= 9999:
            raise forms.ValidationError("Indique um ano de quatro dígitos.")
        return year

    def clean_url(self):
        value = self.cleaned_data["url"]
        if value and not value.startswith(("https://", "http://")):
            raise forms.ValidationError("Confirme o endereço da fonte.")
        return value


class UploadForm(forms.ModelForm):
    file = forms.FileField(label="PDF, DOCX, ODT ou TXT (até 10 MiB)")

    class Meta:
        model = Attachment
        fields = ["authorization", "ocr"]

    def clean_file(self):
        file = self.cleaned_data["file"]
        suffix = file.name.rsplit(".", 1)[-1].lower()
        if file.size > 10 * 1024**2 or suffix not in ("pdf", "docx", "odt", "txt"):
            raise forms.ValidationError("Formato ou tamanho inválido.")
        return file


class AnnotationForm(forms.ModelForm):
    class Meta:
        model = Annotation
        fields = ["page", "text"]
        widgets = {"text": forms.Textarea(attrs={"rows": 3})}
