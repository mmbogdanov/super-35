from functools import partial

from adminsortable2.admin import SortableAdminMixin
from django.contrib import admin
from django.contrib.admin.utils import quote
from django.core.exceptions import ValidationError
from django.db import transaction
from django.forms.models import BaseInlineFormSet
from django.urls import reverse
from django.utils.html import format_html

from .models import Config, Highlights, ShowReels, Videos, Works
from .utils.images import build_variant


def optimize_uploads(form):
    widths = {
        "background": (800, 1920), "foreground": (800, 1920),
        "preview": (1920,) if isinstance(form.instance, ShowReels) else (800,),
        "photo": (640,),
    }
    for name in form.changed_data:
        if name in widths and (field := getattr(form.instance, name)):
            for width in widths[name]:
                transaction.on_commit(partial(build_variant, field, width), robust=True)


class ImageAdmin(admin.ModelAdmin):
    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        optimize_uploads(form)


@admin.register(Config)
class ConfigAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return super().has_add_permission(request) and not Config.objects.exists()


@admin.register(Videos)
class VideosAdmin(ImageAdmin):
    list_display = ("__str__", "work", "orientation", "order", "visible", "edit_grid")
    list_filter = ("work", "visible")
    list_display_links = ("__str__",)

    def get_readonly_fields(self, request, obj=None):
        return ("work", "orientation", "visible") if obj else ()

    @admin.display(description="Раскладка")
    def edit_grid(self, obj):
        return format_html('<a href="{}#grid-editor">Открыть сетку</a>',
                           reverse("admin:website_works_change", args=[quote(obj.work_id)]))

    fields = ("work", "title", "url", "orientation", "preview", "order", "visible")
    list_select_related = ("work",)
    search_fields = ("title", "work__name", "work__title")


@admin.register(Highlights)
class HighlightsAdmin(ImageAdmin):
    list_select_related = ("work",)
    search_fields = ("work__name", "work__title")


admin.site.register(ShowReels, ImageAdmin)


class GridFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        occupied = {}
        for form in self.forms:
            data = form.cleaned_data
            if form.errors or not data.get("visible") or data.get("DELETE"):
                continue
            video = form.instance
            col, row = video.grid_column, video.grid_row
            if bool(col) != bool(row):
                raise ValidationError("Для закрепления укажите и строку, и колонку. Для авторазмещения очистите оба поля.")
            if (col or 1) + video.grid_width - 1 > self.instance.grid_columns:
                raise ValidationError(f"Видео «{video}» выходит за границу сетки. Уменьшите ширину или измените колонку.")
            if row:
                for y in range(row, row + video.rows):
                    for x in range(col, col + video.grid_width):
                        if (x, y) in occupied:
                            raise ValidationError(f"В строке {y}, колонке {x} пересекаются два видео. Измените координаты.")
                        occupied[x, y] = video


class VideoInline(admin.StackedInline):
    model = Videos
    formset = GridFormSet
    extra = 0
    ordering = ("order", "pk")
    fields = ("title", "url", "preview", ("visible", "order", "orientation"),
              ("grid_width", "grid_height"), ("grid_row", "grid_column"))
    verbose_name_plural = "Ролики проекта"

    class Media:
        css = {"all": ("styles/video-grid.css", "styles/grid-editor.css")}
        js = ("js/grid-editor.js",)


@admin.register(Works)
class WorksAdmin(SortableAdminMixin, ImageAdmin):
    def save_formset(self, request, form, formset, change):
        super().save_formset(request, form, formset, change)
        for video_form in formset.forms:
            if video_form.has_changed() and not video_form.cleaned_data.get("DELETE"):
                optimize_uploads(video_form)

    inlines = [VideoInline]
    fields = ("name", "title", "description", "url", "background", "foreground", "is_pinned",
              "more_videos", ("grid_columns", "mobile_columns", "grid_gap"))
    list_display = ("name", "title", "is_pinned", "order")
    list_editable = ("is_pinned",)
    list_display_links = ("name", "title")
    search_fields = ("name", "title")

    def get_readonly_fields(self, request, obj=None):
        # Изменение текстового первичного ключа создаёт вторую запись.
        return ("name",) if obj else ()
