# apps/knowledge/admin.py

from django.contrib import admin
from .models import Article, ArticleCategory, ArticleTag, ArticleFeedback


@admin.register(ArticleCategory)
class ArticleCategoryAdmin(admin.ModelAdmin):
    search_fields = ('name',)


@admin.register(ArticleTag)
class ArticleTagAdmin(admin.ModelAdmin):
    search_fields = ('name',)


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display  = ('title', 'category', 'is_published', 'view_count', 'helpful_count', 'created_by', 'created_at')
    list_filter   = ('category', 'is_published', 'created_at')
    search_fields = ('title', 'content')
    filter_horizontal = ('tags',)
    readonly_fields = ('view_count', 'created_at', 'updated_at')

    @admin.display(description='👍')
    def helpful_count(self, obj):
        return obj.helpful_count()


@admin.register(ArticleFeedback)
class ArticleFeedbackAdmin(admin.ModelAdmin):
    list_display = ('article', 'user', 'is_helpful', 'created_at')
    list_filter  = ('is_helpful',)
    readonly_fields = ('created_at',)
