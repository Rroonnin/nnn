# apps/knowledge/models.py

from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()

class ArticleCategory(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name="Nama Kategori")

    class Meta:
        verbose_name = "Kategori Artikel"
        verbose_name_plural = "Kategori Artikel"
        ordering = ['name']

    def __str__(self):
        return self.name


class ArticleTag(models.Model):
    name = models.CharField(max_length=50, unique=True)

    class Meta:
        verbose_name = "Tag Artikel"
        verbose_name_plural = "Tag Artikel"
        ordering = ['name']

    def __str__(self):
        return self.name


class Article(models.Model):
    title       = models.CharField(max_length=200, verbose_name="Judul")
    category    = models.ForeignKey(
        ArticleCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='articles',
        verbose_name="Kategori",
    )
    content     = models.TextField(verbose_name="Isi Artikel")
    tags        = models.ManyToManyField(ArticleTag, blank=True, verbose_name="Tag")
    is_published = models.BooleanField(default=True, verbose_name="Dipublikasikan")
    view_count  = models.PositiveIntegerField(default=0, editable=False)
    created_by  = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='knowledge_articles',
        verbose_name="Dibuat Oleh",
    )
    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Artikel FAQ"
        verbose_name_plural = "Artikel FAQ"
        ordering = ['-created_at']
        permissions = [
            ('can_manage_article', 'Dapat Mengelola Artikel FAQ'),
        ]

    def __str__(self):
        return self.title

    def helpful_count(self):
        return self.feedbacks.filter(is_helpful=True).count()

    def not_helpful_count(self):
        return self.feedbacks.filter(is_helpful=False).count()


class ArticleFeedback(models.Model):
    article    = models.ForeignKey(Article, on_delete=models.CASCADE, related_name='feedbacks')
    user       = models.ForeignKey(User, on_delete=models.CASCADE, related_name='article_feedbacks')
    is_helpful = models.BooleanField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Feedback Artikel"
        verbose_name_plural = "Feedback Artikel"
        unique_together = ('article', 'user')  # 1 user 1 vote per artikel

    def __str__(self):
        label = "Membantu" if self.is_helpful else "Tidak Membantu"
        return f"{self.user.username} → {self.article.title} ({label})"
