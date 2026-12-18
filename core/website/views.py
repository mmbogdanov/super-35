from django.shortcuts import get_object_or_404, render

from .models import Config, Highlights, Works
from .utils.video import get_embed_url


def index(request):
    config = Config.objects.select_related("acvite_showreel").first()
    showreel = config.acvite_showreel if config else None
    return render(request, "index.html", {
        "showreel": showreel,
        "showreel_url": get_embed_url(showreel.url, showreel=True) if showreel else "",
        "works": Works.objects.only("name", "background", "foreground", "title")
                              .order_by("-is_pinned", "order", "pk"),
    })


def work(request, name):
    item = get_object_or_404(Works, pk=name)
    videos = []
    if item.more_videos:
        for video in item.videos.filter(visible=True).order_by("order", "pk"):
            url = video.embed_url()
            if url:
                videos.append((video, url))
    return render(request, "work.html", {
        "work": item,
        "single_url": "" if item.more_videos else get_embed_url(item.url),
        "videos": videos,
        "highlights": Highlights.objects.filter(work=item).order_by("-created_at", "-pk"),
    })
