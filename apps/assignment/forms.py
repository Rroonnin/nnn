from django import forms
from django.contrib.auth import get_user_model
from .models import Assignment, AssignmentProgress


User = get_user_model()

class AssignmentForm(forms.ModelForm):
    technician = forms.ModelChoiceField(
        queryset=User.objects.none(),
        required=True,
        label='Teknisi',
        widget=forms.Select(attrs={'class': 'form-control'})
    )

    class Meta:
        model = Assignment
        fields = ['source_type', 'task_detail', 'technician']
        widgets = {
            'task_detail': forms.Textarea(attrs={'rows': 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['technician'].queryset = User.objects.filter(
            groups__name='Technician Role'
        ).distinct()

class AttachmentForm(forms.Form):
    attachment = forms.FileField(required=True)

    def clean_attachment(self):
        file = self.cleaned_data["attachment"]

        # Validasi ukuran file (misal max 5 MB)
        if file.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Ukuran file maksimal 5MB.")

        # Validasi ekstensi
        valid_exts = ["pdf", "jpg", "jpeg", "png", "docx"]
        ext = file.name.split(".")[-1].lower()

        if ext not in valid_exts:
            raise forms.ValidationError("Format file tidak didukung.")

        return file

class AssignmentProgressForm(forms.ModelForm):
    class Meta:
        model = AssignmentProgress
        fields = ['title', 'note', 'visibility']