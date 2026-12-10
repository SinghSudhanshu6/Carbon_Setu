from django import forms

from .models import AlertPreference, Fuel, UploadBatch


class UploadForm(forms.Form):
    file = forms.FileField(help_text="CSV or Excel export from the boiler (see the column guide below).")

    def clean_file(self):
        f = self.cleaned_data["file"]
        if not f.name.lower().endswith((".csv", ".xlsx", ".xls")):
            raise forms.ValidationError("Please upload a .csv, .xlsx or .xls file.")
        from django.conf import settings
        if f.size > settings.MAX_UPLOAD_MB * 1024 * 1024:
            raise forms.ValidationError(f"File is larger than {settings.MAX_UPLOAD_MB} MB.")
        return f


class SimulatorForm(forms.Form):
    fuel = forms.ModelChoiceField(queryset=Fuel.objects.filter(is_biofuel_candidate=True), empty_label=None)
    pct = forms.FloatField(min_value=0, max_value=100, initial=20)


class AlertPreferenceForm(forms.ModelForm):
    class Meta:
        model = AlertPreference
        fields = ["whatsapp_on", "email_on", "sms_on", "phone_number"]
        widgets = {"phone_number": forms.TextInput(attrs={"placeholder": "+91XXXXXXXXXX"})}


class ReportForm(forms.Form):
    period_start = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    period_end = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    fuel = forms.ModelChoiceField(queryset=Fuel.objects.filter(is_biofuel_candidate=True), required=False,
                                  help_text="Biofuel scenario to include. Leave blank for coal/baseline-only report.")
    pct = forms.FloatField(min_value=0, max_value=100, initial=20, required=False)
