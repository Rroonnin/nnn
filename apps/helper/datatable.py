import pdb

from cli import *

# apps/helper/datatable.py
import logging
from typing import List, Dict, Any, Callable    
from django.core.paginator import Paginator
from django.shortcuts import render, redirect
from django.db import models
from django.urls import reverse
from django.db.models import Prefetch

from .models import PageItems, HideShowFilter, ModelFilter

logger = logging.getLogger(__name__)

from django.db.models import Q

def user_filter(request, queryset, fields, fk_fields=[]):
    value = request.GET.get('search')
    
    if value:
        dynamic_q = Q()
        for field in fields:
            if field not in fk_fields:
                dynamic_q |= Q(**{f'{field}__icontains': value})
        return queryset.filter(dynamic_q)

    return queryset
    
def get_nested_attr(obj, path: str):
    """Safe nested attribute getter using dot notation. Returns None if not found."""
    if obj is None:
        return None
    current = obj
    for part in path.split("."):
        # support dictionary-like access as well
        if isinstance(current, dict):
            current = current.get(part)
        else:
            current = getattr(current, part, None)
        if callable(current):
            current = current()
        if current is None:
            return None
    return current


def _collect_selects_and_prefetches(fields: List[str]):
    """
    From fields like "customer.region.country.name" or "tags.name" generate:
    - select_related list (for m2o / oto)
    - prefetch_related list (for m2m or reverse)
    returns (select_related, prefetch_related)
    """
    select_related = set()
    prefetch_related = set()

    for f in fields:
        parts = f.split(".")
        # Walk through parts except last (final attribute)
        path = []
        for i, part in enumerate(parts[:-1]):
            path.append(part)
            dotted = ".".join(path)
            # heuristics: if name ends with s -> likely m2m? (not reliable)
            # We'll treat unknown relations as select_related by default and fallback later
            # Real detection uses model._meta; here caller will pass model instance for final validation
            select_related.add(dotted)

        # if last part looks like an m2m (caller can flag), leave to prefetch
        # leave prefetch empty here; we will validate using model introspection later
    return list(select_related), list(prefetch_related)


class DataTableRegistry:
    _registry = {}

    @classmethod
    def register(cls, key: str, dt_class):
        cls._registry[key.lower()] = dt_class

    @classmethod
    def get(cls, key: str):
        return cls._registry.get(key.lower())


class DataTable:
    """
    Base DataTable class compatible with existing model_dt template context keys.
    Child classes override: model, aPath, fields (list of dot-notation paths),
    actions (list of dicts), page_size, formatters (dict), extra_select_related/prefetch.
    """

    model = None
    aPath: str = None
    fields: List[str] = None  # e.g. ["id", "title", "customer.name"]
    actions: List[Dict[str, Any]] = None  # e.g. [{"name":"Assign","url":"complaint_assign","class":"btn-warning"}]
    page_size: int = 25
    read_only_fields = ("id",)
    formatters: Dict[str, Callable[[Any], Any]] = None
    template_name = "dyn_dt/datatable.html"

    # override if you want to give explicit path lists
    extra_select_related: List[str] = None
    extra_prefetch_related: List[str] = None

    def __init__(self):
        if not self.aPath:
            self.aPath = (self.model.__name__.lower() if self.model else None)
        self.formatters = self.formatters or {}
        self.actions = self.actions or []
        self.extra_select_related = self.extra_select_related or []
        self.extra_prefetch_related = self.extra_prefetch_related or []

    def _validate_and_build_joins(self):
        if not self.model:
            return [], []

        select_related = set(self.extra_select_related)
        prefetch_related = set(self.extra_prefetch_related)

        if not self.fields:
            return list(select_related), list(prefetch_related)

        from django.db.models.fields.related import (
            ForeignKey, OneToOneField, ManyToManyField, ManyToOneRel, ManyToManyRel
        )

        for raw_field in self.fields:
            parts = raw_field.split(".")

            # Hilangkan method di ujung (misal get_full_name)
            # Jika parts terakhir bukan field, buang
            trimmed = []
            current_model = self.model

            for idx, part in enumerate(parts):
                try:
                    field = current_model._meta.get_field(part)
                except Exception:
                    # Bukan field -> berarti ini method / attribute biasa
                    # Stop sampai sini, jangan ikutkan ke path relasi
                    break

                trimmed.append(part)

                # Tentukan tipe relasinya
                if isinstance(field, (ManyToManyField, ManyToOneRel, ManyToManyRel)):
                    # M2M atau reverse FK
                    prefetch_related.add(".".join(trimmed))
                    current_model = field.related_model
                elif isinstance(field, (ForeignKey, OneToOneField)):
                    # FK atau OneToOne
                    select_related.add(".".join(trimmed))
                    current_model = field.related_model
                else:
                    # Field biasa → tidak ada relasi lagi
                    break

            # end for

        select_related = {s.replace(".", "__") for s in select_related}
        prefetch_related = {p.replace(".", "__") for p in prefetch_related}

        return list(select_related), list(prefetch_related)

    def get_queryset(self):
        qs = self.model.objects.all()
        select_related, prefetch_related = self._validate_and_build_joins()
        if select_related:
            qs = qs.select_related(*select_related)
        if prefetch_related:
            # for prefetches, we might want to build Prefetch objects if nested filters needed
            qs = qs.prefetch_related(*prefetch_related)
        return qs

    def _build_row(self, obj):
        row = {}
        for col in self.fields:
            if "." in col:
                val = get_nested_attr(obj, col)
            else:
                val = getattr(obj, col, None)
                if callable(val):
                    val = val()
            # apply formatter if exists
            fmt = self.formatters.get(col)
            if fmt and callable(fmt):
                try:
                    val = fmt(val, obj)  # pass both value and object
                except Exception as e:
                    logger.exception("Formatter error for %s: %s", col, e)
            row[col] = val
        return row
    
    def get_queryset_user_filtered(self, request, queryset):
        if self.custom_query is True:
            return self.custom_queryset(request, queryset)
        return queryset

    def generate_context(self, request):
        if not self.model:
            return {"error": "Model not defined"}

        # Ambil field database dari model
        model_db_fields = [
            f.name
            for f in self.model._meta.get_fields()
            if getattr(f, "concrete", False) and not f.is_relation  # hanya field DB murni, exclude FK relasi reverse
        ]

        table_fields = self.fields or model_db_fields

        db_fields = []
        if self.fields:
            for fld in self.fields:
                # Ambil part pertama sebelum titik (jika nested)
                base = fld.split(".")[0]

                # kalau base field ada di model, maka dia DB field → boleh dipakai filter
                if base in model_db_fields:
                    db_fields.append(base)
        else:
            db_fields = model_db_fields

        # fk mapping (original helpers)
        fk_fields = get_model_fk_values(self.model)
        db_filters = [f for f in db_fields if f.split(".")[0] not in fk_fields.keys()]

        # choices dictionary (only for top-level fields)
        choices_dict = {}
        for field in self.model._meta.fields:
            if field.choices:
                choices_dict[field.name] = field.choices

        # HideShowFilter compatibility (use top-level field keys)
        field_names = []
        for f in db_fields:
            key = f.split(".")[0]  # map to parent key
            fields_obj, _ = HideShowFilter.objects.get_or_create(key=key, parent=self.aPath)
            if fields_obj.key:
                field_names.append(fields_obj)

        # model_series similar to original (only top-level fields)
        model_series = {}
        for f in db_fields:
            top = f.split(".")[0]
            try:
                vals = list(self.model.objects.values_list(top, flat=True))
                model_series[top] = ", ".join(str(i) for i in vals)
            except Exception:
                model_series[f] = ""

        # filters saved in DB
        filter_string = {}
        filter_instance = ModelFilter.objects.filter(parent=self.aPath)
        for flt in filter_instance:
            key = flt.key
            if key in db_fields:
                filter_string[f"{key}__icontains"] = flt.value

        # ordering: support ordering by dotted path by falling back to top-level
        order_by = request.GET.get("order_by", "-id")

        raw_field = order_by.split(".")[0]        # contoh: "-id"
        field = raw_field.lstrip('-')             # contoh: "id"

        allowed_fields = [c.split(".")[0] for c in db_fields]

        # Validasi field tanpa menghilangkan '-'
        if field not in allowed_fields:
            order_by = "-id"                      # default DESC
        else:
            order_by = raw_field                  # gunakan ASC/DESC dari user

        queryset = self.get_queryset().filter(**filter_string)
        # Batasi queryset berdasarkan user
        queryset = self.get_queryset_user_filtered(request, queryset)
        queryset = queryset.order_by(order_by)

        # user filter hook
        item_list = user_filter(request, queryset, [c.split(".")[0] for c in db_fields], fk_fields.keys())

        # pagination
        page_items = PageItems.objects.filter(parent=self.aPath).last()
        p_items = page_items.items_per_page if page_items else self.page_size

        page = request.GET.get("page", 1)
        paginator = Paginator(item_list, p_items)
        # pdb.set_trace()
        try:
            items = paginator.page(page)
        except Exception:
            return redirect(reverse("model_dt", args=[self.aPath]))

        # field type categorize (top-level)
        integer_fields = self.get_model_field_names(self.model, models.IntegerField)
        date_time_fields = self.get_model_field_names(self.model, models.DateTimeField)
        email_fields = self.get_model_field_names(self.model, models.EmailField)
        text_fields = self.get_model_field_names(self.model, (models.TextField, models.CharField))

        # Build rows for template (we pass actual objects too in case template needs them)
        rows = [self._build_row(obj) for obj in items.object_list]
        # pdb.set_trace()
        context = {
            "page_title": f"Data - {self.aPath.title()}",
            "link": self.aPath,
            "field_names": field_names,
            "db_field_names": db_fields,
            "db_filters": db_filters,
            "table_fields": table_fields,
            "items": items,
            "page_items": p_items,
            "filter_instance": filter_instance,
            "read_only_fields": self.read_only_fields,
            "integer_fields": integer_fields,
            "date_time_fields": date_time_fields,
            "email_fields": email_fields,
            "text_fields": text_fields,
            "fk_fields_keys": list(fk_fields.keys()),
            "fk_fields": fk_fields,
            "choices_dict": choices_dict,
            "model_series": model_series,
            "action_buttons": True if self.actions else False,
            "actions": self.actions,
            # new:
            "rows": rows,
            "objects": list(items.object_list),  # actual model instances (for id/action)
            "zip_objects": zip(list(items.object_list), rows),
            "formatters": self.formatters,
            "parent": "apps",
            "segment": self.key if self.key else None,

            'name': self.name,
            'column_labels': self.column_labels if self.column_labels else [],

            'create_url': self.create_url if self.create_url else None,
            'list_url'  : self.list_url if self.list_url else None,
            'detail_url': self.detail_url if self.detail_url else None,
            'update_url': self.update_url if self.update_url else None,
            'remove_url': self.remove_url if self.remove_url else None,
        }

        return context
    
    @staticmethod
    def get_model_field_names(model, field_type):
        """Returns a list of field names based on the given field type."""
        return [
            field.name for field in model._meta.get_fields() 
            if isinstance(field, field_type)
        ]

    def render(self, request):
        ctx = self.generate_context(request)
        return render(request, self.template_name, ctx)
