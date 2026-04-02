# apps/knowledge/views.py

from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.http import JsonResponse
from django.db.models import Q

from apps.helper.decorators import permissions_required
from .forms import ArticleForm
from .models import Article, ArticleCategory, ArticleFeedback

_context = {
    'name':       'FAQ / Knowledge Base',
    'list_url':   'knowledge_list',
    'create_url': 'knowledge_create',
    'detail_url': 'knowledge_detail',
    'update_url': 'knowledge_update',
    'remove_url': 'knowledge_remove',
}


# ── Publik ──────────────────────────────────────────────────────────────────

def knowledge_detail_public(request, id):
    """Public view - no login required"""
    article = get_object_or_404(Article, id=id, is_published=True)

    # Naikkan view count
    Article.objects.filter(id=id).update(view_count=article.view_count + 1)
    article.refresh_from_db(fields=['view_count'])

    user_feedback = None
    if request.user.is_authenticated:
        user_feedback = ArticleFeedback.objects.filter(
            article=article, user=request.user
        ).first()

    # Artikel terkait (topik sama, bukan dirinya sendiri)
    related = Article.objects.filter(
        category=article.category, is_published=True
    ).exclude(id=article.id)[:5] if article.category else []

    # Tentukan dari mana user datang
    from_landing = request.GET.get('from') == 'landing'

    ctx = _context.copy()
    ctx.update({
        'obj':          article,
        'user_feedback': user_feedback,
        'related':      related,
        'from_landing': from_landing,
    })
    return render(request, 'knowledge/knowledge_detail.html', ctx)


@login_required
def knowledge_list(request):
    category_id = request.GET.get('category', '')
    search = request.GET.get('q', '').strip()

    qs = Article.objects.filter(is_published=True).select_related('category').prefetch_related('tags')

    if category_id:
        qs = qs.filter(category_id=category_id)
    if search:
        qs = qs.filter(Q(title__icontains=search) | Q(content__icontains=search))

    qs = qs.order_by('-created_at')

    ctx = _context.copy()
    ctx.update({
        'articles':     qs,
        'categories':      ArticleCategory.objects.all(),
        'active_category': category_id,
        'search':       search,
    })
    return render(request, 'knowledge/knowledge_list.html', ctx)


@login_required
def knowledge_detail(request, id):
    article = get_object_or_404(Article, id=id, is_published=True)

    # Naikkan view count
    Article.objects.filter(id=id).update(view_count=article.view_count + 1)
    article.refresh_from_db(fields=['view_count'])

    user_feedback = None
    if request.user.is_authenticated:
        user_feedback = ArticleFeedback.objects.filter(
            article=article, user=request.user
        ).first()

    # Artikel terkait (topik sama, bukan dirinya sendiri)
    related = Article.objects.filter(
        category=article.category, is_published=True
    ).exclude(id=article.id)[:5] if article.category else []

    ctx = _context.copy()
    ctx.update({
        'obj':          article,
        'user_feedback': user_feedback,
        'related':      related,
    })
    return render(request, 'knowledge/knowledge_detail.html', ctx)


@login_required
def knowledge_feedback(request, id):
    """AJAX endpoint: simpan/ubah feedback (helpful / not helpful)."""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method tidak diizinkan.'}, status=405)

    article    = get_object_or_404(Article, id=id, is_published=True)
    is_helpful = request.POST.get('is_helpful') == '1'

    feedback, created = ArticleFeedback.objects.update_or_create(
        article=article,
        user=request.user,
        defaults={'is_helpful': is_helpful},
    )

    return JsonResponse({
        'helpful':     article.helpful_count(),
        'not_helpful': article.not_helpful_count(),
        'user_vote':   is_helpful,
    })


# ── Kelola (Admin + Teknisi) ─────────────────────────────────────────────────

@permissions_required('knowledge.can_manage_article')
def knowledge_manage(request):
    qs = Article.objects.select_related('category').prefetch_related('tags').order_by('-created_at')
    ctx = _context.copy()
    ctx.update({'articles': qs})
    return render(request, 'knowledge/knowledge_manage.html', ctx)


@permissions_required('knowledge.can_manage_article')
def knowledge_create(request):
    if request.method == 'POST':
        form = ArticleForm(request.POST)
        if form.is_valid():
            article = form.save(commit=False)
            article.created_by = request.user
            article.save()
            form.save_m2m()
            return redirect('knowledge_manage')
    else:
        form = ArticleForm()

    ctx = _context.copy()
    ctx.update({'form': form, 'page_title': 'Tambah Artikel'})
    return render(request, 'knowledge/knowledge_form.html', ctx)


@permissions_required('knowledge.can_manage_article')
def knowledge_update(request, id):
    article = get_object_or_404(Article, id=id)
    if request.method == 'POST':
        form = ArticleForm(request.POST, instance=article)
        if form.is_valid():
            form.save()
            return redirect('knowledge_manage')
    else:
        form = ArticleForm(instance=article)

    ctx = _context.copy()
    ctx.update({'form': form, 'page_title': 'Edit Artikel', 'obj': article})
    return render(request, 'knowledge/knowledge_form.html', ctx)


@permissions_required('knowledge.can_manage_article')
def knowledge_remove(request, id):
    article = get_object_or_404(Article, id=id)
    if request.method == 'POST':
        article.delete()
        return redirect('knowledge_manage')
    ctx = _context.copy()
    ctx.update({'obj': article})
    return render(request, 'knowledge/knowledge_confirm_delete.html', ctx)


# ── AJAX suggest (untuk integrasi complaint form) ────────────────────────────

@login_required
def knowledge_suggest(request):
    """
    GET /faq/suggest/?category=<id>
    Mengembalikan daftar artikel relevan dalam format JSON.
    """
    category_id = request.GET.get('category', '')
    qs = Article.objects.filter(is_published=True).select_related('category')
    if category_id:
        qs = qs.filter(category_id=category_id)
    data = [
        {'id': a.id, 'title': a.title, 'url': f'/faq/{a.id}/'}
        for a in qs[:5]
    ]
    return JsonResponse({'articles': data})
