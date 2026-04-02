# apps/knowledge/forms.py

from django import forms
from .models import Article, ArticleCategory, ArticleTag


class ArticleForm(forms.ModelForm):
    tags = forms.ModelMultipleChoiceField(
        queryset=ArticleTag.objects.all(),
        widget=forms.CheckboxSelectMultiple,
        required=False,
        label="Tag",
    )

    class Meta:
        model  = Article
        fields = ['title', 'category', 'content', 'tags', 'is_published']
        widgets = {
            'title':    forms.TextInput(attrs={'class': 'form-control'}),
            'category': forms.Select(attrs={'class': 'form-control'}),
            'content':  forms.Textarea(attrs={'class': 'form-control', 'rows': 12}),
        }
        labels = {
            'title':        'Judul',
            'category':     'Kategori',
            'content':      'Isi Artikel',
            'is_published': 'Dipublikasikan',
        }
