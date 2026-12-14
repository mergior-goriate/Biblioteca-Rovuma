from django import forms


class AuditFilter(forms.Form):
    actor__username = forms.CharField(label="Conta", max_length=150, required=False)
    action__icontains = forms.CharField(label="Acção", max_length=100, required=False)
    reference = forms.CharField(label="Referência", max_length=100, required=False)
    created__date__gte = forms.DateField(label="Desde", required=False, widget=forms.DateInput(attrs={"type":"date"}))
    created__date__lte = forms.DateField(label="Até", required=False, widget=forms.DateInput(attrs={"type":"date"}))
