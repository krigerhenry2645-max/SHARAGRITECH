"""Reusable list / add / edit / delete pages for every farming module.

Security: each model declares OWNER_PATH (for example 'farm__owner__user'). Every query
is filtered by it, and every dropdown (like "which farm?") is limited the same way, so a
farmer can never see or attach another farmer's records, even by forging a form.
"""
from django import forms
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.forms import modelform_factory
from django.shortcuts import redirect, render
from django.urls import path, reverse
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from .forms import style_form
from .permissions import module_required, role_required


class OwnedMixin(LoginRequiredMixin):
    model = None
    fields = None
    title = ""
    columns = ()
    module = None
    ns = ""
    prefix = ""
    owner_field = None
    roles = ("FARMER",)

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            if request.user.role not in self.roles:
                raise PermissionDenied
            if self.module and not request.user.has_activity(self.module):
                raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        return self.model.objects.filter(**{self.model.OWNER_PATH: self.request.user}).order_by("-pk")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(title=self.title, back_url=reverse(f"{self.ns}:{self.prefix}_list"),
                   add_url=reverse(f"{self.ns}:{self.prefix}_add"))
        return ctx

    def get_success_url(self):
        return reverse(f"{self.ns}:{self.prefix}_list")


class OwnedList(OwnedMixin, ListView):
    template_name = "core/crud_list.html"
    paginate_by = 25

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        headers = [self.model._meta.get_field(c).verbose_name.title() for c in self.columns]
        rows = []
        for obj in ctx["page_obj"]:
            cells = []
            for c in self.columns:
                display = getattr(obj, f"get_{c}_display", None)
                value = display() if display else getattr(obj, c)
                cells.append("—" if value in (None, "") else value)
            rows.append({
                "cells": cells,
                "edit": reverse(f"{self.ns}:{self.prefix}_edit", args=[obj.pk]),
                "delete": reverse(f"{self.ns}:{self.prefix}_delete", args=[obj.pk]),
            })
        ctx.update(headers=headers, rows=rows)
        return ctx


class FormBehaviour:
    template_name = "core/crud_form.html"

    def get_form_class(self):
        return modelform_factory(self.model, fields=self.fields)

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        for field in form.fields.values():
            if isinstance(field, forms.ModelChoiceField):
                related = field.queryset.model
                owner_path = getattr(related, "OWNER_PATH", None)
                if owner_path:
                    field.queryset = related.objects.filter(**{owner_path: self.request.user})
        return style_form(form)

    def form_valid(self, form):
        obj = form.save(commit=False)
        if self.owner_field and obj.pk is None:
            setattr(obj, self.owner_field, self.request.user.farmer_profile)
        obj.save()
        form.save_m2m()
        messages.success(self.request, f"{self.model._meta.verbose_name.title()} saved.")
        return redirect(self.get_success_url())


class OwnedCreate(FormBehaviour, OwnedMixin, CreateView):
    pass


class OwnedUpdate(FormBehaviour, OwnedMixin, UpdateView):
    pass


class OwnedDelete(OwnedMixin, DeleteView):
    template_name = "core/crud_confirm_delete.html"

    def form_valid(self, form):
        messages.success(self.request, "Record deleted.")
        return super().form_valid(form)


def crud_urls(prefix, model, fields, columns, ns, title, module=None, owner_field=None):
    """Returns the four URL patterns (list, add, edit, delete) for one model."""
    common = dict(model=model, title=title, columns=columns, module=module,
                  ns=ns, prefix=prefix, owner_field=owner_field)
    return [
        path(f"{prefix}/", OwnedList.as_view(**common), name=f"{prefix}_list"),
        path(f"{prefix}/add/", OwnedCreate.as_view(fields=fields, **common), name=f"{prefix}_add"),
        path(f"{prefix}/<int:pk>/edit/", OwnedUpdate.as_view(fields=fields, **common), name=f"{prefix}_edit"),
        path(f"{prefix}/<int:pk>/delete/", OwnedDelete.as_view(**common), name=f"{prefix}_delete"),
    ]


def module_index(code, title, icon, ns, entries):
    """The landing page of a farming module: one card per record type, with counts."""
    @role_required("FARMER")
    @module_required(code)
    def view(request):
        cards = []
        for label, prefix, model in entries:
            count = model.objects.filter(**{model.OWNER_PATH: request.user}).count()
            cards.append({"label": label, "count": count,
                          "list": reverse(f"{ns}:{prefix}_list"), "add": reverse(f"{ns}:{prefix}_add")})
        return render(request, "core/module_index.html", {"title": title, "icon": icon, "cards": cards})
    return view