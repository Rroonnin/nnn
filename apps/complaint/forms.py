import os

from django import forms
from .models import Complaint, UnverifiedComplaint

class ComplaintForm(forms.ModelForm):
    class Meta:
        model = Complaint
        fields = ['title', 'description', 'location', 'complaint_type', 'attachment', 'complainant', 'hardware_type', 'hardware_status', 'natural_conditions']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
            'natural_conditions': forms.Textarea(attrs={'rows': 4}),
        }


class UnverifiedComplaintPublicForm(forms.ModelForm):
    description = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'rows': 4}),
        label='Deskripsi Tambahan'
    )

    class Meta:
        model = UnverifiedComplaint
        fields = [
            'complainant_name',
            'complainant_phone',
            'location',
            'complaint_type',
            'description',
            'attachment',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['complainant_name'].label = 'Nama Pelapor'
        self.fields['complainant_phone'].label = 'Nomor HP'
        self.fields['location'].label = 'Dinas Asal Pelapor'
        self.fields['complaint_type'].label = 'Jenis Pengaduan'
        self.fields['attachment'].label = 'Lampiran'

        self.fields['complainant_phone'].required = True
        self.fields['attachment'].required = True

        self.fields['complainant_name'].widget.attrs.update({'placeholder': 'Contoh: Budi Santoso'})
        self.fields['complainant_phone'].widget.attrs.update({'placeholder': 'Contoh: 0812xxxxxxxx'})
        self.fields['location'].widget.attrs.update({'placeholder': 'Contoh: Dinas Perhubungan'})

        self.fields['complainant_name'].widget.attrs.update({'class': 'form-control'})
        self.fields['complainant_phone'].widget.attrs.update({'class': 'form-control'})
        self.fields['location'].widget.attrs.update({'class': 'form-control'})
        self.fields['complaint_type'].widget.attrs.update({'class': 'form-control'})
        self.fields['description'].widget.attrs.update({'class': 'form-control'})
        self.fields['attachment'].widget.attrs.update({'class': 'form-control', 'accept': 'image/*'})

    def clean_attachment(self):
        attachment = self.cleaned_data.get('attachment')
        if not attachment:
            raise forms.ValidationError('Lampiran wajib diisi.')

        max_size = 5 * 1024 * 1024
        if attachment.size > max_size:
            raise forms.ValidationError('Ukuran lampiran maksimal 5 MB.')

        valid_exts = {'.jpg', '.jpeg', '.png', '.webp', '.gif'}
        ext = os.path.splitext(attachment.name)[1].lower()
        if ext not in valid_exts:
            raise forms.ValidationError('Format lampiran harus berupa gambar (JPG, JPEG, PNG, WEBP, atau GIF).')

        content_type = (getattr(attachment, 'content_type', '') or '').lower()
        if content_type and not content_type.startswith('image/'):
            raise forms.ValidationError('File yang diunggah harus berupa gambar.')

        return attachment

    def clean(self):
        cleaned_data = super().clean()
        complaint_type = cleaned_data.get('complaint_type')
        description = (cleaned_data.get('description') or '').strip()

        if complaint_type == 'other' and not description:
            self.add_error('description', 'Deskripsi wajib diisi jika memilih jenis pengaduan Lainnya.')

        return cleaned_data

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.title = f"Pengaduan {instance.complainant_name}"

        if instance.complaint_type != 'other':
            instance.description = ''
        else:
            instance.description = (self.cleaned_data.get('description') or '').strip()

        if commit:
            instance.save()
        return instance
