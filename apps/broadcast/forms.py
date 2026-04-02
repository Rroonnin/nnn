from django import forms
from .models import Broadcast

class BroadcastForm(forms.ModelForm):
    class Meta:
        model = Broadcast
        fields = ['title', 'description', 'day_active', 'status', 'attachment']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
            'day_active': forms.NumberInput(attrs={'min': 1, 'max': 100}),
            'status': forms.Select(),
        }
