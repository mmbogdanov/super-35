from adminsortable2.admin import SortableAdminMixin
from django.contrib import admin

from .models import Config, Highlights, ShowReels, Videos, Works


@admin.register(Config)
class ConfigAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return super().has_add_permission(request) and not Config.objects.exists()


@admin.register(Videos)
class VideosAdmin(admin.ModelAdmin):
    list_display = ("__str__", "work", "orientation", "order")
    list_select_related = ("work",)
    search_fields = ("title", "work__name", "work__title")


@admin.register(Highlights)
class HighlightsAdmin(admin.ModelAdmin):
    list_select_related = ("work",)
    search_fields = ("work__name", "work__title")


admin.site.register(ShowReels)


@admin.register(Works)
class WorksAdmin(SortableAdminMixin, admin.ModelAdmin):
    list_display = ("name", "title", "is_pinned", "order")
    list_editable = ("is_pinned",)
    list_display_links = ("name", "title")
    search_fields = ("name", "title")

    def get_readonly_fields(self, request, obj=None):
        # Изменение текстового первичного ключа создаёт вторую запись.
        return ("name",) if obj else ()
